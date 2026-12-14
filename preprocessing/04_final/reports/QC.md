# English corpus verification

[Open the English JSONL](../outputs/chunks_100_english.jsonl) · [Per-leaflet coverage](coverage.csv) · [Pregnancy review queue](../../03_passages/reports/pregnancy_review.csv)

| Check | Result |
|---|---:|
| Original PDFs re-rendered | 117 |
| Pages checked against independent OCR inputs | 258 |
| English sources available | 111 |
| Spanish sources excluded | 6 |
| English sources retained from previous cohort | 94 |
| English replacements | 6 |
| Selected leaflets | 100 |
| Pages in selected leaflets | 210 |
| Source occurrences | 2299 |
| Within-product repeats merged | 13 |
| Final passages | 2286 |
| Maximum WordPiece tokens | 250 |
| Heading-only rows matching their heading | 0 |
| Canonical characters covered exactly once | 807,202 |
| Gaps or overlapping intervals | 0 |
| Previous passages checked on retained leaflets | 2506 |
| Previous pregnancy matches with corresponding evidence | 110 of 110 |
| Leaflets matching pregnancy terms | 78 |
| Pages queued for pregnancy review | 99 |
| Pages with differences in nearby clinical terms | 15 |

## Medicine groups

| Group | English leaflets |
|---|---:|
| Aluminum hydroxide (antacid combinations) | 10 |
| Ambroxol | 10 |
| Bisacodyl | 11 |
| Cetirizine | 12 |
| Clotrimazole (topical) | 9 |
| Dextromethorphan (single ingredient) | 5 |
| Ibuprofen | 10 |
| Loperamide | 11 |
| Paracetamol | 11 |
| Phenylephrine (cold combinations) | 11 |

## Interpretation

The earlier 82 matching leaflets included six Spanish documents. All 76 matching English leaflets were retained. The replacements contribute 2 more. The term check measures coverage only. All sections are present, including leaflets with zero pregnancy matches.

Independent OCR differences and possible manufacturer inconsistencies still require manual verification against the PDFs. The [selection decisions](../../01_selection/outputs/selection.csv) identify the six additions. All six include OCR pages. The source interval check proves coverage of the original extraction. It cannot detect every omission in the extraction itself.

SHA-256 of the JSONL is `044852faeafca12ee47b62f00f22c3e27258122e1418589c7198c70707a696bd`.
