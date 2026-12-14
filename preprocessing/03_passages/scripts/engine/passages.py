"""Build section-aware, traceable passages from frozen Step 4 text."""

import csv
import itertools
import json
import os
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import pymupdf
from tokenizers import Tokenizer

TOKEN_SHA = "bf1b59b7b11c95f194f51708d918eea378e09d05f84c0e1656dc5180e8117088"
LIMIT = 250
MARK = r"[•∙·▪➢\uf0b7\uf0d8\uf06e\uf06c\uf06f\uf02d]"
BULLET = re.compile(rf"^(?:{MARK}|[-–](?=\s|$))")
FORM = re.compile(
    r"\b(?:oral (?!drops)|rectal |chewable |soft(?:gel)? |hard |cutaneous |external |topical |film.coated |gastro-resistant |effervescent |delayed-release |sustained-release |enteric|tablet|capsule|cream|solution|suspension|syrup|suppositor|lozenge)",
    re.IGNORECASE,
)
TITLE = re.compile(
    r"^(?:[1-9](?:\.\d+)*[.)]?\s+[A-ZÁÉÍÓÚ¿]|"
    r"(?i:what (?:is|you|this|other|to do|the)|how (?:to|much|should|do)|before you|"
    r"when should|care that|possible side effects|undesirable effects|signs and symptoms|"
    r"contents of|further information|other medicines and|if you (?:forget|stop|take more|use more)|"
    r"qué (?:es|necesita)|cómo (?:tomar|usar)|posibles efectos|conservación de|contenido del|"
    r"si (?:olvidó|toma más)|otros medicamentos y)\b)"
)
SHORT = re.compile(
    r"(?:lactation|product description|pregnancy.*|breast[- ]?feeding|driving and using machines|children(?: and adolescents)?|"
    r"warnings and precautions|do not (?:take|use) .+|talk to your doctor.*|"
    r"embarazo.*|niños(?: y adolescentes)?|advertencias y precauciones|conducción y uso de máquinas|"
    r"no (?:tome|use) .+|side effects|dosage(?: and administration)?|storage|availability|"
    r"(?:very )?(?:common|uncommon|rare) \(may affect .+\)|cardiovascular|respiratory|gastrointestinal|genitourinary and renal|hepatic|musculoskeletal|reproductive|ocular \(eye\) and otic \(ear\)|serious side effects|(?:nervous|digestive|respiratory|cardiovascular) system|contraindications|precautions|interactions|overdose|indications|formulation|description.*|"
    r"strength of the medicine|manufacturer|adults|elderly|common|uncommon|rare|very rare):?",
    re.IGNORECASE,
)
QUAL = re.compile(
    r"^(?:unless|except|only|however|but|provided|if so|in this case|sin embargo|excepto|salvo)\b",
    re.IGNORECASE,
)


@dataclass
class Line:
    start: int
    text: str
    box: list
    page: int
    table: bool = False


def heading(s):
    if len(s) > 145 or BULLET.match(s) or len(re.findall(r"[A-Za-záéíóú]", s)) < 3:
        return False
    if not s[0].isupper() and not s[0].isdigit() and not s[0] in "¿(":
        return False
    if re.fullmatch(
        r"(?:Very )?(?:[Cc]ommon|[Uu]ncommon|[Rr]are) \(may affect .+\):?", s
    ):
        return True
    if s.endswith(":") and SHORT.fullmatch(s) and len(s.split()) <= 13:
        return True
    if re.match(r"^(?:[1-9]|1[0-9])[.)]? +[A-ZÁÉÍÓÚ]", s) and not s.endswith("."):
        return True
    if re.search(r"[.!] [A-Z]|^DR[P-]| include:$", s) or s.endswith(
        (".", ",", ";", "-")
    ):
        return False
    if (
        len(s.split()) > 10
        and not s.endswith(("?", ":"))
        and not s.isupper()
        and not s[0].isdigit()
    ):
        return False
    return (
        s.isupper()
        and not re.search(r"\d+\s*MG", s)
        or bool(TITLE.match(s))
        or (len(s.split()) <= 7 and bool(SHORT.fullmatch(s)))
        or (s.endswith("?") and s[0].isupper())
        or (
            s.endswith(":")
            and len(s.split()) <= 6
            and s[0].isupper()
            and not re.match(r"Each|If |You |This |For |The ", s)
        )
    )


