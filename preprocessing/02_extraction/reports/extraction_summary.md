# PIL text extraction

Completed 12 December 2026. Both tracks started with the same 117 source PDFs. The screened track applied the guide’s Philippine FDA OTC, English-language, and formulation rules. The direct track processed the full collection.

| Track | PDFs | Pages | Native text pages | OCR text pages | Pages for review |
|---|---:|---:|---:|---:|---:|
| Step 3 screening → Step 4 | 59 | 81 | 45 | 36 | 67 |
| Direct to Step 4 | 117 | 258 | 196 | 62 | 127 |

The frozen Step 3 corpus contains 59 unique leaflets against the 100-leaflet target. The sampling used seed 42. Paracetamol and cetirizine absorbed eight spare places in total. The allocation reflects the eligible files in the starting pool.

| Medicine group | Screened | Direct |
|---|---:|---:|
| Paracetamol | 14 | 15 |
| Phenylephrine (cold combinations) | 7 | 12 |
| Bisacodyl | 2 | 12 |
| Loperamide | 3 | 13 |
| Aluminum hydroxide (antacid combinations) | 4 | 10 |
| Ibuprofen | 3 | 10 |
| Cetirizine | 14 | 15 |
| Ambroxol | 7 | 10 |
| Dextromethorphan (single ingredient) | 2 | 10 |
| Clotrimazole (topical) | 3 | 10 |

## JSON and review

Each JSON file is one leaflet. The two tracks share a stable leaflet ID and identical extracted text for shared PDFs. The screened files carry eligible product mappings. The direct files carry all known product mappings for the original 117-file pool.

The JSON retains source PDF paths relative to the workspace root and original URLs, page numbers, page text, a document-level canonical text, and character offsets. Page start and end offsets refer to the canonical text. Region offsets refer to that page’s text. Region boxes use PDF points from the top left.

The pipeline used PyMuPDF 1.27.2.3 for native text and Windows OCR through winocr 0.0.15 for scan or damaged text recovery. It rendered OCR pages at up to 300 DPI, with additional cropping or rotation when warranted. It retained the native text when it was stronger. Lines in suspected columns were reordered geometrically and flagged for review.

Native and OCR text were checked through page counts, source hashes, offset validation, and a visual spot check across the ten medicine groups. The queue contains 127 distinct flagged pages in the direct track. A second reviewer still needs to compare flagged text with the source, especially strengths, decimal points, units, table associations, negation, and warnings. Clinical validation is pending.

- Screened JSON files are stored locally under data/processed/v1/screened.
- Direct JSON files are stored locally under data/processed/v1/direct.
- [Step 3 manifest](../../../data/manifests/step3_manifest.csv)
- [Frozen selection and source hashes](../../../data/manifests/step3_snapshot.json)
- [Page review queue](extraction_review_queue.csv)
- [Extraction metrics](extraction_metrics.json)
