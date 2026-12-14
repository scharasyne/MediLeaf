# Philippine FDA evidence review

The English corpus is multinational. Use [the product-level audit](ph_registration.csv) to inspect individual registrations. Filter `in_english_100` to True for the active cohort. A PDF can cover multiple formulations with different statuses. The prior Philippine OTC screen admitted 53 of these 100 leaflets.

| Evidence | Original pool | English cohort |
|---|---:|---:|
| Unique PDFs | 117 | 100 |
| Philippine-source PDFs | 80 | 70 |
| Philippine-source PDFs with at least one matching registration number detected | 77 | 68 |
| Foreign-source PDFs requiring a PH product match | 37 | 30 |
| Product mappings across all sources | 132 | 113 |
| PH mappings with dated registration evidence in the saved manifest | 94 | 82 |
| PH mappings with expiry unresolved | 1 | 1 |

## Method and limits

[check_ph.py](../scripts/check_ph.py) reads the original PDFs, checks their SHA-256 hashes, and compares registration numbers from native PDF text, independent Vision OCR and the Step 4 extraction with the [archived manifest](../../../data/manifests/step3_manifest.csv). The PH entries record previous searches on 12 December 2026. The number evidence column gives the method and page. The source country identifies where the leaflet came from. A printed ID supports a link to a record and requires a separate check for current status.

The public portal and search endpoint returned HTTP 403 during this review. Indexed FDA exports supplied additional evidence for six existing registration IDs and several comparison products. The comparison links and notes are a dated manual review. Running the script repeats the file checks using those notes. A blank indexed comparison means no corroborating export is recorded. The 30 foreign-source English PDFs have unresolved Philippine product equivalence. Absence of a match does not establish nonregistration.

## Eligibility rule

Confirm an active Philippine registration for the specific product, including brand or documented name equivalence, ingredients, strength, dosage form, route and manufacturer or authorization holder. Check OTC classification separately when required. For a foreign leaflet, obtain the Philippine FDA-linked version or document that the product and relevant pregnancy labeling match before treating it as Philippine evidence. Keep ambiguous mappings under review. See the [FDA portal advisory](https://www.fda.gov.ph/fda-advisory-no-2023-2238-utilization-of-the-food-and-drug-administration-fda-verification-portal/) and [leaflet publication guidance](https://www.fda.gov.ph/fda-circular-no-2023-008-guidelines-on-the-publishing-of-package-insert-and-patient-information-leaflet-of-registered-drug-products-in-the-food-and-drug-administration-fda-verification-portal-sys/).

## Priority findings

- Barudon page 1 identifies Tai Guk Pharm. Co., Ltd. in Korea, a Philippine importer and DRP-15301. The indexed FDA export agrees on manufacturer, strength and classification. [FDA product record](https://verification.fda.gov.ph/drug_productsview.php?export=pdf&registration_number=DRP-15301)
- UK Imodium Dual Action Relief page 4 identifies JNTL Consumer Health in France. The Philippine record for Imodium Complete Relief matches the manufacturer, ingredients, strengths and tablet form. The brand difference and pregnancy wording need confirmation. [FDA product record](https://verification.fda.gov.ph/ALL_DrugProductsview.php?export=pdf&registration_number=DR-XY49096)
- Expel OD page 2 prints DRP-XXXX. Zilgam has no detected number. Verify the official leaflet links before relying on either product mapping.
- Allerkid DRP-13729 has an OTC versus Rx conflict, Harvimide DR-XY22591-B has conflicting expiry dates, and Canesten DR-XY42700 has an inconsistent strength field. The FDA hosts a combined [Canesten leaflet](https://verification.fda.gov.ph/files/DR-8992_PIL_01.pdf), but DR-8992 has no confirmed current expiry in the manifest. The CSV links each comparison.