def same_row(a, b):
    _x, y, right, bottom = a.box
    return (
        a.page == b.page
        and right <= b.box[0] + 1
        and abs(y + bottom - b.box[1] - b.box[3]) < 0.85 * (bottom - y)
    )


# Inspected PDF panel boundaries in points, keyed to the frozen collection.
GUTTERS = {
    ("emc 8329", 1): (294, 520, 769),
    ("DR-XY35936", 1): (223, 321),
    ("DRP-13866", 1): (430, 683),
    ("DR-XY42700", 1): (475, 750, 1020),
    ("emc 1523", 1): (205, 390),
    ("emc 1523", 2): (205, 390),
    ("emc 8297", 1): (316, 600, 880),
    ("DR-XY23628", 1): (204, 324),
    ("emc 368", 1): (295, 570, 850, 1130),
    ("emc 368", 2): (295, 570, 850, 1130),
    ("DRP-10514", 1): (164, 306, 448),
    ("DRP-11227", 2): (254, 505),
    ("DRP-11228", 1): (257, 494),
}


def panel_order(page, pid, flags):
    cuts = GUTTERS.get((pid, page["page"]))
    if not cuts:
        return page["regions"]
    flags.add("reconstructed_columns")

    def key(r):
        x, y, right, _ = r["bbox"]
        band = 0
        if pid == "DRP-13866":
            band = int(y > 505) + int(y > 1000)
            if band == 2:
                return band, 0, y, x
        if pid in ("DRP-11227", "DRP-11228") and y < 155 and 190 < x < 240:
            return -1, 0, y, x
        if (
            pid in ("emc 8329", "emc 8297")
            and y < page["height_pt"] * 0.15
            and x < cuts[0] < right
        ):
            return -1, 0, y, x
        return band, sum(x >= c for c in cuts), y, x

    return sorted(page["regions"], key=key)


def ordered_page(p, pid, flags, source, stop, offsets):
    regions = p["regions"]
    ends = {r["start"]: p["start"] + n["start"] for r, n in itertools.pairwise(regions)}
    ends[regions[-1]["start"]] = stop
    ordered = []
    pieces = []
    for r in panel_order(p, pid, flags):
        a = p["start"] + r["start"]
        b = ends[r["start"]]
        start = len(offsets) - p["start"]
        offsets.extend(range(a, b))
        pieces.append(source[a:b])
        ordered.append(dict(r, start=start, end=start + r["end"] - r["start"]))
    return dict(p, text="".join(pieces), regions=ordered)


def spans_for(indices):
    spans = []
    for i in indices:
        if spans and spans[-1][1] == i:
            spans[-1][1] += 1
        else:
            spans.append([i, i + 1])
    return spans


def lines(page, flags):
    raw = page["text"]
    items = []
    for r in page["regions"]:
        s = raw[r["start"] : r["end"]]
        item = Line(page["start"] + r["start"], s, r["bbox"], page["page"])
        if BULLET.fullmatch(s) and items and same_row(item, items[-1]):
            items[-1].text = s + " " + items[-1].text
            flags.add("repositioned_bullet")
        else:
            items.append(item)
    result = []
    for a, b in itertools.pairwise(items):
        if re.fullmatch(r"[1-6]\.?", a.text) and heading(b.text):
            continue
        if (
            same_row(a, b)
            and not BULLET.match(a.text)
            and not BULLET.match(b.text)
            and (
                b.box[0] - a.box[2] > 4
                and (re.search(r"\d", a.text + b.text) or b.box[0] - a.box[2] > 22)
                and min(len(a.text), len(b.text)) < 28
            )
        ):
            a.table = b.table = True
            flags.add("check_table_or_columns")
    for item in items:
        if result and (
            BULLET.fullmatch(result[-1].text)
            or re.fullmatch(r"[1-6]\.", result[-1].text)
            or (re.fullmatch(r"[1-6]", result[-1].text) and heading(item.text))
        ):
            if BULLET.match(item.text):
                flags.add("ambiguous_marker")
            else:
                result[-1].text += " " + item.text
                continue
        if result and item.table and result[-1].table and same_row(result[-1], item):
            result[-1].text += "\t" + item.text
            result[-1].box = item.box
        else:
            result.append(item)
    if result and BULLET.fullmatch(result[-1].text):
        flags.add("ambiguous_marker")
    return result


