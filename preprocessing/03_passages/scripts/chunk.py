"""Build and independently check all section-aware occurrences."""

import csv
import json
from pathlib import Path

from engine.passages import check, token_counter
from engine.refine import process_document

HERE = Path(__file__).resolve().parents[1]
source = HERE.parent / "02_extraction/outputs"


def run():
    (HERE / "reports").mkdir(exist_ok=True)
    (HERE / "outputs").mkdir(exist_ok=True)
    count = token_counter()
    rows = []
    review = []
    audits = {}
    for line in (source / "leaflets.jsonl").read_text().splitlines():
        doc = json.loads(line)
        lid = doc["leaflet_id"]
        check(doc["language"] == "English" and lid not in audits, lid)
        chunks, audit, checks = process_document(
            doc, HERE.parents[1] / "resources" / doc["source_pdf"],
            HERE.parent / "01_selection/inputs/vision", count,
        )
        audits[lid] = audit
        review.extend(checks)
        rows.extend(chunks)

    check(len(audits) == 100, "Incomplete cohort")
    (HERE / "outputs/occurrences.jsonl").write_text(
        "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in rows)
    )
    (HERE / "reports/page_audit.json").write_text(
        json.dumps(audits, indent=2, ensure_ascii=False)
    )
    with (HERE / "reports/pregnancy_review.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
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
    print(len(rows), "occurrences", len(review), "pages in pregnancy review")


if __name__ == "__main__":
    run()
