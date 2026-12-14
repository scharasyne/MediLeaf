# Revised PIL collection

Reviewed 12 December 2026. The collection contains **85 unique Philippine FDA-linked OTC patient leaflets** covering **96 registrations**. The reset started with all 108 original downloads. It retained 54 unique OTC PDFs from those originals, 24 from the earlier expansion and seven from new FDA searches. The original downloads and earlier review are archived in their existing locations.

| Medicine | Qualified PDFs | Still needed for 15 |
|---|---:|---:|
| Paracetamol | 23 | 0 |
| Phenylephrine | 8 | 7 |
| Bisacodyl | 2 | 13 |
| Loperamide | 7 | 8 |
| Aluminum hydroxide | 4 | 11 |
| Ibuprofen | 6 | 9 |
| Cetirizine | 20 | 0 |
| Ambroxol | 7 | 8 |
| Dextromethorphan | 5 | 10 |
| Topical clotrimazole | 3 | 12 |
| **Total** | **85** | **78** |

The gap is the sum across groups. A leaflet assigned to one primary folder contributes once to the total. A shared PDF can cover multiple product strengths through the registration rows in the log.

## Findings

- Of the originals, 86 distinct PDF files use patient leaflet format. This includes files whose registration or product details still need review and products that the FDA classifies outside OTC. Nine original download entries link to professional inserts, including both Conlax strengths.
- Three newly verified OTC cough combinations were added under dextromethorphan. They are Flemex, Mucotuss and Menthodex-DM. Two competing Menthodex-DM files for DRP-7137 show the same printed date and the exact search returned Product Information only. The Menthodex-DM file retained in the collection is for DRP-7131.
- The review checked 30 files linked under `PI_01` in six groups. Four passed on actual content and current OTC registration. They are Bisapro, Harvimide, Loperamed and Zilgam. The Zilgam file matches its official listing by brand, manufacturer, strength, dosage form and pack. The leaflet has no printed registration number. The Loperamed footer calls its revision a package insert, while the body identifies itself as a patient leaflet and has patient instructions without dedicated Contraindications or Pharmacokinetics sections.
- Seven repeat portal links returned PDFs with identical hashes. The review also matched four re-exported paracetamol PDFs to the existing shared leaflets covering the corresponding strengths. Where multiple branded or independently registered products use similar templates, the logged product identities govern whether to retain a PDF.
- The compared repeat listings did not establish a newer eligible replacement for a retained product. Unknown or unstated printed dates are recorded in the decision log. Document classification used page text, OCR for scanned artwork and targeted visual checks. Original and earlier expansion OTC evidence comes from the existing FDA verification log, supplemented by live checks of the new and selected unresolved registrations.

## Remaining gaps

Bisacodyl has two confirmed OTC PILs. The linked Conlax documents and the DRP-6454-01 file contain professional sections. Laxanova's posted dosage form conflicts with its current FDA record. For topical clotrimazole, several links lead to professional inserts and the Zodiclo artwork still names another brand in its description. The decision log records 27 unresolved entries across the review. These entries do not contribute to the totals.

[PDF inventory](../../../data/manifests/pdf_inventory.csv) · [Decision log](../../../data/manifests/archive/previous_decision_log.csv) · [Collection summary](../../../data/manifests/archive/previous_collection_summary.csv) · [FDA Verification Portal](https://verification.fda.gov.ph/) · [FDA Circular 2023-008](https://www.fda.gov.ph/fda-circular-no-2023-008-guidelines-on-the-publishing-of-package-insert-and-patient-information-leaflet-of-registered-drug-products-in-the-food-and-drug-administration-fda-verification-portal-sys/)
