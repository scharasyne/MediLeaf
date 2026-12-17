"""Organize the frozen PH cohort and publish only source-reviewed transcriptions."""

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unicodedata
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import pymupdf

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "rag")]
from build_corpus import validate_document
from medileaf.corpus import hash_pdf, read_csv, read_json, resolved_child, write_csv, write_json

FROZEN = ROOT / "resources" / "Final 100 PIL Dataset"
STEP4 = FROZEN / "Step 4 Text Extraction"
INPUTS = HERE / "inputs"
FDA_HOST = "verification.fda.gov.ph"


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def indexed(rows, *fields):
    index = {tuple(row[field] for field in fields): row for row in rows}
    if len(index) != len(rows):
        raise ValueError(f"Duplicate key in {fields}")
    return index


def registration_check(mapping, source_hash, as_of, reviewed_text, portal_review=None, require_live=False):
    product = mapping["product_id"]
    if portal_review:
        if (
            portal_review["decision"] not in {"confirmed", "unresolved"}
            or not portal_review["reviewer"].strip()
            or not portal_review["note"].strip()
            or not portal_review["checked_on"]
        ):
            raise ValueError(f"Incomplete FDA portal review for {product}")
        if date.fromisoformat(portal_review["checked_on"]) > as_of:
            portal_review = None
    evidence = portal_review or {
        "checked_on": mapping["fda_record_checked_on"],
        "expiry": mapping["registration_expiry"],
        "classification": mapping["classification"],
        "record_url": mapping["fda_record_url"],
        "leaflet_url": mapping["fda_listed_pil_url"],
        "source_pdf_sha256": mapping["sha256"],
    }
    record = urlsplit(evidence["record_url"])
    leaflet = urlsplit(evidence["leaflet_url"])
    query = parse_qs(record.query)
    exact_record = (
        record.path == "/api/search" and query.get("q") == [product]
        or record.path in {"/drug_productsview.php", "/ALL_DrugProductsview.php"}
        and query.get("registration_number") == [product]
    )
    checks = []
    if require_live and not portal_review:
        checks.append("live_portal_review_missing")
    if portal_review and portal_review["decision"] == "unresolved":
        checks.append("live_portal_review_unresolved")
    if record.scheme != "https" or record.netloc != FDA_HOST or not exact_record:
        checks.append("no_exact_ph_fda_record_reference")
    checked_on, expiry = evidence["checked_on"], evidence["expiry"]
    if not expiry or not evidence["classification"] or not checked_on:
        checks.append("missing_cpr_evidence")
    elif not date.fromisoformat(checked_on) <= as_of <= date.fromisoformat(expiry):
        checks.append("cpr_outside_active_date_range")
    if leaflet.scheme != "https" or leaflet.netloc not in {FDA_HOST, "drive.google.com"}:
        checks.append("no_fda_leaflet_link")
    if not mapping["registered_strength_and_form"] or not mapping["ingredients"]:
        checks.append("missing_archived_product_identity")
    if evidence["source_pdf_sha256"] != source_hash:
        checks.append("frozen_pdf_differs_from_fda_linked_original")
    printed_id = "pending_transcription_review"
    if reviewed_text is not None:
        printed_pattern = re.escape(product).replace(r"\-", r"[-‐‑–—]")
        if re.search(rf"(?<![\w-]){printed_pattern}(?![\w-])", reviewed_text, flags=re.I):
            printed_id = "matched"
        else:
            printed_id = "missing"
            checks.append("exact_registration_missing_from_reviewed_text")
    supported = "supported_by_fda_ph_portal" if portal_review else "supported_by_fda_ph_archive"
    return {
        "product_id": product,
        "status": "held" if checks else supported,
        "checked_on": checked_on,
        "expiry": expiry,
        "classification": evidence["classification"],
        "printed_registration": printed_id,
        "record_url": evidence["record_url"],
        "leaflet_url": evidence["leaflet_url"],
        "reviewer": evidence.get("reviewer", ""),
        "review_note": evidence.get("note", ""),
        "reason_codes": checks,
    }


