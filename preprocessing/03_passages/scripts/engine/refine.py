"""Refine the frozen cohort, retaining every section and each source occurrence."""

import csv
import json
import re
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from itertools import pairwise

from .evidence import audit as audit_evidence
from .evidence import deduplicate
from .passages import (
    LIMIT,
    build,
    check,
    fingerprint,
    heading,
    paragraphs,
    split_long,
    token_counter,
)

PREG = re.compile(
    r"pregnan|gestation|trimester|fo?et(?:al|us)|unborn|miscarriage|ductus arteriosus|amniotic|embara|trimestre|gestación|feto|amniótico|birth defects|teratogen",
    re.IGNORECASE,
)
DEPENDENT = re.compile(
    r"^(?:unless|only if|except|however|provided|because|this (?:can|may|could|is because)|it (?:can|may|could)|during (?:the |your )?(?:first|last|second|third)|if you (?:need|must)|sin embargo|a menos|salvo|esto puede)\b",
    re.IGNORECASE,
)
PAGE = re.compile(
    r"(?im)^[ \t]*(?:page\s+\d+\s+of\s+\d+|\d+ de \d+)(?=\s|$)|\bPage \d+ of \d+\b"
)
LIGATURES = str.maketrans(
    {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl", "\uf0b0": "°"}
)


def key(s):
    return " ".join((s or "").translate(LIGATURES).split())


def refined_heading(s):
    if re.match(r"^\d+[.)] ", s) and not re.match(
        r"^\d+[.)] (?:what|how|when|who|why|before|possible|further|other|contents|storage|qué|cómo|posibles|conservación|contenido|name|description|strength|undesirable|warnings|precautions|side effects|dosage|pregnancy)\b",
        s,
        re.IGNORECASE,
    ):
        return False
    # Numbered conditions inside a warning are list items.
    if re.match(
        r"^\d+[.)]?\s+(?:you|if|do not|avoid|take|use|si |no |during|in case|patients|women)\b",
        s,
        re.IGNORECASE,
    ):
        return False
    if re.match(
        r"^(?:Talk to your doctor.* if:|Do not (?:use|take) .* (?:if you|during|unless|when)\b|Pregnancy: .+)",
        s,
        re.IGNORECASE,
    ):
        return False
    if s.startswith(
        (
            "Important information about some of the",
            "Other medicines and ",
            "Active ingredients",
            "Each 5 mL syrup contains:",
        )
    ):
        return True
    if re.match(
        r"^(?:[A-Z] )?(?:How to (?:take|use|store) this medicine|Active ingredients|Important information about some of the|Other information|Fertility|Breastfeeding|Driving and using machines)$",
        s,
        re.IGNORECASE,
    ):
        return True
    return heading(s)


def join_headings(groups):
    # Budget parent headings with their first body paragraph before packing.
    result = []
    pending = []
    for title, body in groups:
        if title and len(body) == 1:
            pending.extend(body)
            continue
        if pending:
            header = "\n".join([a.text for a in pending] + [title])
            body = [replace(pending[0], text=header), *body[1:]]
            pending = []
        result.append((title, body))
    if pending:
        result[-1][1].extend(pending)
    return result


def clinical_pack(title, group, count, source):
    # Form dependency groups before testing the available space in a passage.
    original_count = count

    def count(value):
        return original_count(value.translate(LIGATURES))

    header = group[0].text if title else None
    units = []
    for start, para in paragraphs(header, group):
        for pos, text in split_long(start, para, source, count):
            sep = "\n" if pos == start else " "
            if units:
                prev = units[-1][1]
                linked = (
                    DEPENDENT.match(text)
                    or prev.endswith((",", ":", "("))
                    or (
                        PREG.search(prev)
                        and PREG.search(text)
                        and count(prev + sep + text) <= LIMIT
                    )
                )
                if linked and prev != header:
                    units[-1][1] += sep + text
                    continue
            units.append([pos, text, sep])
    current = ""
    offset = group[0].start
    for pos, text, sep in units:
        if current and current != header and count(current + sep + text) > LIMIT:
            yield offset, current
            current = ""
        if not current:
            offset = pos
        current = (current + sep + text).strip()
    if current:
        yield offset, current


def combine(chunks, count):
    result = []
    pending = []
    for i, c in enumerate(chunks):
        c["sections"] = [{"id": c["section_id"], "heading": c["section_heading"]}]
        if key(c["text"]) == key(c["section_heading"]) or (
            not i and not c["section_heading"] and c["token_count"] < 12
        ):
            pending.append(c)
            continue
        if pending:
            c["start"] = pending[0]["start"]
            c["text"] = "\n".join(x["text"] for x in [*pending, c])
            c["sections"] = [x["sections"][0] for x in pending] + c["sections"]
            pending = []
        result.append(c)
    if pending:
        check(result, "No body text")
        for x in pending:
            result[-1]["text"] += "\n" + x["text"]
            result[-1]["sections"].extend(x["sections"])
    for i, c in enumerate(result, 1):
        c["chunk_id"] = f"{c['leaflet_id']}-R{i:04}"
        c["token_count"] = count(c["text"])
    return result


def clean(c, count):
    raw = c["text"]
    text = PAGE.sub("", raw.translate(LIGATURES)).replace("\xa0", " ")
    text = re.sub(r"(?m)^•[ \t]*$", "", text)
    text = re.sub(r"•\s*•", "•", text)
    text = re.sub(r"(?<=[a-z])\.(?=[A-Z][a-z]{2,})", ". ", text)
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    # Reuse the governing restriction on continuation bullets, with its own
    # source reference. The body intervals still partition the canonical text.
    title = key(c["section_heading"])
    if (
        re.match(
            r"^(?:Do not |Talk to |Ask a doctor|No tome|No use|When should you not)",
            title,
            re.IGNORECASE,
        )
        and text.startswith(("•", "- "))
        and PREG.search(text)
        and c.get("heading_spans")
    ):
        if count(title + "\n" + text) <= LIMIT:
            c["context_prefix"] = title
            text = title + "\n" + text
        else:
            c["quality_flags"].append("read_with_heading")
    if raw != text:
        c["before_cleanup"] = raw
    c["text"] = text
    c["token_count"] = count(text)
    flags = set(c["quality_flags"]) - {"over_target"}
    if count(text) > LIMIT:
        flags.add("over_target")
    if PREG.search(text) and flags.intersection(
        {
            "check_negation",
            "check_pregnancy",
            "check_split_number",
            "check_missing_text",
            "verify_ocr_text_against_page",
            "check_reading_order",
            "check_table_or_columns",
        }
    ):
        flags.add("verify_pregnancy_context")
    c["quality_flags"] = sorted(flags)
    check(text and key(text) != key(c["section_heading"]), c["chunk_id"])


def process_document(doc, pdf_path, vision, count):
    lid = doc["leaflet_id"]
    review = []
    chunks, audit = build(
        doc,
        pdf_path,
        vision,
        count,
        refined=True,
    )
    for page, checks in zip(doc["pages"], audit, strict=True):
        n = page["page"]
        rendered = (
            vision / f"{doc['source_pdf_sha256']}-{n}.png.txt"
        ).read_text()
        changed = compare_pregnancy(page["text"], rendered)
        flags = set(checks["flags"])
        if changed:
            flags.add("verify_pregnancy_terms")
        candidates = [
            c for c in chunks if n in c["pages"] and PREG.search(c["text"])
        ]
        for c in candidates:
            if changed:
                c["quality_flags"].append("verify_pregnancy_terms")
            if re.search(
                r"months of pregnant|pregnant of breastfeeding|breastfe&|Alf you are pregnant",
                c["text"],
                re.IGNORECASE,
            ):
                c["quality_flags"].append("suspect_pregnancy_wording")
                flags.add("suspect_pregnancy_wording")
        if changed or candidates or "check_pregnancy" in flags:
            review.append(
                [
                    lid,
                    doc["primary_product_id"],
                    n,
                    "|".join(c["chunk_id"] for c in candidates),
                    "|".join(sorted(flags)),
                    json.dumps(changed, ensure_ascii=False),
                ]
            )
    for c in chunks:
        clean(c, count)
        original = "".join(doc["canonical_text"][a:b] for a, b in c["source_spans"])
        body = c["text"].removeprefix(c.get("context_prefix", ""))

        def substantive(value):
            return fingerprint(value.translate(LIGATURES)).replace("•", "")

        check(
            substantive(body)
            in {substantive(original), substantive(PAGE.sub("", original))},
            c["chunk_id"],
        )
        c.update(
            source_pdf=doc["source_pdf"],
            source_url=doc["source_url"],
            printed_revision=doc["printed_revision"],
        )
    spans = sorted(span for c in chunks for span in c["source_spans"])
    check(
        spans[0][0] == 0
        and spans[-1][1] == len(doc["canonical_text"])
        and all(b == x for (_, b), (x, _) in pairwise(spans)),
        lid,
    )
    return chunks, audit, review


def run(root):
    with (root / "preprocessing/01_selection/inputs/previous_selection.csv").open() as stream:
        selected = [r for r in csv.DictReader(stream) if r["selected"] == "True"]
    check(len(selected) == 100, "Expected the existing selection of 100")
    count = token_counter()
    rows = []
    review = []
    for row in sorted(selected, key=lambda r: r["leaflet_id"]):
        lid = row["leaflet_id"]
        path = root / "resources/PIL Text Extraction/step4_direct" / (lid + ".json")
        check(sha256(path.read_bytes()).hexdigest() == row["json_sha256"], lid)
        doc = json.loads(path.read_text())
        chunks, _, checks = process_document(doc, root / "resources" / doc["source_pdf"],
                                              root / "preprocessing/01_selection/inputs/vision", count)
        review.extend(checks)
        rows.extend(chunks)
    return publish(root, rows, count, review)


# Compare clinically important expressions near a pregnancy reference even
# when the two readings break lines differently.
SIGNAL = re.compile(
    r"\b(?:not|never|avoid|unless|only|contraindicated|except|must|no|salvo|evite|excepto|solo|(?:first|last|second|third|primer|segundo|tercer|último|\d+|one|two|three|six)\s*(?:\d+\s*)?(?:weeks?|months?|trimester|semanas?|meses|trimestre)|fo?etal|unborn|oligohydramnios|miscarriage|ductus arteriosus)\b",
    re.IGNORECASE,
)


def compare_pregnancy(raw, rendered):
    def signals(text):
        text = key(text).casefold()
        anchors = list(PREG.finditer(text))
        return Counter(
            m.group()
            for m in SIGNAL.finditer(text)
            if any(abs(m.start() - a.start()) < 135 for a in anchors)
        )

    a, b = signals(raw), signals(rendered)
    return {"canonical_only": a - b, "vision_only": b - a} if a != b else {}


def publish(root, rows, count, review):
    unique = deduplicate(rows)
    directory = root / "preprocessing/03_passages/history/passages"
    out = directory / "chunks_100_refined.jsonl"
    payload = "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in unique)
    exported = [json.loads(line) for line in payload.split("\n") if line]
    sources = [s for c in exported for s in c.get("occurrences", [c])]
    check(
        len(sources) == len(rows) == len({s["chunk_id"] for s in sources}),
        "Lost source IDs",
    )
    check(len({s["leaflet_id"] for s in sources}) == 100, "Missing leaflets")
    check(all(count(c["text"]) == c["token_count"] for c in exported), "Token recount")
    check(
        len({(c["leaflet_id"], c["product_id"], c["text"]) for c in exported})
        == len(exported),
        "Duplicate passages",
    )
    originals = {c["chunk_id"]: c for c in rows}
    for c in exported:
        for occurrence in c.get("occurrences", [c]):
            original = originals[occurrence["chunk_id"]]
            check(
                c["text"] == original["text"]
                and c["leaflet_id"] == original["leaflet_id"]
                and occurrence["source_spans"] == original["source_spans"]
                and c["product_mappings"] == original["product_mappings"],
                c["chunk_id"],
            )
    audit_evidence(root, exported, rows, PREG, key)
    reports = root / "preprocessing/03_passages/history/reports"
    reports.mkdir(parents=True, exist_ok=True)
    with (reports / "pregnancy_review.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "leaflet_id",
                "product_id",
                "page",
                "occurrence_ids",
                "page_flags",
                "nearby_term_differences",
            ]
        )
        writer.writerows(review)
    flags = Counter(flag for c in rows for flag in c["quality_flags"])
    summary = f"""# Section-aware corpus for pregnancy information retrieval

The [refined JSONL](../passages/chunks_100_refined.jsonl) covers all sections of the existing 100-leaflet cohort. Membership follows the selected rows in the [original queue](../../../01_selection/inputs/previous_selection.csv). The 100 include six Spanish leaflets. Pregnancy terms guide boundary checks and manual review only.

| Check | Result |
|---|---:|
| Leaflets with complete canonical offset coverage | 100 |
| Source passage occurrences | {len(rows)} |
| Product-specific passages | {len(exported)} |
| Duplicate occurrences linked to a retained passage | {len(rows) - len(exported)} |
| Text equal to its section heading after whitespace folding | 0 |
| Maximum WordPiece tokens excluding special tokens | {max(c["token_count"] for c in rows)} |
| Occurrences above {LIMIT} tokens | {flags["over_target"]} |
| Pages in the [pregnancy review queue](pregnancy_review.csv) | {len(review)} |
| Pages with different nearby clinical terms | {sum(r[-1] != "{}" for r in review)} |
| Occurrences flagged for suspicious pregnancy wording | {flags["suspect_pregnancy_wording"]} |

## Verification priorities

Check the original PDF before accepting the wording. On DRP-7407 the extracted first-three-month restriction ends with “months of pregnant”. DR-XY30477 contains “pregnant of breastfeeding”. Both readings also appear in independent OCR. DRP-13914 has a damaged breastfeeding term. The corpus retains these readings and flags them for review.

The CSV lists page-level candidates, including cases where OCR supplies the only evidence. Compare the original render with the canonical reading for each discrepancy. The check counts negations, conditions, time periods and risk terms within 135 characters of a pregnancy reference in either reading. Page layout and recognition noise can produce false differences. Matching terms alone cannot verify meaning. Manual clinical review remains open.

## Source recovery and reproduction

Each product retains its own passages. Exact repeated text within the same leaflet and product shares a row. The top-level `source_spans` and pages cover all repetitions. For individual source boundaries, headings and review IDs, use `occurrences` when present. Count either the combined spans or the occurrence spans once. See the [coverage and evidence report](evidence_preservation.md).

For conditional pregnancy list items, `context_prefix` identifies a repeated governing heading in the exported text. Its `heading_spans` point to the original heading. Body offsets cover each source character once.

The builder checks PDF and JSON hashes, page slices, detected group coverage, character order before formatting cleanup, and complete nonoverlapping half-open source intervals. Use `before_cleanup` where present to inspect formatting changes. Coverage measures the extracted text and cannot establish that all PDF content was captured.

Run `python3 -m medileaf refine` after the [passage setup](../README.md). Use the existing selection CSV and local independent transcripts. The [original audit](../passages/audit.json) contains the page evidence. The refined build assigns new occurrence IDs.
"""
    (reports / "pregnancy_qc.md").write_text(summary)
    staging = out.with_suffix(".jsonl.tmp")
    staging.write_text(payload)
    staging.replace(out)
    return {"occurrences": len(rows), "unique": len(exported)}