def leaders(s):
    return re.sub(r"[.]{6,}", " … ", s)


def normalized(s):
    s = leaders(s)
    s = re.sub(rf"^{MARK}\s*", "• ", s)
    return re.sub(r" {2,}", " ", s.replace("\u00ad", "")).strip()


def sections(items, is_heading=heading):
    groups = []
    i = 0
    while i < len(items):
        a = items[i]
        if not a.table and is_heading(a.text):
            title = a.text
            while (
                i + 1 < len(items)
                and not title.endswith(("?", ":"))
                and (
                    title.endswith(
                        (
                            " need to know",
                            " How to take",
                            " How to store this",
                            " WHILE",
                            " OF",
                            " THE",
                            " AND",
                            " to",
                            " of",
                            " and",
                        )
                    )
                    or (
                        len(items[i + 1].text) < 55
                        and items[i + 1].text.endswith("?")
                        and title.lower().endswith(
                            (" this", " the", " taking", " your", " use", " you", " my")
                        )
                    )
                    or (
                        title.isupper()
                        and items[i + 1].text.isupper()
                        and items[i + 1].text.endswith("?")
                    )
                )
            ):
                i += 1
                title += "\n" + items[i].text
            groups.append((title, [Line(a.start, title, a.box, a.page)]))
        else:
            if not groups:
                groups.append((None, []))
            groups[-1][1].append(a)
        i += 1
    # Consecutive numbered entries are often the printed contents list.
    # Keep them together and leave the actual section headings intact.
    merged = []
    for title, body in groups:
        if (
            merged
            and re.match(r"^[1-6][.)]? ", title or "")
            and re.match(
                r"^(?:what(?:.s| is) in this leaflet|contents? of (?:this|the) leaflet|contenido del prospecto)",
                merged[-1][0] or "",
                re.IGNORECASE,
            )
            and len(body) == 1
            and len(merged[-1][1]) <= 6
            and title.startswith(str(len(merged[-1][1])))
        ):
            merged[-1][1].extend(body)
        else:
            merged.append((title, body))
    return merged


def paragraphs(title, group):
    parts = []
    for i, a in enumerate(group):
        s = normalized(a.text)
        prev = group[i - 1]
        new = (
            i == 0
            or (title and i == 1)
            or BULLET.match(s)
            or re.match(r"^[1-6][.)] ", s)
            or a.table
            or prev.table
            or re.match(r"^[A-Z][a-zA-Z ,/-]{3,45}: ", s)
            or re.match(r"^\d+\s*(?:to|-|a)\s*\d+", s)
            or (
                prev.text.endswith((".", ":", "?", "!", ";"))
                and not QUAL.match(s)
                and (s[:1].isupper() or s[:1].isdigit())
            )
        )
        if new:
            parts.append([a.start, s])
        else:
            sep = "" if prev.text.endswith(("-", "\u00ad")) and s[:1].islower() else " "
            parts[-1][1] += sep + s
    # Keep list introductions with the first item when packing.
    joined = []
    for pos, s in parts:
        if (
            joined
            and (joined[-1][1].endswith(":") or QUAL.match(s))
            and joined[-1][1] != title
        ):
            joined[-1][1] += "\n" + s
        else:
            joined.append([pos, s])
    return joined


