"""Import the existing MediLeaf workspace into a portable repository layout."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import shutil

SOURCE_COLLECTIONS = {
    "original": Path("Medicines"),
    "previous_review": Path("FDA PILs/PIL Reset Review/Qualified"),
    "verified": Path("Medicines - Verified PILs"),
}
SOURCE_MANIFESTS = {
    "final_decision_log.csv": Path("Medicines - Verified PILs/Decision Log.csv"),
    "previous_decision_log.csv": Path("FDA PILs/PIL Reset Review/Decision Log.csv"),
    "previous_collection_summary.csv": Path("FDA PILs/PIL Reset Review/Collection Summary.csv"),
}
RELEASE = Path("data/processed/v1")
MANIFESTS = Path("data/manifests")
REPORTS = Path("preprocessing/02_extraction/reports")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def relative_pdf(sha256):
    return Path("data/raw/pils") / sha256[:2] / f"{sha256}.pdf"


def json_filename(leaflet_id):
    return leaflet_id.lower().replace("-", "_") + ".json"


def hash_pdf(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def resolved_child(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"Path escapes checkout: {relative}")
    return path


def import_workspace(workspace, repo):
    workspace, repo = workspace.resolve(), repo.resolve()
    source_log = read_csv(workspace / SOURCE_MANIFESTS["final_decision_log.csv"])
    old_log = read_csv(workspace / SOURCE_MANIFESTS["previous_decision_log.csv"])
    direct_paths = sorted((workspace / "PIL Text Extraction/step4_direct").glob("PIL-*.json"))
    screened_paths = sorted((workspace / "PIL Text Extraction/step4_screened").glob("PIL-*.json"))
    if not direct_paths or not screened_paths:
        raise ValueError("Both Step 4 JSON collections are required")

    pdfs, memberships = {}, []
    for collection, path in SOURCE_COLLECTIONS.items():
        for source in sorted((workspace / path).rglob("*.pdf")):
            sha = hash_pdf(source)
            local = relative_pdf(sha)
            target = repo / local
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                shutil.copyfile(source, target)
            if hash_pdf(target) != sha:
                raise ValueError(f"PDF hash mismatch: {target}")
            pdfs.setdefault(sha, {"sha256": sha, "bytes": source.stat().st_size, "repository_path": local.as_posix()})
            memberships.append({
                "collection": collection,
                "original_path": source.relative_to(workspace).as_posix(),
                "sha256": sha,
            })

    source_urls = {}
    for decision in source_log:
        sha = decision["SHA-256"]
        url = decision["Source PDF"]
        if sha in pdfs and url:
            source_urls.setdefault(sha, url)
    for decision in old_log:
        url = decision["FDA-linked PDF"]
        for sha in (decision["Source SHA-256"], decision["Retained SHA-256"]):
            if sha in pdfs and url:
                source_urls.setdefault(sha, url)
    for sha, record in pdfs.items():
        record["source_url"] = source_urls.get(sha, "")
        record["repository_content"] = "local"

    snapshot = read_json(workspace / "PIL Text Extraction/Step 3 snapshot.json")
    snapshot_members = {row["leaflet_id"] for row in snapshot["leaflets"]}
    leaflets = {}
    verified = {row["SHA-256"]: row for row in source_log if row["Collection"] == "Final PIL"}
    for file in direct_paths:
        document = read_json(file)
        leaflet_id = document["leaflet_id"]
        sha = document["source_pdf_sha256"]
        if sha not in verified or sha not in pdfs:
            raise ValueError(f"Missing verified source for {leaflet_id}")
        original_pdf = document["source_pdf"]
        document["source_pdf"] = pdfs[sha]["repository_path"]
        write_json(repo / RELEASE / "direct" / json_filename(leaflet_id), document)
        leaflets[leaflet_id] = {
            key: document[key] for key in (
                "leaflet_id", "source_pdf", "source_pdf_sha256", "source_url", "group_id",
                "group", "brand", "language", "country", "primary_product_id", "printed_revision",
                "page_count", "product_mappings",
            )
        }
        leaflets[leaflet_id]["original_pdf"] = original_pdf
        leaflets[leaflet_id]["screened"] = leaflet_id in snapshot_members
    screened_ids = set()
    for file in screened_paths:
        document = read_json(file)
        leaflet_id = document["leaflet_id"]
        screened_ids.add(leaflet_id)
        entry = leaflets[leaflet_id]
        if document["source_pdf_sha256"] != entry["source_pdf_sha256"]:
            raise ValueError(f"Track sources disagree for {leaflet_id}")
        entry["screened_product_mappings"] = document["product_mappings"]
        document["source_pdf"] = entry["source_pdf"]
        write_json(repo / RELEASE / "screened" / json_filename(leaflet_id), document)
    if screened_ids != snapshot_members:
        raise ValueError("Screened JSON membership differs from the frozen snapshot")

    write_csv(repo / MANIFESTS / "pdf_inventory.csv", sorted(pdfs.values(), key=lambda row: row["sha256"]))
    write_csv(repo / MANIFESTS / "source_collections.csv", memberships)
    write_json(repo / MANIFESTS / "leaflet_catalog.json", list(leaflets.values()))
    write_json(repo / MANIFESTS / "step3_snapshot.json", snapshot)
    step3 = read_csv(workspace / "PIL Text Extraction/Step 3 manifest.csv")
    for row in step3:
        row["original_source_pdf"] = row["source_pdf"]
        row["source_pdf"] = leaflets[row["leaflet_id"]]["source_pdf"]
    write_csv(repo / MANIFESTS / "step3_manifest.csv", step3)
    for name, path in SOURCE_MANIFESTS.items():
        write_csv(repo / MANIFESTS / "archive" / name, read_csv(workspace / path))
    queue = read_csv(workspace / "PIL Text Extraction/Extraction review queue.csv")
    for row in queue:
        leaflet = row["leaflet_id"]
        row["source_pdf"] = leaflets[leaflet]["source_pdf"]
        row["direct_json"] = (RELEASE / "direct" / json_filename(leaflet)).as_posix()
        if row["screened_json"]:
            row["screened_json"] = (RELEASE / "screened" / json_filename(leaflet)).as_posix()
    write_csv(repo / REPORTS / "extraction_review_queue.csv", queue)
    write_json(repo / REPORTS / "extraction_metrics.json", read_json(workspace / "PIL Text Extraction/Extraction metrics.json"))
    return {"unique_pdfs": len(pdfs), "source_entries": len(memberships), "direct": len(leaflets), "screened": len(screened_ids)}
