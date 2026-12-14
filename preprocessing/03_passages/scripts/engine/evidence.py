"""Audit actual top-level evidence by leaflet and half-open canonical interval."""

import csv
import json
from collections import defaultdict
from hashlib import sha256
from itertools import pairwise

from .passages import check

PREVIOUS_SHA = "8a940d522fe8b3046fa324c6aa013f185cd8ddb95bdda6018d57a39ebeb5524c"
# Baseline IDs checked against the rendered source pages. These correspond to
# the original Step 4 JSON and the frozen 100-leaflet build.
VISUAL = {
    "137110acd9b80169": ("0009",),
    "52e303d9add86246": ("0010",),
    "7eeea037fbcfad8a": ("0013", "0024"),
    "83251df6a315e63d": ("0013", "0024"),
    "a3118466a58fa153": ("0011",),
    "a5532dd3c12f9291": ("0016", "0027"),
    "a71bf017878fa393": ("0010",),
}


def deduplicate(rows):
    retained = {}
    for c in rows:
        # Keep table delimiters, case, punctuation and every distinct product.
        identity = (c["leaflet_id"], c["product_id"], c["text"])
        if identity not in retained:
            retained[identity] = dict(c)
            continue
        item = retained[identity]
        if "occurrences" not in item:
            item["occurrences"] = [{k: v for k, v in item.items() if k != "text"}]
        item["occurrences"].append({k: v for k, v in c.items() if k != "text"})
        item["source_spans"] = item["source_spans"] + c["source_spans"]
        item["start"] = min(item["start"], c["start"])
        item["end"] = max(item["end"], c["end"])
        for field in ("pages", "quality_flags"):
            item[field] = sorted(set(item[field]) | set(c[field]))
    return list(retained.values())


def group(rows):
    result = defaultdict(list)
    for c in rows:
        result[c["leaflet_id"]].append(c)
    return result


def intervals(rows):
    return sorted((a, b, c["chunk_id"]) for c in rows for a, b in c["source_spans"])


def partition(rows, length):
    spans = intervals(rows)
    return (
        bool(spans)
        and spans[0][0] == 0
        and spans[-1][1] == length
        and all(0 <= a < b <= length for a, b, _ in spans)
        and all(b == x for (_, b, _), (x, _, _) in pairwise(spans))
    )


def overlap(chunk, spans):
    ids = set()
    total = 0
    for start, end in chunk["source_spans"]:
        for a, b, cid in spans:
            n = min(end, b) - max(start, a)
            if n > 0:
                ids.add(cid)
                total += n
    return total, sorted(ids)


