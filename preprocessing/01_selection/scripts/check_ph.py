"""Cross-check printed PH numbers against the archived product-level evidence."""

import csv
import json
import re
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]


def read(path):
    with path.open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def numbers(text):
    return {
        re.sub("[^A-Z0-9]", "", x)
        for x in re.findall(
            r"\bDR(?:HR|P)?\s*[-–—]?\s*(?:XY|X)?\s*\d{3,6}(?:[-–—](?:\d{2}|[A-Z]))?\b",
            text.upper(),
        )
    }


INDEXED = {
    "DR-XY46248": "Indexed Disudrin record, 5 mg/1 mg, expiry 2028-02-08",
    "DRP-7145": "Indexed Mucolem Plus record, 325/25/10 mg, expiry 2028-01-07",
    "DRP-15301": "Indexed Barudon record, 582/196/20 mg per 10 mL, expiry 2029-06-13",
    "DR-XY22591-B": "Review Harvimide expiry. Indexed 2031-09-07, manifest 2031-03-21",
    "DRP-13729": "Review Allerkid 5 mg/5 mL. Indexed OTC, manifest Rx. Leaflet mapping also disputed",
    "DR-XY42700": "Review Canesten. Indexed strength field 10mg/1mg per g differs from leaflet 10 mg/g",
}
NOTES = {
    "DRP-10864": "Expel OD page 2 prints DRP-XXXX. Verify linkage using the approved file.",
    "DRP-10779": "Zilgam has no detected ID. Compare manufacturer, pack, and official file.",
    "DRP-6328": "Sparse extraction. Inspect rendered artwork.",
    "DR-8992": "FDA-hosted combined leaflet found. Registration expiry unresolved.",
    "emc 369": "Possible counterpart DR-XY49096. UK Dual Action Relief versus PH Complete Relief. Product identity and PH labeling unresolved.",
    "PA0678/155/001": "DR-365 is guaifenesin, a different ingredient from this dextromethorphan product.",
    "emc 2207": "DR-XY42700 is a cream. Spray requires a separate check.",
    "emc 2206": "DR-XY42700 cream has a different stated strength. Check 2 percent separately.",
    "DR-XY46756": "Printed number confirmed visually on page 1.",
}


def external_link(pid):
    if pid == "DR-8992":
        return "https://verification.fda.gov.ph/files/DR-8992_PIL_01.pdf"
    code = {
        "emc 369": "DR-XY49096",
        "PA0678/155/001": "DR-365",
        "emc 2207": "DR-XY42700",
        "emc 2206": "DR-XY42700",
    }.get(pid, pid)
    if code in {"DR-XY49096", "DR-365", "DR-XY42700"}:
        return (
            "https://verification.fda.gov.ph/ALL_DrugProductsview.php?export=pdf&registration_number="
            + code
        )
    if code in INDEXED:
        return (
            "https://verification.fda.gov.ph/drug_productsview.php?export=pdf&registration_number="
            + code
        )
    return ""


def run():
    (HERE / "reports").mkdir(exist_ok=True)
    selected = {r["leaflet_id"]: r for r in read(HERE / "outputs/selection.csv")}
    manifest = defaultdict(list)
    for m in read(ROOT / "data/manifests/step3_manifest.csv"):
        manifest[m["leaflet_id"]].append(m)
    records = []
    for lid, r in selected.items():
        pdf = ROOT / "resources" / r["source_pdf"]
        digest = sha256(pdf.read_bytes()).hexdigest()
        assert digest == r["pdf_sha256"]
        doc = json.loads(
            (
                ROOT / "resources/PIL Text Extraction/step4_direct" / (lid + ".json")
            ).read_text()
        )
        with pymupdf.open(pdf) as source:
            evidence = defaultdict(list)
            for n, page in enumerate(source, 1):
                vision = (
                    HERE / "inputs/vision" / f"{digest}-{n}.png.txt"
                ).read_text()
                for method, text in [
                    ("native", page.get_text()),
                    ("Vision", vision),
                    ("Step4", doc["pages"][n - 1]["text"]),
                ]:
                    for num in numbers(text):
                        evidence[num].append(f"{method} p{n}")
        assert manifest[lid]
        for m in manifest[lid]:
            assert m["pdf_sha256"] == digest
            pid = m["product_id"]
            hits = (
                evidence.get(pid.replace("-", ""), []) if pid.startswith("DR") else []
            )
            if not pid.startswith("DR"):
                status = "Unresolved PH product match"
            elif not m["registration_expiry"]:
                status = "Unverified expiry"
            elif not hits:
                status = "Archived PH record, ID not detected"
            else:
                status = "Archived PH record, ID detected"
            records.append(
                dict(
                    leaflet_id=lid,
                    ph_evidence=status,
                    review_note=INDEXED.get(pid, NOTES.get(pid, "")),
                    indexed_comparison=external_link(pid),
                    in_english_100=r["decision"] in ("add", "retain"),
                    source_country=m["country"],
                    product_id=pid,
                    brand=m["brand"],
                    ingredients=m["active_ingredients"],
                    strength_form=m["registered_strength_and_form"],
                    classification=m["classification"],
                    expiry=m["registration_expiry"],
                    prior_check=m["registration_check"],
                    number_evidence=" | ".join(hits),
                    detected_codes=" | ".join(sorted(evidence)),
                    prior_screen=m["status"],
                    reason=m["reason"],
                    record_url=m["record_url"],
                    leaflet_url=m["pil_url"],
                    pdf=r["source_pdf"],
                    sha256=digest,
                )
            )
    with (HERE / "reports/ph_registration.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=records[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    run()