def apply_review(page, review, pdf_hash):
    original_hash = digest(page["text"])
    page["source_text_sha256"] = original_hash
    page["transcription_status"] = "pending"
    if review is None:
        return
    if (
        review["source_pdf_sha256"] != pdf_hash
        or review["source_text_sha256"] != original_hash
        or review["status"] not in {"partial", "verified"}
        or not review["reviewer"].strip()
        or not review["note"].strip()
        or (review["status"] == "verified" and review.get("language") != "English")
    ):
        raise ValueError(f"Invalid or outdated review for {review['leaflet_id']} p{page['page']}")

    if "regions" in review:
        reviewed = review["regions"]
    else:
        reviewed = [
            {"text": page["text"][region["start"]:region["end"]], "bbox": region["bbox"]}
            for region in page["regions"]
        ]
        # Apply each edit to the original region positions, from bottom to top.
        previous = len(reviewed) + 1
        for edit in sorted(review.get("edits", []), key=lambda entry: entry["start"], reverse=True):
            start = edit["start"]
            before = edit["before"]
            end = start + len(before)
            if (
                not 0 <= start <= end <= len(reviewed)
                or end > previous
                or start == previous
                or before != [region["text"] for region in reviewed[start:end]]
            ):
                raise ValueError(f"Overlapping or stale edit on page {page['page']}")
            reviewed[start:end] = edit["after"]
            previous = start
    if not reviewed:
        raise ValueError(f"Review would empty page {page['page']}")

    text, regions, cursor = [], [], 0
    for region in reviewed:
        line, box = region["text"], pymupdf.Rect(region["bbox"])
        if (
            not line.strip()
            or "\n" in line
            or not box.is_valid
            or box.is_infinite
            or not pymupdf.Rect(-1, -1, page["width_pt"] + 1, page["height_pt"] + 1).contains(box)
        ):
            raise ValueError(f"Invalid transcription region on page {page['page']}")
        regions.append({"bbox": list(box), "start": cursor, "end": cursor + len(line)})
        text.append(line)
        cursor += len(line) + 1
    page["text"] = "\n".join(text)
    page["regions"] = regions
    page["transcription_status"] = review["status"]
    page["transcription_review"] = {
        "reviewer": review["reviewer"],
        "note": review["note"],
        "text_sha256": digest(page["text"]),
    }


def refresh_offsets(document):
    cursor = 0
    for page in document["pages"]:
        page["start"] = cursor
        page["end"] = cursor + len(page["text"])
        cursor = page["end"] + 2
    canonical = "\n\n".join(page["text"] for page in document["pages"])
    document["canonical_text"] = canonical
    normalized = re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", canonical).casefold())
    document["normalized_text_sha256"] = digest(normalized)
    validate_document(document)


