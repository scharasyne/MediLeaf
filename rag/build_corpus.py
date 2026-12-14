"""Build the guide's Step 3 manifest and Step 4 text from the frozen FDA cohort."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import quote

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from medileaf.corpus import hash_pdf, read_csv, read_json, resolved_child, write_csv, write_json

DATASET = REPO.parent / "Final 100 PIL Dataset"
FDA = REPO.parent / "Archive/FDA PILs"
ASSESSMENT = FDA / "Step 3 All Medicines"
PREVIOUS = FDA / "Step 3 With Reserves/Step 3 Manifest.csv"
MANIFEST = DATASET / "Step 3 Research Manifest.csv"
GROUP_ORDER = [
    "Paracetamol", "Phenylephrine", "Bisacodyl", "Loperamide", "Aluminum hydroxide",
    "Ibuprofen", "Cetirizine", "Ambroxol", "Dextromethorphan", "Clotrimazole",
    "Carbocisteine", "Loratadine", "Oral rehydration salts", "Calcium carbonate", "Sodium alginate",
]
GROUP_ID = {group: f"{index:02d}" for index, group in enumerate(GROUP_ORDER, 1)}
DOSAGE_FORM = re.compile(
    r"\b(?:(?:Extended-Release|Sustained-Release|Film-Coated|Chewable|Vaginal) Tablet|"
    r"(?:Softgel|Sustained-Release) Capsule|(?:Oral )?Suspension|(?:Oral )?Solution|"
    r"(?:Topical )?Cream|(?:Rectal )?Suppositor(?:y|ies)|(?:Oral )?Drops|"
    r"Syrup|Tablet|Capsule|Gel|Powder|Granules|Lozenge|Emulsion)\b", re.IGNORECASE
)


def index(rows, key):
    result = {row[key]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError(f"Duplicate {key}")
    return result


def split_form(description):
    match = DOSAGE_FORM.search(description)
    if match is None:
        return "", ""
    return description[:match.start()].strip(), description[match.start():].strip()


def screening_flags(row, earlier, expiry, date):
    flags = []
    classification = row["fda_supply_class"].casefold()
    if "(otc)" not in classification:
        flags.append("non_otc_classification" if classification else "fda_classification_missing")
    if not expiry:
        flags.append("fda_expiry_missing")
    elif expiry < date:
        flags.append("registration_expired_as_of_snapshot")
    if earlier["status"] in {"excluded", "pending"}:
        flags.append(f"prior_guide_screen_{earlier['status']}")
    if not row["fda_listed_strength_form"]:
        flags.append("registered_strength_and_form_missing")
    return flags


def build_manifest():
    snapshot = read_json(DATASET / "Corpus Snapshot.json")
    manifests = (
        (DATASET / "Manifest.csv", snapshot["manifest_sha256"]),
        (ASSESSMENT / "Assessment Snapshot.json", snapshot["source_snapshot_sha256"]),
        (ASSESSMENT / "Product and Leaflet Manifest.csv", snapshot["source_manifest_sha256"]),
    )
    for path, digest in manifests:
        if hash_pdf(path) != digest:
            raise ValueError(f"Frozen input changed: {path}")

    selected = index(read_csv(manifests[0][0]), "fda_registration")
    source = index(read_csv(manifests[2][0]), "fda_registration")
    previous = index(read_csv(PREVIOUS), "fda_registration")
    frozen = index(snapshot["leaflets"], "leaflet_id")
    if source.keys() != previous.keys() or not selected.keys() <= source.keys():
        raise ValueError("Candidate and selection registrations disagree")
    if len(frozen) != snapshot["target_unique_pils"] or frozen.keys() != {
        row["leaflet_id"] for row in selected.values()
    }:
        raise ValueError("Manifest and snapshot membership disagree")
    distribution = Counter(leaflet["assigned_group"] for leaflet in frozen.values())
    if distribution != {row["medicine_group"]: row["final_pils"] for row in snapshot["group_counts"]}:
        raise ValueError("Snapshot group counts disagree")
    for leaflet in frozen.values():
        if hash_pdf(resolved_child(DATASET, leaflet["selected_file"])) != leaflet["sha256"]:
            raise ValueError(f"Frozen PDF changed: {leaflet['selected_file']}")

    rows = []
    for product, candidate in source.items():
        selection = selected.get(product, {})
        earlier = previous[product]
        groups = candidate["matching_ingredients"].split(" | ") if candidate["matching_ingredients"] else []
        assigned = selection.get("assigned_group", "")
        leaflet_id = candidate["leaflet_id"]
        sha256 = candidate["fda_original_sha256"]
        original = (ASSESSMENT / candidate["fda_original_path"]).resolve()
        if not original.is_relative_to(FDA) or hash_pdf(original) != sha256:
            raise ValueError(f"Candidate PDF changed: {original}")
        if selection:
            leaflet = frozen[leaflet_id]
            if (leaflet_id, assigned, sha256, selection["selected_pdf"], selection["selected_pdf_sha256"]) != (
                selection["leaflet_id"], leaflet["assigned_group"], selection["original_sha256"],
                leaflet["selected_file"], leaflet["sha256"],
            ):
                raise ValueError(f"Selection metadata mismatch: {product}")

        listed_form = candidate["fda_listed_strength_form"]
        strength, form = split_form(listed_form)
        expiry = candidate["fda_record_expiry"].strip()
        expiry = datetime.strptime(expiry, "%d %B %Y").date().isoformat() if expiry else ""
        flags = screening_flags(candidate, earlier, expiry, snapshot["date"])
        if selection and selection["selected_pdf_sha256"] != sha256:
            flags.append("frozen_pdf_differs_from_product_original")
        if selection:
            reason = f"Selected for {assigned}, slot {selection['slot']} ({selection['slot_type'].lower()})."
        elif candidate["document_status"] != "Included":
            reason = candidate["document_note"]
        else:
            reason = "Available in the ingredient assessment but outside the frozen allocation."
        rows.append({
            "product_id": product,
            "leaflet_id": leaflet_id,
            "assigned_group_id": GROUP_ID.get(assigned, ""),
            "assigned_group": assigned,
            "candidate_group_ids": " | ".join(GROUP_ID[group] for group in groups),
            "candidate_groups": candidate["matching_ingredients"],
            "brand": candidate["brand"],
            "ingredients": candidate["fda_listed_ingredients"],
            "strength": strength,
            "dosage_form": form,
            "registered_strength_and_form": listed_form,
            "route": earlier["route"],
            "classification": candidate["fda_supply_class"],
            "registration_expiry": expiry,
            "fda_record_checked_on": earlier["fda_verified_as_of"],
            "printed_revision": candidate["printed_revision"] or "Unknown",
            "fda_record_url": earlier["fda_record_url"] or ("https://verification.fda.gov.ph/api/search?q=" + quote(product)),
            "fda_listed_pil_url": candidate["fda_pil_link"],
            "additional_fda_document_urls": candidate["additional_fda_pil_links"],
            "downloaded_at": earlier["original_downloaded_at"] if earlier["original_source_sha256"] == sha256 else "Unknown",
            "original_pdf_from_workspace": original.relative_to(REPO.parent).as_posix(),
            "sha256": sha256,
            "archived_normalized_text_sha256": earlier["normalized_screening_text_sha256"] if earlier["screened_input_sha256"] == sha256 else "",
            "selected_pdf": selection.get("selected_pdf", ""),
            "selected_pdf_sha256": selection.get("selected_pdf_sha256", ""),
            "slot": selection.get("slot", ""),
            "status": "included" if selection else "excluded",
            "reason": reason,
            "reviewer": "Codex",
            "prior_guide_status": earlier["status"],
            "prior_guide_reason": earlier["reason"],
            "prior_guide_reviewer": earlier["reviewer"],
            "prior_reviewed_pdf_sha256": earlier["screened_input_sha256"],
            "eligibility_flags": " | ".join(flags),
            "snapshot_id": snapshot["snapshot_id"],
        })
    write_csv(MANIFEST, rows)
    return Counter(row["status"] for row in rows)


def validate_document(document):
    pages = document["pages"]
    canonical = document["canonical_text"]
    if not pages or document["page_count"] != len(pages):
        raise ValueError(f"Missing pages in {document['leaflet_id']}")
    previous_end = -2
    for number, page in enumerate(pages, 1):
        start, end = page["start"], page["end"]
        if page["page"] != number or start != previous_end + 2 or end != start + len(page["text"]):
            raise ValueError(f"Invalid page offsets in {document['leaflet_id']}, page {number}")
        if canonical[start:end] != page["text"]:
            raise ValueError(f"Page text mismatch in {document['leaflet_id']}, page {number}")
        regions = page["regions"]
        if "\n".join(page["text"][r["start"]:r["end"]] for r in regions) != page["text"]:
            raise ValueError(f"Invalid region offsets in {document['leaflet_id']}, page {number}")
        if any(r["bbox"][0] > r["bbox"][2] or r["bbox"][1] > r["bbox"][3] for r in regions):
            raise ValueError(f"Invalid region boxes in {document['leaflet_id']}, page {number}")
        previous_end = end
    if previous_end != len(canonical):
        raise ValueError(f"Invalid final offset in {document['leaflet_id']}")


def build_extraction():
    sys.path.insert(0, str(REPO / "preprocessing/02_extraction/scripts"))
    from extract import extract_document, ocr_language_supported
    from ocr_review import TESSERACT, compare_page, configure_tesseract

    if not ocr_language_supported("en"):
        raise RuntimeError("Install the Windows English OCR language pack.")
    if not (TESSERACT / "share/tessdata/eng.traineddata").is_file():
        raise RuntimeError("The project-local Tesseract installation needs English language data.")
    temp = REPO / ".venv/rag-tools/temp"
    temp.mkdir(parents=True, exist_ok=True)
    tempfile.tempdir = str(temp)
    os.environ.setdefault("OMP_THREAD_LIMIT", "1")
    configure_tesseract()
    snapshot = read_json(DATASET / "Corpus Snapshot.json")
    products = defaultdict(list)
    for row in read_csv(MANIFEST):
        if row["status"] == "included":
            products[row["leaflet_id"]].append(row)
    if products.keys() != {item["leaflet_id"] for item in snapshot["leaflets"]}:
        raise ValueError("Step 3 research manifest does not match the frozen selection")

    def run(item):
        mappings = products[item["leaflet_id"]]
        primary = next((row for row in mappings if row["sha256"] == item["sha256"]), mappings[0])
        source = item["selected_file"]
        if hash_pdf(resolved_child(DATASET, source)) != item["sha256"]:
            raise ValueError(f"Frozen PDF changed: {source}")
        entry = {
            "leaflet_id": item["leaflet_id"], "source_pdf": source, "source_pdf_sha256": item["sha256"],
            "source_url": primary["fda_listed_pil_url"], "group_id": primary["assigned_group_id"],
            "group": item["assigned_group"], "brand": primary["brand"], "language": "Unknown",
            "country": "Philippines", "primary_product_id": primary["product_id"],
            "printed_revision": primary["printed_revision"],
        }
        doc = extract_document(entry, DATASET, native_only=False, page_extractor=compare_page)
        doc["snapshot_id"] = snapshot["snapshot_id"]
        doc["product_mappings"] = mappings
        doc["clinical_review_status"] = "pending"
        if doc["leaflet_id"] == "PIL-3e3e2f99e3427fb8":
            doc["clinical_review_status"] = "quarantined"
            doc["quarantine_reason"] = "Low-resolution annotated artwork. Safety-critical text is garbled after OCR."
        validate_document(doc)
        return doc

    output = DATASET / "Step 4 Text Extraction"
    with ThreadPoolExecutor(max_workers=4) as pool:
        documents = list(pool.map(run, snapshot["leaflets"]))
    pages = []
    for doc in documents:
        write_json(output / "Leaflets" / f"{doc['leaflet_id']}.json", doc)
        for page in doc["pages"]:
            pages.append({
                "leaflet_id": doc["leaflet_id"],
                "group": doc["group"],
                "product_ids": " | ".join(row["product_id"] for row in doc["product_mappings"]),
                "source_pdf": doc["source_pdf"],
                "source_pdf_sha256": doc["source_pdf_sha256"],
                "canonical_json": f"Leaflets/{doc['leaflet_id']}.json",
                "page": page["page"], "method": page["method"], "layout": page["layout"],
                "start": page["start"], "end": page["end"], "characters": len(page["text"]),
                "native_characters": page["native_character_count"],
                "ocr_attempted": page["ocr_attempted"],
                "tesseract_characters": page["tesseract_comparison"].get("characters", ""),
                "primary_only_measurements": page["tesseract_comparison"].get("primary_only_measurements", ""),
                "tesseract_only_measurements": page["tesseract_comparison"].get("tesseract_only_measurements", ""),
                "extraction_flags": " | ".join(page["review_flags"]),
                "clinical_review_status": doc["clinical_review_status"],
                "quarantine_reason": doc.get("quarantine_reason", ""),
            })
    write_csv(output / "Extraction Quality Log.csv", pages)
    text_hash_counts = Counter(doc["normalized_text_sha256"] for doc in documents)
    write_csv(output / "Leaflet Text Index.csv", [{
        "leaflet_id": doc["leaflet_id"], "source_pdf": doc["source_pdf"],
        "source_pdf_sha256": doc["source_pdf_sha256"],
        "normalized_text_sha256": doc["normalized_text_sha256"],
        "same_text_leaflets": text_hash_counts[doc["normalized_text_sha256"]],
        "page_count": doc["page_count"], "clinical_review_status": doc["clinical_review_status"],
    } for doc in documents])
    write_json(output / "Extraction Summary.json", {
        "snapshot_id": snapshot["snapshot_id"],
        "research_manifest_sha256": hash_pdf(MANIFEST),
        "leaflets": len(documents), "pages": len(pages),
        "page_methods": dict(Counter(page["method"] for page in pages)),
        "extraction_flagged_pages": sum(bool(page["extraction_flags"]) for page in pages),
        "tesseract_comparison_pages": sum(page["tesseract_characters"] != "" for page in pages),
        "matching_normalized_text_groups": sum(count > 1 for count in text_hash_counts.values()),
        "quarantined_leaflets": sum(doc["clinical_review_status"] == "quarantined" for doc in documents),
        "clinical_review_status": "pending",
    })
    return {"leaflets": len(documents), "pages": len(pages)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("manifest", "extract"))
    stage = parser.parse_args().stage
    print(dict(build_manifest() if stage == "manifest" else build_extraction()))
