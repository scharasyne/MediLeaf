"""Compare primary extraction with independent OCR of the rendered PDF."""

from collections import defaultdict
import os
from pathlib import Path
import re

from PIL import Image
import pymupdf
import pytesseract

from extract import make_page, render_scan, rounded_bbox

TESSERACT = Path(__file__).resolve().parents[1] / ".venv/rag-tools/ocr"
UNIT = re.compile(r"\b(\d+(?:[.,]\d+)?)\s*(?:(mcg|µg|μg|mg|g|ml|l)\b|(％|%))", re.IGNORECASE)
# The source contains two outlined leaflet panels above an artwork approval form.
DISUDRIN_PANELS = ((0.11, 0.132, 0.45, 0.622), (0.565, 0.132, 0.907, 0.622))


def configure_tesseract():
    pytesseract.pytesseract.tesseract_cmd = str(TESSERACT / "Library/bin/tesseract.exe")
    os.environ["TESSDATA_PREFIX"] = str(TESSERACT / "share/tessdata")


def measures(text):
    return {(number, (unit or "%").casefold().replace("μ", "µ")) for number, unit, _ in UNIT.findall(text)}


def tesseract_lines(page, maxpx):
    image = render_scan(page, page.rect, maxpx=maxpx)
    return recognize_lines(image, page.rect)


def recognize_lines(image, rect):
    data = pytesseract.image_to_data(
        image, lang="eng", config="--psm 3",
        output_type=pytesseract.Output.DICT, timeout=90,
    )
    lines = defaultdict(list)
    for index, word in enumerate(data["text"]):
        if word.strip():
            key = tuple(data[field][index] for field in ("block_num", "par_num", "line_num"))
            lines[key].append((word, *(data[field][index] for field in ("left", "top", "width", "height"))))
    region_text, regions = [], []
    scale_x = rect.width / image.width
    scale_y = rect.height / image.height
    offset = 0
    for line in lines.values():
        words, x, y, width, height = zip(*line)
        text = " ".join(words)
        box = (
            rect.x0 + min(x) * scale_x, rect.y0 + min(y) * scale_y,
            rect.x0 + max(left + w for left, w in zip(x, width)) * scale_x,
            rect.y0 + max(top + h for top, h in zip(y, height)) * scale_y,
        )
        regions.append({"bbox": rounded_bbox(box), "start": offset, "end": offset + len(text)})
        region_text.append(text)
        offset += len(text) + 1
    return "\n".join(region_text), regions


def read_disudrin_panels(page):
    text, regions = [], []
    offset = 0
    for left, top, right, bottom in DISUDRIN_PANELS:
        rect = pymupdf.Rect(left * page.rect.width, top * page.rect.height,
                            right * page.rect.width, bottom * page.rect.height)
        pixels = page.get_pixmap(dpi=450, clip=rect, colorspace=pymupdf.csRGB, alpha=False)
        image = Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples)
        panel, boxes = recognize_lines(image, rect)
        if not panel:
            raise ValueError("Disudrin leaflet panel OCR returned no text")
        text.append(panel)
        regions.extend(dict(box, start=box["start"] + offset, end=box["end"] + offset) for box in boxes)
        offset += len(panel) + 1
    return "\n".join(text), regions


def compare_page(page, entry, native_only):
    primary = make_page(page, entry, native_only)
    primary_text = primary["text"]
    flags = primary["review_flags"]
    try:
        text, regions = tesseract_lines(page, maxpx=4400 if len(primary_text) < 500 else 3200)
    except RuntimeError as exc:
        primary["tesseract_comparison"] = {"error": str(exc)}
        flags.append("tesseract_comparison_failed")
        return primary

    primary_measures, tesseract_measures = measures(primary_text), measures(text)
    primary["tesseract_comparison"] = {
        "characters": len(text),
        "primary_only_measurements": len(primary_measures - tesseract_measures),
        "tesseract_only_measurements": len(tesseract_measures - primary_measures),
    }
    if primary_measures != tesseract_measures:
        flags.append("measurement_text_differs_between_extractors")
    if len(text) > len(primary_text) * 1.4 and len(text) - len(primary_text) > 350:
        flags.append("tesseract_found_substantially_more_text")

    # Recover image-only panels where the primary result captured little beyond page furniture.
    if entry["leaflet_id"] == "PIL-a465228ec98d64b6" and page.number == 0:
        text, regions = read_disudrin_panels(page)
        primary.update(text=text, regions=regions, method="tesseract", ocr_attempted=True,
                       layout="reviewed_panel_order")
        flags.append("recovered_leaflet_panels_verify_dosage_table")
    elif len(text) > 1000 and len(primary_text) < len(text) * 0.2:
        primary.update(text=text, regions=regions, method="tesseract", ocr_attempted=True, layout="tesseract_reading_order")
        flags.append("recovered_missing_text_verify_against_page")
    return primary
