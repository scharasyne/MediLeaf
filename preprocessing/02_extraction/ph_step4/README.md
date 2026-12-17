# Philippine FDA Step 4 extraction

This workflow uses the frozen [Final 100 PIL Dataset](../../../resources/Final%20100%20PIL%20Dataset/Steps%203%20and%204.md). It includes products with overseas manufacturers when the exact product registration and leaflet are supported by Philippine FDA records.

| File or folder | Contents |
|---|---|
| [Released leaflets](outputs/leaflets.jsonl) | Page-aware JSONL with reviewed English transcription and supported PH product mappings. |
| [Released by medicine](outputs/released/) and [Held by medicine](outputs/held/) | One JSON per source leaflet. The hold reasons explain what is still needed. |
| [Unique pages](outputs/unique_pages.jsonl) | One record per exact released page text. Each occurrence keeps its registration, PDF, page and offsets. |
| [Page review](reports/pages.csv) and [registration checks](reports/registrations.csv) | Evidence and decisions at page and product level, including the original extraction flags. |
| [Summary](reports/summary.json) and [duplicates](reports/duplicates.json) | Release totals and repeated page text. |

The source PDF paths resolve relative to `resources/Final 100 PIL Dataset/`. Page offsets are zero-based and end-exclusive within `canonical_text`. Region offsets are relative to the page. Region boxes use PDF points from the top left. Tables preserve the printed relationships between labels and values. The reviewed paracetamol tables use tabs for cell boundaries. Printed wording, units, numbers and punctuation are preserved. Panel order follows the artwork, and the original source files remain available for comparison.

## Rebuild and review

Run from the repository root with the project's PyMuPDF dependency installed.

```sh
python3 preprocessing/02_extraction/ph_step4/scripts/build.py
python3 preprocessing/02_extraction/ph_step4/scripts/review_page.py PIL-48af773e5e661f92 1 /tmp/medileaf-page-review
```

The review command creates a rendered PNG and an editable JSON draft with the original regions and source hashes. Add `--tessdata /path/to/tessdata` to compare with fresh Tesseract OCR using `eng.traineddata`. OCR is a comparison aid. Check the full rendered page, including outlined headings, columns, table associations, warnings and numerical text. Edit or reorder the regions with their source boxes. Add the reviewer's name and a note, then append the JSON object to [page_reviews.json](inputs/page_reviews.json). Set the status to `partial` when a page still needs review. Use `verified` and `English` after checking the whole page. The build checks each review against both source hashes and recalculates the page and region offsets.

A contradiction in the printed leaflet blocks release through [source_issues.csv](inputs/source_issues.csv). A verified replacement belongs in a refreshed frozen cohort with its exact FDA product mapping and a new page review. Clinical review status remains the status from the frozen extraction.

## Philippine FDA evidence

The default build checks the frozen research manifest for an exact Philippine FDA registration reference, archived check and expiry dates, product details, an FDA-listed leaflet URL and a matching copy of that leaflet. A released transcription also has to contain the same complete registration number. The report distinguishes archived evidence from a portal recheck and preserves the recorded classification. Use `--as-of YYYY-MM-DD` to reproduce a dated assessment.

The [FDA Verification Portal](https://verification.fda.gov.ph/) returned HTTP 403 during this run. The default output uses the dated archive evidence. After a successful portal recheck, add a row to [fda_reviews.csv](inputs/fda_reviews.csv) with the exact registration, record URL, listed leaflet URL, check date, CPR expiry and classification, SHA-256 of the FDA-linked PDF, reviewer and evidence note. Use `confirmed` only when the exact identity, brand, ingredients, strength and form agree with the selected product. An `unresolved` decision blocks the mapping. Add `--require-live-fda` to the build to require a recorded portal recheck for every released mapping. See the [FDA publication circular](https://www.fda.gov.ph/fda-circular-no-2023-008-guidelines-on-the-publishing-of-package-insert-and-patient-information-leaflet-of-registered-drug-products-in-the-food-and-drug-administration-fda-verification-portal-sys/).