def stage(as_of, require_live):
    summary = read_json(STEP4 / "Extraction Summary.json")
    manifest_path = FROZEN / "Step 3 Research Manifest.csv"
    manifest_bytes = manifest_path.read_bytes()
    manifest_crlf = manifest_bytes.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    if summary["research_manifest_sha256"] not in {
        sha256(manifest_bytes).hexdigest(), sha256(manifest_crlf).hexdigest()
    }:
        raise ValueError("Step 3 manifest does not match the frozen Step 4 summary")

    mappings = defaultdict(list)
    for row in read_csv(manifest_path):
        if row["status"] == "included":
            mappings[row["leaflet_id"]].append(row)
    issues = indexed(read_csv(INPUTS / "source_issues.csv"), "leaflet_id")
    reviews = indexed(read_json(INPUTS / "page_reviews.json"), "leaflet_id", "page")
    portal_reviews = indexed(read_csv(INPUTS / "fda_reviews.csv"), "product_id")
    snapshot = read_json(FROZEN / "Corpus Snapshot.json")
    frozen = indexed(snapshot["leaflets"], "leaflet_id")
    paths = indexed([{"leaflet_id": path.stem, "path": path} for path in (STEP4 / "Leaflets").glob("*.json")],
                    "leaflet_id")
    if paths.keys() != frozen.keys() or {key[0] for key in frozen} != mappings.keys():
        raise ValueError("Snapshot, extraction files and product mappings disagree")

    documents, page_rows, registration_rows = [], [], []
    for (leaflet_id,), item in sorted(frozen.items(), key=lambda pair: (pair[1]["assigned_group"], pair[0])):
        document = read_json(paths[(leaflet_id,)]["path"])
        validate_document(document)
        pdf_path = resolved_child(FROZEN, document["source_pdf"])
        pdf_hash = hash_pdf(pdf_path)
        if (
            document["leaflet_id"] != leaflet_id
            or document["group"] != item["assigned_group"]
            or document["source_pdf"] != item["selected_file"]
            or pdf_hash != item["sha256"]
            or pdf_hash != document["source_pdf_sha256"]
            or document["product_mappings"] != mappings[leaflet_id]
            or any(row["selected_pdf_sha256"] != pdf_hash for row in mappings[leaflet_id])
        ):
            raise ValueError(f"Frozen source or product mapping mismatch for {leaflet_id}")
        with pymupdf.open(pdf_path) as pdf:
            if len(pdf) != document["page_count"]:
                raise ValueError(f"Source page count changed for {leaflet_id}")

        issue = issues.pop((leaflet_id,), None)
        if issue and issue["source_pdf_sha256"] != pdf_hash:
            raise ValueError(f"Source issue must be reassessed for changed PDF {leaflet_id}")
        for page in document["pages"]:
            apply_review(page, reviews.pop((leaflet_id, page["page"]), None), pdf_hash)
        refresh_offsets(document)
        unverified = [page["page"] for page in document["pages"] if page["transcription_status"] != "verified"]
        reviewed_text = None if unverified else document["canonical_text"]
        checks = [
            registration_check(row, pdf_hash, as_of, reviewed_text,
                               portal_reviews.pop((row["product_id"],), None), require_live)
            for row in mappings[leaflet_id]
        ]
        retained = [
            row for row, check in zip(mappings[leaflet_id], checks)
            if check["status"] != "held"
        ]
        for check in checks:
            registration_rows.append({
                "leaflet_id": leaflet_id, "group": document["group"], **check,
                "reason_codes": " | ".join(check["reason_codes"]),
            })
        holds = []
        if not retained:
            holds.append("no_supported_ph_registration_mapping")
        if unverified:
            holds.append("pages_need_verbatim_review")
        if issue:
            holds.append(issue["reason_code"])
        if document["clinical_review_status"] == "quarantined":
            holds.append("original_extraction_quarantined")

        document["release_status"] = "held" if holds else "released"
        document["hold_reasons"] = holds
        document["source_issue"] = issue["finding"] if issue else ""
        document["registration_checks"] = checks
        document["country"] = "Philippines" if retained else "Unknown"
        document["language"] = "Unknown" if unverified else "English"
        document["review_required"] = bool(holds)
        if not holds:
            document["product_mappings"] = retained
            primary = next((row for row in retained if row["product_id"] == document["primary_product_id"]),
                           retained[0])
            primary_check = next(check for check in checks if check["product_id"] == primary["product_id"])
            document.update(primary_product_id=primary["product_id"], brand=primary["brand"],
                            source_url=primary_check["leaflet_url"], printed_revision=primary["printed_revision"])
        documents.append(document)

        for page in document["pages"]:
            page_rows.append({
                "group": document["group"], "leaflet_id": leaflet_id, "page": page["page"],
                "source_pdf": document["source_pdf"], "source_pdf_sha256": pdf_hash,
                "baseline_text_sha256": page["source_text_sha256"], "text_sha256": digest(page["text"]),
                "start": page["start"], "end": page["end"],
                "transcription_status": page["transcription_status"], "release_status": document["release_status"],
                "original_flags": " | ".join(page["review_flags"]), "hold_reasons": " | ".join(holds),
                "source_issue": document["source_issue"],
            })
    if issues or reviews or portal_reviews:
        raise ValueError(f"Unknown input keys: {list(issues)} / {list(reviews)} / {list(portal_reviews)}")
    return documents, page_rows, registration_rows


