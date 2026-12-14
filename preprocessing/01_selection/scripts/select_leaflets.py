"""Verify every source and select 100 English leaflets independently of topic."""

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
RES = ROOT / "resources"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    with path.open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def verify():
    log = [
        r
        for r in read(RES / "Medicines - Verified PILs/Decision Log.csv")
        if r["Collection"] == "Final PIL"
    ]
    inventory = {r["SHA-256"]: r for r in log}
    prior = read(HERE / "inputs/previous_selection.csv")
    require(len(inventory) == len(prior) == 117, "Expected 117 distinct PDFs")
    files = {
        hashlib.sha256(p.read_bytes()).hexdigest(): p
        for p in (RES / "Medicines - Verified PILs").rglob("*.pdf")
    }
    require(files.keys() == inventory.keys(), "PDF inventory mismatch")
    rows = []
    transcripts = {}
    pixels = json.loads((HERE / "inputs/render_hashes.json").read_text())
    for row in sorted(prior, key=lambda r: r["leaflet_id"]):
        lid = row["leaflet_id"]
        path = RES / "PIL Text Extraction/step4_direct" / (lid + ".json")
        require(
            hashlib.sha256(path.read_bytes()).hexdigest() == row["json_sha256"], lid
        )
        doc = json.loads(path.read_text())
        digest = doc["source_pdf_sha256"]
        entry = inventory[digest]
        pdf = files[digest]
        require(
            pdf == RES / doc["source_pdf"]
            and lid == doc["leaflet_id"] == "PIL-" + digest[:16],
            lid,
        )
        require(
            row["product_id"] == doc["primary_product_id"]
            and int(row["group"]) == doc["group_id"],
            lid,
        )
        with pymupdf.open(pdf) as pages:
            require(len(pages) == len(doc["pages"]) == int(entry["Pages checked"]), lid)
            for n, (page, p) in enumerate(zip(pages, doc["pages"], strict=True), 1):
                require(
                    p["page"] == n
                    and doc["canonical_text"][p["start"] : p["end"]] == p["text"],
                    lid,
                )
                # Render each page again and verify the independent OCR input.
                scale = min(4, 3400 / max(page.rect.width, page.rect.height))
                image = page.get_pixmap(
                    matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csGRAY
                )
                cached = HERE / "inputs/vision" / f"{digest}-{n}.png"
                require(
                    hashlib.sha256(image.samples).hexdigest() == pixels[cached.name]
                    and cached.with_suffix(".png.txt").exists(),
                    f"Refresh OCR for {lid} page {n}",
                )
                transcripts[cached.name + ".txt"] = hashlib.sha256(
                    cached.with_suffix(".png.txt").read_bytes()
                ).hexdigest()
        language = entry["Language"]
        words = Counter(re.findall(r"[a-záéíóúñ]+", doc["canonical_text"].lower()))
        english = sum(words[w] for w in "the and with your this take".split())
        spanish = sum(words[w] for w in "el del los con este tomar".split())
        require(language == doc["language"] == row["language"], lid)
        if max(english, spanish) >= 5:
            require((english > spanish) == (language == "English"), lid)
        rows.append(
            dict(
                leaflet_id=lid,
                product_id=row["product_id"],
                group=doc["group_id"],
                language=language,
                country=doc["country"],
                pages=doc["page_count"],
                screened=row["screened"],
                prior=row["selected"],
                priority=row["priority"],
                english_markers=english,
                spanish_markers=spanish,
                source_pdf=doc["source_pdf"],
                pdf_sha256=digest,
                json_sha256=row["json_sha256"],
            )
        )
    require(len({r["pdf_sha256"] for r in rows}) == 117, "Repeated source")
    (HERE / "outputs/ocr_hashes.json").write_text(
        json.dumps(transcripts, sort_keys=True, indent=2) + "\n"
    )
    return rows


def select(rows):
    (HERE / "outputs").mkdir(exist_ok=True)
    reserve = defaultdict(list)
    for r in rows:
        if r["language"] != "English":
            r["decision"] = "exclude_language"
        elif r["priority"] == "P0":
            r["decision"] = "hold_confirmed_issue"
        elif r["prior"] == "True":
            r["decision"] = "retain"
        else:
            r["decision"] = "reserve"
            reserve[r["group"]].append(r)

    def rank(r):
        return (r["screened"] != "True", r["priority"] != "P2", r["leaflet_id"])

    seats = 100 - sum(r["decision"] == "retain" for r in rows)
    while seats:
        leaders = [min(pool, key=rank) for pool in reserve.values() if pool]
        require(leaders, "Insufficient English leaflets")
        for r in sorted(leaders, key=rank)[:seats]:
            r["decision"] = "add"
            reserve[r["group"]].remove(r)
            seats -= 1
    with (HERE / "outputs/selection.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(Counter(r["decision"] for r in rows))


if __name__ == "__main__":
    select(verify())
