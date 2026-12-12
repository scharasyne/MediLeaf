"""Verify corpus inventories and local PDF and JSON payloads."""

from collections import Counter
import hashlib
import json
import re
import unicodedata

from .corpus import MANIFESTS, RELEASE, REPORTS, hash_pdf, json_filename, read_csv, read_json, resolved_child


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_document(doc, entry):
    require(doc["source_pdf"] == entry["source_pdf"], f"Unexpected PDF path for {entry['leaflet_id']}")
    require(doc["source_pdf_sha256"] == entry["source_pdf_sha256"], f"Unexpected PDF hash for {entry['leaflet_id']}")
    pages = doc["pages"]
    text = doc["canonical_text"]
    require(len(pages) == doc["page_count"] == entry["page_count"], "Page count mismatch")
    require(text == "\n\n".join(p["text"] for p in pages), "Canonical text mismatch")
    offset = 0
    for number, page in enumerate(pages, 1):
        end = offset + len(page["text"])
        require(page["page"] == number and page["start"] == offset and page["end"] == end, "Invalid page offset")
        require(text[offset:end] == page["text"], "Page text mismatch")
        last = 0
        for region in page["regions"]:
            start, stop = region["start"], region["end"]
            require(last <= start < stop <= len(page["text"]), "Invalid region offset")
            require(bool(page["text"][start:stop].strip()), "Empty text region")
            last = stop
        offset = end + 2
    normalized = re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())
    digest = hashlib.sha256(normalized.encode()).hexdigest() if normalized else None
    require(digest == doc["normalized_text_sha256"], "Extracted text hash mismatch")


def verify(repo, require_local=False, release=RELEASE):
    repo = repo.resolve()
    inventory = read_csv(repo / MANIFESTS / "pdf_inventory.csv")
    memberships = read_csv(repo / MANIFESTS / "source_collections.csv")
    catalog = read_json(repo / MANIFESTS / "leaflet_catalog.json")
    snapshot = read_json(repo / MANIFESTS / "step3_snapshot.json")
    mappings = read_csv(repo / MANIFESTS / "step3_manifest.csv")
    metrics = read_json(repo / REPORTS / "extraction_metrics.json")
    queue = read_csv(repo / REPORTS / "extraction_review_queue.csv")
    sha_rows = {row["sha256"]: row for row in inventory}
    leaflets = {row["leaflet_id"]: row for row in catalog}
    require(len(sha_rows) == len(inventory), "Repeated PDF hash")
    require(len(leaflets) == len(catalog), "Repeated leaflet ID")
    require({row["sha256"] for row in memberships} == set(sha_rows), "Collection inventory mismatch")
    require({row["leaflet_id"] for row in mappings} == set(leaflets), "Incomplete product mappings")
    require(len({(r["leaflet_id"], r["product_id"]) for r in mappings}) == len(mappings), "Repeated product mapping")
    frozen = {entry["leaflet_id"] for entry in snapshot["leaflets"]}
    require(frozen == {entry["leaflet_id"] for entry in catalog if entry["screened"]}, "Frozen membership mismatch")
    require(frozen == {row["leaflet_id"] for row in mappings if row["status"] == "Included"}, "Screening manifest mismatch")
    stable = json.dumps(snapshot["leaflets"], sort_keys=True, separators=(",", ":")).encode()
    require(hashlib.sha256(stable).hexdigest() == snapshot["snapshot_sha256"], "Frozen snapshot digest mismatch")
    require(len(frozen) == snapshot["screened_leaflet_count"] == metrics["screened"]["pdfs"], "Screened count mismatch")
    require(len(leaflets) == snapshot["source_file_count"] == metrics["direct"]["pdfs"], "Direct count mismatch")
    require(len(queue) == metrics["direct"]["pages_flagged_for_review"], "Review queue count mismatch")
    snapshot_index = {row["leaflet_id"]: row for row in snapshot["leaflets"]}
    for entry in catalog:
        entry_sha = entry["source_pdf_sha256"]
        require(sha_rows[entry_sha]["repository_path"] == entry["source_pdf"], "Canonical PDF path mismatch")
        if entry["screened"]:
            require(snapshot_index[entry["leaflet_id"]]["sha256"] == entry_sha, "Frozen PDF hash mismatch")

    if require_local:
        for row in inventory:
            path = resolved_child(repo, row["repository_path"])
            require(path.stat().st_size == int(row["bytes"]), f"File size mismatch: {path}")
            require(hash_pdf(path) == row["sha256"], f"PDF hash mismatch: {path}")
        for track, ids in (("direct", set(leaflets)), ("screened", frozen)):
            folder = repo / release / track
            require({p.name for p in folder.glob("*.json")} == {json_filename(i) for i in ids}, f"Unexpected JSON files in {track}")
        track_counts = {"direct": Counter(), "screened": Counter()}
        local_review = set()
        for entry in catalog:
            leaflet = entry["leaflet_id"]
            filename = json_filename(leaflet)
            direct = read_json(repo / release / "direct" / filename)
            require(direct["leaflet_id"] == leaflet, "Direct leaflet ID mismatch")
            verify_document(direct, entry)
            require(direct["product_mappings"] == entry["product_mappings"], "Direct product mapping mismatch")
            records = {"direct": direct}
            if leaflet in frozen:
                item = read_json(repo / release / "screened" / filename)
                verify_document(item, entry)
                require(item["canonical_text"] == direct["canonical_text"] and item["pages"] == direct["pages"], "Extracted text differs across tracks")
                require(item["product_mappings"] == entry["screened_product_mappings"], "Screened product mapping mismatch")
                records["screened"] = item
            for track, value in records.items():
                track_counts[track]["pages"] += value["page_count"]
                track_counts[track]["pages_with_ocr_text"] += sum(p["method"] == "ocr" for p in value["pages"])
                track_counts[track]["pages_flagged_for_review"] += sum(bool(p["review_flags"]) for p in value["pages"])
            local_review.update((leaflet,p["page"]) for p in direct["pages"] if p["review_flags"])
        if release == RELEASE:
            require(local_review == {(r["leaflet_id"],int(r["page"])) for r in queue}, "Page review queue differs from the JSON")
            for track, counts in track_counts.items():
                for field, count in counts.items():
                    require(count == metrics[track][field], f"{track} {field} differs from the report")
    return {"source_entries": len(memberships), "unique_pdfs": len(inventory), "screened": len(frozen), "direct": len(leaflets), "review_pages": len(queue), "local_payloads_checked": require_local}
