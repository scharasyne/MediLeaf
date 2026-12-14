# Coverage and evidence preservation

The first refinement grouped identical passages across products. It stored later occurrences under another leaflet's row. The previous validation counted nested metadata, so it missed the loss of direct access by leaflet ID.

| Measure | Baseline | Archived first refined export | Corrected export |
|---|---:|---:|---:|
| Top-level rows | 2671 | 2121 | 2281 |
| Leaflets matching pregnancy terms | 82 | 77 | 82 |
| Canonical characters covered directly | 841,519 | 792,712 | 841,519 |
| Baseline passages with zero overlap | 0 | 190 | 0 |
| Pregnancy matches with zero overlap | 0 | 10 | 0 |

All 100 leaflets pass full coverage. The audit compares ordered source intervals by leaflet, using half-open character offsets and excluding heading context from the body count. Each original character occurs once in the corrected top-level spans. Each occurrence also passes a separate comparison of its cleaned text with its original JSON slice after accounting for pagination, formatting, bullet positioning, ligatures and repeated headings.

The [leaflet audit](leaflet_coverage.csv) includes all sections. The [passage crosswalk](passage_crosswalk.csv) maps every baseline passage to corrected IDs. The [ten verified passages](restored_evidence.csv) include page numbers and original spans. The diagnostic expression was `pregnan|gestation|trimester|fo?et(?:al|us)|unborn|miscarriage|ductus arteriosus|amniotic|embara|trimestre|gestación|feto|amniótico|birth defects|teratogen` with case ignored. It controls reporting only.

## PDF verification

The ten pregnancy references were checked visually against the original PDF pages and the extracted JSON. Nine came from native PDF text and one from OCR. The printed references support restoring each product association. The review covers the cited passages, with broader clinical verification tracked in the [review queue](pregnancy_review.csv).

| Leaflet ID | Product | Page | Evidence checked |
|---|---|---:|---|
| PIL-137110acd9b80169 | emc 13356 | 2 | Pregnancy and breast-feeding consultation advice |
| PIL-52e303d9add86246 | emc 11689 | 1 | Pregnancy in the list of constipation factors |
| PIL-7eeea037fbcfad8a | DRP-3707-05 | 1 | Cetirizine avoidance, accidental exposure and fetal wording, plus the separate consultation trigger |
| PIL-83251df6a315e63d | DRP-3707 | 1 | Cetirizine avoidance, accidental exposure and fetal wording, plus the separate consultation trigger |
| PIL-a3118466a58fa153 | emc 13049 | 3 | Pregnancy and breast-feeding consultation advice |
| PIL-a5532dd3c12f9291 | DRP-3707-04 | 1 | Cetirizine avoidance, accidental exposure and fetal wording, plus the separate consultation trigger |
| PIL-a71bf017878fa393 | DRP-7247 | 1 | OCR precaution to consult a doctor before use |