def split_long(start, s, source, count):
    # Map normalized boundaries back by counting retained characters. Moving a
    # detached marker changes order only inside its line, never across sentences.
    if count(s) <= LIMIT or " … " in s or "\t" in s:
        return [(start, s)]
    boundaries = [0]
    for m in re.finditer(r"(?<=[.!?]) +(?=[A-ZÁÉÍÓÚ])|(?<=[,;]) +", s):
        before, after = s[: m.start()], s[m.end() :]
        if (
            before.count("(") > before.count(")")
            or QUAL.match(after)
            or after.startswith(("or ", "and "))
        ):
            continue
        if before.endswith((",", ";")):
            # Enumerations only. Keep dosing instructions and conditions intact.
            if s.count(",") < 8 or re.search(
                r"\d|\b(?:if|unless|except|not|only|no|si)\b", s, re.IGNORECASE
            ):
                continue
        elif re.search(r"\b(?:Dr|Mr|Mrs|Ms|e\.g|i\.e|vs|No)\.$", before):
            continue
        boundaries.append(m.end())
    result = []
    for left, right in zip(boundaries, boundaries[1:] + [len(s)]):
        offset = start
        if left:
            remaining = len(fingerprint(s[:left]))
            while remaining:
                remaining -= bool(fingerprint(source[offset]))
                offset += 1
            while source[offset].isspace():
                offset += 1
        result.append((offset, s[left:right].strip()))
    return result


def pack(title, group, count, source):
    offset = group[0].start
    current = ""
    for start, para in paragraphs(title, group):
        for pos, s in split_long(start, para, source, count):
            sep = "\n" if pos == start else " "
            if (
                current
                and count(current + sep + s) > LIMIT
                and not (current == title or QUAL.match(s))
            ):
                yield offset, current
                current = ""
            if not current:
                offset = pos
            current = (current + sep + s).strip()
    if current:
        yield offset, current


def fingerprint(s):
    return re.sub(r"\s|\u00ad", "", re.sub(MARK, "•", leaders(s)))


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def product(m):
    raw = m["registered_strength_and_form"]
    match = FORM.search(raw)
    check(match, raw)
    return dict(
        m,
        strength=re.sub(r" per$", "", raw[: match.start()].strip()),
        formulation=raw[match.start() :],
    )


