"""Render a frozen page and make an editable transcription review draft."""

import argparse
from pathlib import Path

import pymupdf

from build import FROZEN, STEP4, digest, hash_pdf, read_json, resolved_child, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("leaflet_id")
    parser.add_argument("page", type=int)
    parser.add_argument("out", type=Path)
    parser.add_argument("--tessdata", type=Path, help="Optional directory containing eng.traineddata")
    args = parser.parse_args()
    source = resolved_child(STEP4 / "Leaflets", f"{args.leaflet_id}.json")
    document = read_json(source)
    if not 1 <= args.page <= document["page_count"]:
        parser.error("page number outside the frozen PDF")
    pdf_path = resolved_child(FROZEN, document["source_pdf"])
    if hash_pdf(pdf_path) != document["source_pdf_sha256"]:
        raise ValueError(f"Frozen source PDF changed: {pdf_path}")
    baseline = document["pages"][args.page - 1]
    args.out.mkdir(parents=True, exist_ok=True)
    stem = args.out / f"{args.leaflet_id}-p{args.page}"
    with pymupdf.open(pdf_path) as pdf:
        page = pdf[args.page - 1]
        zoom = min(6.25, 4500 / max(page.rect.width, page.rect.height))
        page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).save(stem.with_suffix(".png"))
        if args.tessdata:
            dpi = min(450, round(4500 * 72 / max(page.rect.width, page.rect.height)))
            ocr = page.get_textpage_ocr(language="eng", dpi=dpi, full=True, tessdata=str(args.tessdata))
            stem.with_suffix(".ocr.txt").write_text(page.get_text(textpage=ocr), encoding="utf-8")
    write_json(stem.with_suffix(".json"), {
        "leaflet_id": document["leaflet_id"],
        "page": args.page,
        "source_pdf_sha256": document["source_pdf_sha256"],
        "source_text_sha256": digest(baseline["text"]),
        "status": "partial",
        "language": "",
        "reviewer": "",
        "note": "",
        "regions": [
            {"text": baseline["text"][region["start"]:region["end"]], "bbox": region["bbox"]}
            for region in baseline["regions"]
        ],
    })


if __name__ == "__main__":
    main()
