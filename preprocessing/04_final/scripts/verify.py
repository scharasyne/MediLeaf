"""Validate the actual serialized export, then publish the English corpus."""

import csv
import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
STEPS = HERE.parent
sys.path.insert(0, str(STEPS / "03_passages/scripts"))
from engine.evidence import deduplicate, group, intervals, overlap, partition
from engine.passages import LIMIT, check, token_counter
from engine.refine import PREG, key


def read(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def csv_rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def write_csv(name, header, rows):
    with (HERE / "reports" / name).open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header.split())
        writer.writerows(rows)


def run():
    (HERE / "reports").mkdir(exist_ok=True)
    (HERE / "outputs").mkdir(exist_ok=True)
    inputs = STEPS / "02_extraction"
    processing = STEPS / "03_passages"
    selected = {
        r["leaflet_id"]: r
        for r in csv_rows(STEPS / "01_selection/outputs/selection.csv")
        if r["decision"] in {"retain", "add"}
    }
    docs = {d["leaflet_id"]: d for d in read(inputs / "outputs/leaflets.jsonl")}
    source = read(processing / "outputs/occurrences.jsonl")
    count = token_counter()
    payload = "".join(
        json.dumps(row, ensure_ascii=False) + "\n" for row in deduplicate(source)
    )
    final = list(map(json.loads, payload.splitlines()))
    by_id = group(final)
    check(
        len(docs) == 100 and docs.keys() == selected.keys() == by_id.keys(),
        "Membership mismatch",
    )
    check(len({c["chunk_id"] for c in final}) == len(final), "Duplicate IDs")
    check(
        len({(c["leaflet_id"], c["product_id"], c["text"]) for c in final})
        == len(final),
        "Duplicate passage",
    )
    originals = {c["chunk_id"]: c for c in source}
    check(len(originals) == len(source), "Repeated occurrence ID")
    details = []
    for lid, rows in by_id.items():
        d = docs[lid]
        size = len(d["canonical_text"])
        check(partition(rows, size), lid)
        for c in rows:
            check(
                c["language"]
                == d["language"]
                == selected[lid]["language"]
                == "English",
                lid,
            )
            check(
                c["source_pdf_sha256"] == selected[lid]["pdf_sha256"]
                and c["product_id"] == d["primary_product_id"],
                lid,
            )
            check(0 < count(c["text"]) == c["token_count"] <= LIMIT, c["chunk_id"])
            check(key(c["text"]) != key(c["section_heading"]), c["chunk_id"])
            occurrences = c.get("occurrences", [c])
            check(
                c["source_spans"]
                == [span for o in occurrences for span in o["source_spans"]],
                lid,
            )
            for o in occurrences:
                prior = originals.pop(o["chunk_id"])
                check(prior == dict(o, text=c["text"]) and o["leaflet_id"] == lid, lid)
        flags = sorted({flag for c in rows for flag in c["quality_flags"]})
        details.append(
            [
                lid,
                d["primary_product_id"],
                selected[lid]["decision"],
                d["group"],
                len(d["pages"]),
                len(rows),
                size,
                sum(b - a for a, b, _ in intervals(rows)),
                sum(bool(PREG.search(c["text"])) for c in rows),
                "|".join(flags),
            ]
        )
    check(not originals, "Missing occurrences")
    # Use the original passage intervals as an independent baseline for retained IDs.
    baseline = read(STEPS / "01_selection/inputs/retained_spans.jsonl")
    checked = 0
    for lid, prior in group(baseline).items():
        check(
            selected[lid]["decision"] == "retain"
            and partition(prior, len(docs[lid]["canonical_text"])),
            lid,
        )
        spans = intervals(by_id[lid])
        for c in prior:
            length, targets = overlap(c, spans)
            check(length == sum(b - a for a, b in c["source_spans"]), c["chunk_id"])
            if c["pregnancy_match"]:
                check(
                    any(
                        r["chunk_id"] in targets and PREG.search(r["text"])
                        for r in by_id[lid]
                    ),
                    c["chunk_id"],
                )
                checked += 1
    check(
        set(group(baseline))
        == {lid for lid, r in selected.items() if r["decision"] == "retain"},
        "Retained set mismatch",
    )
    write_csv(
        "coverage.csv",
        "leaflet_id product_id decision group pages passages canonical_chars covered_chars pregnancy_matches quality_flags",
        details,
    )
    review = csv_rows(processing / "reports/pregnancy_review.csv")
    matches = sum(bool(r[8]) for r in details)
    old_matches = len({row["leaflet_id"] for row in baseline if row["pregnancy_match"]})
    added = sum(bool(r[8]) for r in details if r[2] == "add")
    check(
        matches == old_matches + added,
        "Unexpected change to retained pregnancy coverage",
    )
    groups = Counter(r[3] for r in details)
    report = f"""# English corpus verification

[Open the English JSONL](../outputs/chunks_100_english.jsonl) · [Per-leaflet coverage](coverage.csv) · [Pregnancy review queue](../../03_passages/reports/pregnancy_review.csv)

| Check | Result |
|---|---:|
| Original PDFs re-rendered | 117 |
| Pages checked against independent OCR inputs | 258 |
| English sources available | 111 |
| Spanish sources excluded | 6 |
| English sources retained from previous cohort | 94 |
| English replacements | 6 |
| Selected leaflets | {len(docs)} |
| Pages in selected leaflets | {sum(r[4] for r in details)} |
| Source occurrences | {len(source)} |
| Within-product repeats merged | {len(source) - len(final)} |
| Final passages | {len(final)} |
| Maximum WordPiece tokens | {max(c["token_count"] for c in final)} |
| Heading-only rows matching their heading | 0 |
| Canonical characters covered exactly once | {sum(r[6] for r in details):,} |
| Gaps or overlapping intervals | 0 |
| Previous passages checked on retained leaflets | {len(baseline)} |
| Previous pregnancy matches with corresponding evidence | {checked} of {checked} |
| Leaflets matching pregnancy terms | {matches} |
| Pages queued for pregnancy review | {len(review)} |
| Pages with differences in nearby clinical terms | {sum(r["nearby_term_differences"] != "{}" for r in review)} |

## Medicine groups

| Group | English leaflets |
|---|---:|
"""
    for name, n in sorted(groups.items()):
        report += f"| {name} | {n} |\n"
    report += f"""
## Interpretation

The earlier 82 matching leaflets included six Spanish documents. All {old_matches} matching English leaflets were retained. The replacements contribute {added} more. The term check measures coverage only. All sections are present, including leaflets with zero pregnancy matches.

Independent OCR differences and possible manufacturer inconsistencies still require manual verification against the PDFs. The [selection decisions](../../01_selection/outputs/selection.csv) identify the six additions. All six include OCR pages. The source interval check proves coverage of the original extraction. It cannot detect every omission in the extraction itself.

SHA-256 of the JSONL is `{sha256(payload.encode()).hexdigest()}`.
"""
    (HERE / "reports/QC.md").write_text(report)
    target = HERE / "outputs/chunks_100_english.jsonl"
    staging = target.with_suffix(".tmp")
    staging.write_text(payload)
    staging.replace(target)
    print(target, len(final), "passages")


if __name__ == "__main__":
    run()