def build(doc, pdf_path, vision, count, *, refined=False):
    lid = doc["leaflet_id"]
    digest = doc["source_pdf_sha256"]
    check(sha256(pdf_path.read_bytes()).hexdigest() == digest, lid)
    source = doc["canonical_text"]
    pages = doc["pages"]
    items, audits, offsets = [], [], []
    with pymupdf.open(pdf_path) as pdf:
        check(len(pdf) == len(pages) == doc["page_count"], lid)
        for n, p in enumerate(pages, 1):
            raw = p["text"]
            check(p["page"] == n and source[p["start"] : p["end"]] == raw, lid)
            flags = set(p["review_flags"])
            rendered = (vision / f"{digest}-{n}.png.txt").read_text()
            audit = compare(raw, rendered, pdf[n - 1].get_text(), flags)
            if lid == "PIL-dd1ea1d47f081bfb" and n == 1:
                flags.add("confirmed_dose_ocr_error")
            if lid == "PIL-04c6196436c095f3" and n == 1:
                flags.add("source_pregnancy_wording")
            if len(raw) < 200 and len(rendered) > 5 * len(raw):
                flags.add("severe_text_loss")
            stop = pages[n]["start"] if n < len(pages) else len(source)
            ordered = ordered_page(
                p, doc["primary_product_id"], flags, source, stop, offsets
            )
            items.extend(lines(ordered, flags))
            audits.append(dict(page=n, flags=sorted(flags), **audit))
    products = [product(m) for m in doc["product_mappings"]]
    primary = next(m for m in products if m["product_id"] == doc["primary_product_id"])
    base = {
        k: primary[k]
        for k in (
            "product_id",
            "brand",
            "active_ingredients",
            "strength",
            "formulation",
        )
    }
    base.update(
        leaflet_id=lid,
        product_mappings=products,
        language=doc["language"],
        group_id=doc["group_id"],
        source_pdf_sha256=digest,
    )
    check(sorted(offsets) == list(range(len(source))), lid)
    reading = "".join(source[i] for i in offsets)
    if refined:
        from .refine import clinical_pack, combine, join_headings, refined_heading

        groups = sections(items, refined_heading)
    else:
        groups = sections(items)
    titles = {fingerprint(t.lower()) for t, _ in groups if t}
    titles.update(
        fingerprint(a.text.lower())
        for _, body in groups
        for a in body[1:]
        if re.match(r"^[1-6][.)]? ", a.text) and heading(a.text)
    )
    for audit, p in zip(audits, pages):
        possible = [
            s
            for s in p["text"].splitlines()
            if (
                re.match(r"^[1-6][ .)]{1,3}[A-ZÁÉÍÓÚ]", s)
                or s.endswith("?")
                or (
                    SHORT.fullmatch(s)
                    and len(s.split()) <= 10
                    and not s.endswith((".", ","))
                )
            )
            and not any(fingerprint(s.lower()) in t for t in titles)
        ]
        if possible:
            audit["unassigned_heading_candidates"] = possible
            audit["flags"].append("check_section_boundaries")
    chunks = []
    if refined:
        groups = join_headings(groups)
    segment = clinical_pack if refined else pack
    for j, (title, group) in enumerate(groups, 1):
        for start, s in segment(title, group, count, reading):
            context = {}
            if refined and title and len(group) > 1:
                context = {
                    "heading_lines": group[0].text.splitlines(),
                    "heading_spans": spans_for(
                        offsets[group[0].start : group[1].start]
                    ),
                }
            chunks.append(
                dict(
                    base,
                    **context,
                    chunk_id=f"{lid}-{len(chunks) + 1:04}",
                    section_id=j,
                    section_heading=title,
                    text=s,
                    start=start,
                    token_count=count(s),
                )
            )
    check(chunks and chunks[0]["start"] == 0, lid)
    check({c["section_id"] for c in chunks} == set(range(1, len(groups) + 1)), lid)
    if refined:
        chunks = combine(chunks, count)
    for i, c in enumerate(chunks):
        start = c["start"]
        end = c["end"] = chunks[i + 1]["start"] if i + 1 < len(chunks) else len(source)
        spans = c["source_spans"] = spans_for(offsets[start:end])
        c["start"] = min(a for a, b in spans)
        c["end"] = max(b for a, b in spans)
        nums = c["pages"] = [
            p["page"] for p in pages if start < p["end"] and end > p["start"]
        ]
        flags = {f for n in nums for f in audits[n - 1]["flags"]}
        if "7 to 12 years: 10to" not in c["text"]:
            flags.discard("confirmed_dose_ocr_error")
        if "Pregnancy category C" not in c["text"]:
            flags.discard("source_pregnancy_wording")
        if c["token_count"] > LIMIT:
            flags.add("over_target")
        if not any(t for t, _ in groups):
            flags.add("no_headings")
        # Detached bullets may move within the span. All other characters stay ordered.
        x, y = map(fingerprint, ("".join(source[a:b] for a, b in spans), c["text"]))
        check(
            nums
            and x
            and x.replace("•", "") == y.replace("•", "")
            and Counter(x) == Counter(y),
            (lid, start, x[:400], y[:400]),
        )
        c["quality_flags"] = sorted(flags)
    return chunks, audits


PATTERNS = {
    "negation": r"\b(?:not|no|never|without|avoid|cannot|mustn't|don't|nunca|sin|evite)\b",
    "pregnancy": r"\b(?:pregnan\w*|breast[- ]?feed\w*|lactan\w*|embaraz\w*)",
    "age": r"\b\d+(?:\s*(?:to|a|[-–])\s*\d+)?\s*[- ]?(?:years?|months?|años?|meses|yrs?)\b",
    "dose": r"\d+(?:[.,]\d+)?\s*(?:mcg|µg|mg|ml|kg|g|%|tablets?|capsules?|hours?|horas?|comprimidos?)\b",
}