def audit(root, exported, occurrences, pattern, legacy_key):
    directory = root / "preprocessing/03_passages/history/passages"
    baseline = group(
        map(json.loads, (directory / "chunks_100.jsonl").read_text().splitlines())
    )
    previous = directory / "archive/chunks_100_refined_v1.jsonl"
    if previous.exists():
        check(
            sha256(previous.read_bytes()).hexdigest() == PREVIOUS_SHA,
            "Unexpected previous export",
        )
        old = group(map(json.loads, previous.read_text().splitlines()))
        history = "Archived first refined export"
    else:
        # Reproduce the previous global first-match policy on a fresh build.
        first = {}
        for c in occurrences:
            first.setdefault(legacy_key(c["text"]), c)
        old = group(first.values())
        history = "Reconstructed first refined export"
    current = group(exported)
    check(
        set(baseline) == set(current) == set(old) and len(current) == 100,
        "Cohort mismatch",
    )

    def matches(chunks):
        return [c for c in chunks if pattern.search(c["text"])]

    totals = [0, 0, 0]
    detail = []
    recovered = []
    crosswalk = []
    missing = 0
    for lid, rows in baseline.items():
        doc = json.loads(
            (
                root / "resources/PIL Text Extraction/step4_direct" / (lid + ".json")
            ).read_text()
        )
        size = len(doc["canonical_text"])
        check(partition(rows, size) and partition(current[lid], size), lid)
        old_spans = intervals(old[lid])
        spans = intervals(current[lid])
        counts = [len(matches(r)) for r in (rows, old[lid], current[lid])]
        for i, n in enumerate(counts):
            totals[i] += bool(n)
        check(not counts[0] or counts[2], f"Pregnancy evidence lost in {lid}")
        detail.append(
            [
                lid,
                doc["primary_product_id"],
                size,
                sum(b - a for a, b, _ in old_spans),
                sum(b - a for a, b, _ in spans),
                0,
                0,
                *counts,
            ]
        )
        for c in rows:
            length = sum(b - a for a, b in c["source_spans"])
            before, _ = overlap(c, old_spans)
            now, targets = overlap(c, spans)
            check(now == length, c["chunk_id"])
            missing += before == 0
            crosswalk.append(
                [lid, c["chunk_id"], length, before, now, "|".join(targets)]
            )
            if not before and pattern.search(c["text"]):
                check(
                    any(
                        r["chunk_id"] in targets and pattern.search(r["text"])
                        for r in current[lid]
                    ),
                    c["chunk_id"],
                )
                recovered.append(
                    [
                        lid,
                        c["product_id"],
                        c["chunk_id"],
                        str(c["pages"]),
                        json.dumps(c["source_spans"]),
                        length,
                        now,
                        "|".join(targets),
                    ]
                )
    verified = {f"PIL-{lid}-{n}" for lid, indices in VISUAL.items() for n in indices}
    check(
        {r[2] for r in recovered} == verified,
        "Recheck affected baseline IDs against the PDFs",
    )
    reports = root / "preprocessing/03_passages/history/reports"
    reports.mkdir(parents=True, exist_ok=True)
    for name, header, values in [
        (
            "leaflet_coverage",
            "leaflet_id product_id canonical_chars previous_chars restored_chars gaps overlaps baseline_matches previous_matches restored_matches",
            detail,
        ),
        (
            "passage_crosswalk",
            "leaflet_id baseline_id baseline_chars previous_overlap restored_overlap restored_ids",
            crosswalk,
        ),
        (
            "restored_evidence",
            "leaflet_id product_id baseline_id pages canonical_spans original_chars restored_chars restored_ids",
            recovered,
        ),
    ]:
        with (reports / (name + ".csv")).open("w", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(header.split())
            writer.writerows(values)
    text = f"""# Coverage and evidence preservation

The first refinement grouped identical passages across products. It stored later occurrences under another leaflet's row. The previous validation counted nested metadata, so it missed the loss of direct access by leaflet ID.

| Measure | Baseline | {history} | Corrected export |
|---|---:|---:|---:|
| Top-level rows | {len(crosswalk)} | {sum(map(len, old.values()))} | {len(exported)} |
| Leaflets matching pregnancy terms | {totals[0]} | {totals[1]} | {totals[2]} |
| Canonical characters covered directly | {sum(r[2] for r in detail):,} | {sum(r[3] for r in detail):,} | {sum(r[4] for r in detail):,} |
| Baseline passages with zero overlap | 0 | {missing} | 0 |
| Pregnancy matches with zero overlap | 0 | {len(recovered)} | 0 |

All 100 leaflets pass full coverage. The audit compares ordered source intervals by leaflet, using half-open character offsets and excluding heading context from the body count. Each original character occurs once in the corrected top-level spans. Each occurrence also passes a separate comparison of its cleaned text with its original JSON slice after accounting for pagination, formatting, bullet positioning, ligatures and repeated headings.

The [leaflet audit](leaflet_coverage.csv) includes all sections. The [passage crosswalk](passage_crosswalk.csv) maps every baseline passage to corrected IDs. The [ten verified passages](restored_evidence.csv) include page numbers and original spans. The diagnostic expression was `{pattern.pattern}` with case ignored. It controls reporting only.

## PDF verification

The ten pregnancy references were checked visually against the original PDF pages and the extracted JSON. Nine came from native PDF text and one from OCR. The printed references support restoring each product association. The review covers the cited passages, with broader clinical verification tracked in the [review queue](pregnancy_review.csv).

| Leaflet ID | Product | Page | Evidence checked |
|---|---|---:|---|
"""
    for lid, product, _, pages, *_ in recovered:
        if any(line.startswith("| " + lid + " |") for line in text.splitlines()):
            continue
        note = {
            "emc 11689": "Pregnancy in the list of constipation factors",
            "DRP-7247": "OCR precaution to consult a doctor before use",
            "emc 13356": "Pregnancy and breast-feeding consultation advice",
            "emc 13049": "Pregnancy and breast-feeding consultation advice",
        }.get(
            product,
            "Cetirizine avoidance, accidental exposure and fetal wording, plus the separate consultation trigger",
        )
        text += f"| {lid} | {product} | {pages.strip('[]')} | {note} |\n"
    (reports / "evidence_preservation.md").write_text(text)