def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def publish(documents, page_rows, registration_rows, as_of, require_live):
    released = [document for document in documents if document["release_status"] == "released"]
    all_pages = defaultdict(list)
    release_pages = {}
    for document in documents:
        for page in document["pages"]:
            key = digest(page["text"])
            occurrence = {
                "leaflet_id": document["leaflet_id"], "group": document["group"], "page": page["page"],
                "product_ids": [row["product_id"] for row in document["product_mappings"]],
                "source_pdf": document["source_pdf"], "source_pdf_sha256": document["source_pdf_sha256"],
                "start": page["start"], "end": page["end"], "text_sha256": key,
                "release_status": document["release_status"],
            }
            all_pages[key].append(occurrence)
            if document["release_status"] == "released":
                unique = release_pages.setdefault(key, {"text_sha256": key, "text": page["text"], "occurrences": []})
                unique["occurrences"].append(occurrence)
    duplicates = [
        {"text_sha256": key, "occurrences": occurrences}
        for key, occurrences in all_pages.items() if len(occurrences) > 1
    ]

    with TemporaryDirectory(dir=HERE, prefix=".step4-build-") as temporary:
        staging = Path(temporary)
        for document in documents:
            target = resolved_child(staging, Path(document["release_status"]) / document["group"]
                                    / f"{document['leaflet_id']}.json")
            write_json(target, document)
        write_jsonl(staging / "leaflets.jsonl", released)
        write_jsonl(staging / "unique_pages.jsonl", release_pages.values())
        reports = staging / "reports"
        write_csv(reports / "pages.csv", page_rows)
        write_csv(reports / "registrations.csv", registration_rows)
        write_json(reports / "duplicates.json", duplicates)
        write_json(reports / "summary.json", {
            "registration_assessment_date": as_of.isoformat(),
            "requires_recorded_live_fda_review": require_live,
            "leaflets": len(documents), "source_pages": len(page_rows),
            "registration_mappings": dict(Counter(row["status"] for row in registration_rows)),
            "transcription_pages": dict(Counter(row["transcription_status"] for row in page_rows)),
            "released_leaflets": len(released),
            "released_page_occurrences": sum(len(page["occurrences"]) for page in release_pages.values()),
            "released_unique_pages": len(release_pages),
            "held_leaflets": len(documents) - len(released),
            "duplicate_page_groups": len(duplicates),
        })
        payload = staging / "outputs"
        payload.mkdir()
        for path in staging.iterdir():
            if path not in {payload, reports}:
                path.rename(payload / path.name)

        installed, backups = [], []
        try:
            for path in (payload, reports):
                target = HERE / path.name
                if target.exists():
                    backup = staging / f"previous-{path.name}"
                    target.rename(backup)
                    backups.append((backup, target))
                path.rename(target)
                installed.append((target, path))
        except OSError:
            for target, path in reversed(installed):
                target.rename(path)
            for backup, target in reversed(backups):
                backup.rename(target)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    today = datetime.now(ZoneInfo("Asia/Manila")).date()
    parser.add_argument("--as-of", type=date.fromisoformat, default=today)
    parser.add_argument("--require-live-fda", action="store_true",
                        help="Release only mappings supported by a recorded FDA portal recheck")
    args = parser.parse_args()
    publish(*stage(args.as_of, args.require_live_fda), args.as_of, args.require_live_fda)


if __name__ == "__main__":
    main()