def compare(raw, rendered, native, flags):
    def words(s):
        return Counter(re.findall(r"\w+", s.lower()))

    a, b = words(raw), words(rendered)
    missing = b - a
    if not b or sum(missing.values()) > max(4, 0.05 * b.total()):
        flags.add("check_missing_text")
    if (words(native) - a).total() > 5:
        flags.add("native_text_difference")
    if re.search(
        r"[a-z]{3,}[A-Z][a-z]{3,}|[a-z]\.[A-Z][a-z]|[a-zA-Z]{23,}|\d+to\d*", raw
    ):
        flags.add("possible_merged_words")
    if len(raw.splitlines()) > 10 and len(raw) / len(raw.splitlines()) < 30:
        flags.add("fragmented_lines")

    # Compare relative order of unique word triples, ignoring repeated boilerplate.
    def anchors(s):
        tokens = re.findall(r"\w+", s.lower())
        triples = list(zip(tokens, tokens[1:], tokens[2:]))
        freq = Counter(triples)
        return {v: i for i, v in enumerate(triples) if freq[v] == 1}

    order = anchors(raw)
    positions = [order[v] for v in anchors(rendered) if v in order]
    jumps = sum(x - y > 8 for x, y in itertools.pairwise(positions))
    if jumps:
        flags.add("check_reading_order")
    if re.search(r"\b\d \d+ *(?:years?|mg|ml|months?|años?)\b", raw, re.IGNORECASE):
        flags.add("check_split_number")
    diffs = {}
    for key, pattern in PATTERNS.items():

        def features(s, pattern=pattern):
            return Counter(re.sub(r"\s", "", v) for v in re.findall(pattern, s.lower()))

        x, y = features(raw), features(rendered)
        if x != y:
            flags.add("check_" + key)
            diffs[key] = {
                "canonical_only": x - y,
                "vision_only": y - x,
                "canonical_lines": [
                    s for s in raw.splitlines() if re.search(pattern, s, re.IGNORECASE)
                ],
                "vision_lines": [
                    s
                    for s in rendered.splitlines()
                    if re.search(pattern, s, re.IGNORECASE)
                ],
            }
    return {
        "order_reversals": jumps,
        "clinical_differences": diffs,
        "vision_only_words": missing.most_common(12),
    }


