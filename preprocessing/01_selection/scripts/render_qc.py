"""Render the direct collection for independent, local OCR."""

import json
import sys
from pathlib import Path

import pymupdf

output = Path(__file__).resolve().parents[1] / "inputs/vision"
output.mkdir(parents=True, exist_ok=True)
for source in sorted(Path("resources/PIL Text Extraction/step4_direct").glob("*.json")):
    if sys.argv[1:] and source.stem not in sys.argv[1:]:
        continue
    doc = json.loads(source.read_text())
    with pymupdf.open(Path("resources") / doc["source_pdf"]) as pdf:
        for page in pdf:
            scale = min(4, 3400 / max(page.rect.width, page.rect.height))
            page.get_pixmap(
                matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csGRAY
            ).save(output / f"{doc['source_pdf_sha256']}-{page.number + 1}.png")
