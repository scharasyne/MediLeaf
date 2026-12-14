"""Verify the original PDFs and stage the original page-aware extraction."""

import csv
import json
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]


def run():
    (HERE / "outputs").mkdir(exist_ok=True)
    with (HERE.parent / "01_selection/outputs/selection.csv").open() as f:
        selected = [r for r in csv.DictReader(f) if r["decision"] in {"retain", "add"}]
    if len(selected) != 100 or any(r["language"] != "English" for r in selected):
        raise ValueError("Expected 100 English leaflets")
    transcripts = json.loads((HERE.parent / "01_selection/outputs/ocr_hashes.json").read_text())
    payload = []
    pages = []
    for r in selected:
        lid = r["leaflet_id"]
        source = ROOT / "resources/PIL Text Extraction/step4_direct" / (lid + ".json")
        doc = json.loads(source.read_text())
        pdf = ROOT / "resources" / doc["source_pdf"]
        if (
            sha256(source.read_bytes()).hexdigest() != r["json_sha256"]
            or sha256(pdf.read_bytes()).hexdigest() != r["pdf_sha256"]
        ):
            raise ValueError(lid)
        payload.append(json.dumps(doc, ensure_ascii=False))
        for page in doc["pages"]:
            name = f"{r['pdf_sha256']}-{page['page']}.png.txt"
            transcript = HERE.parent / "01_selection/inputs/vision" / name
            if sha256(transcript.read_bytes()).hexdigest() != transcripts[name]:
                raise ValueError(name)
            pages.append(
                [
                    lid,
                    page["page"],
                    page["method"],
                    len(page["text"]),
                    sha256(transcript.read_bytes()).hexdigest(),
                ]
            )
    (HERE / "outputs/leaflets.jsonl").write_text("\n".join(payload) + "\n")
    with (HERE / "outputs/pages.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["leaflet_id", "page", "method", "characters", "vision_sha256"])
        writer.writerows(pages)
    print(len(payload), "leaflets", len(pages), "pages")


if __name__ == "__main__":
    run()