def publish(root, out, rows, reports, count):
    grouped = defaultdict(list)
    check(len({c["chunk_id"] for c in rows}) == len(rows), "Duplicate ID")
    for c in rows:
        grouped[c["leaflet_id"]].append(c)
        check(
            c["token_count"] == count(c["text"])
            and all(
                c[k]
                for k in (
                    "product_id",
                    "strength",
                    "formulation",
                    "brand",
                    "active_ingredients",
                    "pages",
                    "text",
                )
            ),
            c["chunk_id"],
        )
    for lid, report in reports.items():
        chunks = grouped[lid]
        check(all(a < b for c in chunks for a, b in c["source_spans"]), lid)
        spans = sorted(span for c in chunks for span in c["source_spans"])
        check(
            spans[-1][1] == report["canonical_length"]
            and spans[0][0] == 0
            and all(a < b and b == x for (a, b), (x, y) in itertools.pairwise(spans)),
            lid,
        )
        report["flags"] = sorted({f for c in chunks for f in c["quality_flags"]})
        report["sections"] = chunks[-1]["section_id"]
        report["chunks"] = len(chunks)
        report["max_tokens"] = max(c["token_count"] for c in chunks)
        report["priority"] = priority(report["flags"])

    def rank(lid):
        r = reports[lid]
        return (
            r["priority"] == "P0",
            not r["screened"],
            r["language"] != "English",
            "verify_ocr_text_against_page" in r["flags"],
            lid,
        )

    selected = set()
    for group in range(1, 11):
        candidates = [lid for lid, r in reports.items() if r["group"] == group]
        selected.update(sorted(candidates, key=rank)[:10])
    check(len(selected) == 100, "Group quota")
    subset = [c for c in rows if c["leaflet_id"] in selected]
    target = out / "chunks_100.jsonl"
    target.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in subset))
    check(
        [json.loads(l) for l in target.read_text().splitlines()] == subset,
        "JSONL roundtrip",
    )
    dest = root / "preprocessing/03_passages/history/reports"
    dest.mkdir(parents=True, exist_ok=True)
    with (root / "preprocessing/01_selection/inputs/previous_selection.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "priority",
                "selected",
                "leaflet_id",
                "product_id",
                "group",
                "language",
                "screened",
                "sections",
                "chunks",
                "max_tokens",
                "clinical_check_pages",
                "flags",
                "json_sha256",
            ]
        )
        for lid, r in sorted(
            reports.items(), key=lambda pair: (pair[1]["priority"], pair[0])
        ):
            r["selected"] = lid in selected
            checks = [str(p["page"]) for p in r["pages"] if p["clinical_differences"]]
            writer.writerow(
                [
                    r["priority"],
                    r["selected"],
                    lid,
                    r["product"],
                    r["group"],
                    r["language"],
                    r["screened"],
                    r["sections"],
                    r["chunks"],
                    r["max_tokens"],
                    "|".join(checks),
                    "|".join(r["flags"]),
                    r["json_sha256"],
                ]
            )
    summary = [
        "# Passage quality control",
        "",
        "Draft for manual review. The 100-leaflet subset is provisional. See [selection and methods](../README.md).",
        "",
        "| Measure | Selected | Full pool |",
        "|---|---:|---:|",
    ]

    def metrics(chunk_list):
        docs = [reports[lid] for lid in {c["leaflet_id"] for c in chunk_list}]
        pages = [page for d in docs for page in d["pages"]]
        freq = Counter(" ".join(c["text"].split()) for c in chunk_list)
        return {
            "Leaflets": len(docs),
            "Screened leaflets": sum(d["screened"] for d in docs),
            "Spanish leaflets": sum(d["language"] == "Spanish" for d in docs),
            "Pages": len(pages),
            "Sections including preambles": sum(d["sections"] for d in docs),
            "Chunks": len(chunk_list),
            "Maximum tokens": max(c["token_count"] for c in chunk_list),
            "Chunks above 250": sum(c["token_count"] > LIMIT for c in chunk_list),
            "Exact duplicate groups after whitespace folding": sum(
                v > 1 for v in freq.values()
            ),
            "Documents without detected headings": sum(
                "no_headings" in d["flags"] for d in docs
            ),
            "Pages with unmatched heading candidates": sum(
                "check_section_boundaries" in p["flags"] for p in pages
            ),
            "Pages with reconstructed columns": sum(
                "reconstructed_columns" in p["flags"] for p in pages
            ),
            **{
                f"Pages with {key} differences": sum(
                    key in p["clinical_differences"] for p in pages
                )
                for key in PATTERNS
            },
            **{
                f"{key} documents": sum(d["priority"] == key for d in docs)
                for key in ("P0", "P1", "P2", "P3")
            },
        }

    full = metrics(rows)
    for name, value in metrics(subset).items():
        summary.append(f"| {name} | {value} | {full[name]} |")
    summary.extend(
        [
            "",
            "## Visual findings",
            "",
            "- DRP-6328, page 1. Two panels are visible but only 64 canonical characters remain. Excluded from the 100. Re-extract from the render before use.",
            "- DRP-11228-01, page 1. The printed 7–12 year dose reads 10 to 15 mL. OCR corrupts that range and other ages. Review the entire dosing block.",
            "- DR-XY34979, page 1. The PDF says “it is known whether” in the pregnancy warning and refers to a syrup on a capsule insert. The child restriction includes “younger than 4 years” and the dosage line says one capsule every six hours. Preserve the printed wording and refer the inconsistency for review.",
            "- DR-XY42700, page 1. The original order mixed application instructions into the pregnancy paragraph. Panel sorting restores the qualification about professional direction.",
            "",
            "## Interpretation",
            "",
            "PDF hashes, page counts, page slices, complete canonical span coverage, non-formatting character retention, detected section coverage, required product fields, unique chunk IDs and token recounts passed. These checks cannot prove PDF completeness or correct clinical meaning.",
            "",
            "The [review queue](../../../01_selection/inputs/previous_selection.csv) lists every document. P0 identifies confirmed problems, P1 possible clinical differences or missing content, P2 other layout or extraction flags and P3 remaining documents. Independent OCR is noisy. Differences are review prompts and agreement cannot rule out errors. Inspect the original render before accepting a passage.",
            "",
            "Local audit.json contains page evidence and duplicates.json lists matching chunk IDs across the pool. Repeated content remains in both datasets.",
        ]
    )
    (dest / "passage_qc.md").write_text("\n".join(summary) + "\n")


def priority(flags):
    if {
        "severe_text_loss",
        "confirmed_dose_ocr_error",
        "source_pregnancy_wording",
    }.intersection(flags):
        return "P0"
    if any("check_" + key in flags for key in (*PATTERNS, "missing_text")):
        return "P1"
    return "P2" if flags else "P3"


def token_counter():
    candidates = (
        [Path(os.environ["MEDILEAF_TOKENIZER"])]
        if "MEDILEAF_TOKENIZER" in os.environ
        else Path.home().glob(".cache/huggingface/hub/*/snapshots/*/tokenizer.json")
    )
    tok_path = next(
        (p for p in candidates if sha256(p.read_bytes()).hexdigest() == TOKEN_SHA), None
    )
    check(tok_path, "Set MEDILEAF_TOKENIZER to the pinned tokenizer.json")
    tokenizer = Tokenizer.from_file(str(tok_path))
    tokenizer.no_truncation()
    tokenizer.no_padding()

    def count(s):
        return len(tokenizer.encode(s, add_special_tokens=False).ids)

    return count


def run(root, ids=()):
    directory = root / "resources/PIL Text Extraction"
    vision = root / "preprocessing/01_selection/inputs/vision"
    count = token_counter()
    rows, reports = [], {}
    for path in sorted((directory / "step4_direct").glob("*.json")):
        if ids and path.stem not in ids:
            continue
        doc = json.loads(path.read_text())
        check(
            path.stem == doc["leaflet_id"] == "PIL-" + doc["source_pdf_sha256"][:16],
            path,
        )
        chunks, pages = build(
            doc, root / "resources" / doc["source_pdf"], vision, count
        )
        rows.extend(chunks)
        reports[path.stem] = {
            "product": doc["primary_product_id"],
            "pdf": doc["source_pdf"],
            "canonical_length": len(doc["canonical_text"]),
            "group": doc["group_id"],
            "language": doc["language"],
            "screened": (directory / "step4_screened" / path.name).exists(),
            "json_sha256": sha256(path.read_bytes()).hexdigest(),
            "pages": pages,
        }
    check(len(reports) == (len(ids) if ids else 117), "Incomplete input")
    out = root / "preprocessing/03_passages/history" / ("pilot" if ids else "passages")
    out.mkdir(parents=True, exist_ok=True)
    by_text = defaultdict(list)
    for c in rows:
        by_text[" ".join(c["text"].split())].append(c["chunk_id"])
    duplicates = [group for group in by_text.values() if len(group) > 1]
    (out / "build.json").write_text(
        json.dumps(
            {
                "tokenizer_sha256": TOKEN_SHA,
                "limit": LIMIT,
                "special_tokens": False,
                "vision_sha256": {
                    p.name: sha256(p.read_bytes()).hexdigest()
                    for p in sorted(vision.glob("*.png.txt"))
                    if "PIL-" + p.name[:16] in reports
                },
            },
            indent=2,
        )
    )
    (out / "duplicates.json").write_text(json.dumps(duplicates, indent=2))
    for c in rows:
        if len(by_text[" ".join(c["text"].split())]) > 1:
            c["quality_flags"].append("duplicate_content")
    if not ids:
        publish(root, out, rows, reports, count)
    (out / "chunks.jsonl").write_text(
        "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in rows)
    )
    (out / "audit.json").write_text(json.dumps(reports, ensure_ascii=False, indent=2))
    return {
        "documents": len(reports),
        "chunks": len(rows),
        "over": sum(c["token_count"] > LIMIT for c in rows),
    }


if __name__ == "__main__":
    import sys

    print(run(Path.cwd(), sys.argv[1:]))
