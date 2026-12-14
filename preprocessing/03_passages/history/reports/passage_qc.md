# Passage quality control

Draft for manual review. The 100-leaflet subset is provisional. See [selection and methods](../README.md).

| Measure | Selected | Full pool |
|---|---:|---:|
| Leaflets | 100 | 117 |
| Screened leaflets | 50 | 59 |
| Spanish leaflets | 6 | 6 |
| Pages | 230 | 258 |
| Sections including preambles | 2419 | 2815 |
| Chunks | 2671 | 3096 |
| Maximum tokens | 250 | 250 |
| Chunks above 250 | 0 | 0 |
| Exact duplicate groups after whitespace folding | 151 | 176 |
| Documents without detected headings | 0 | 1 |
| Pages with unmatched heading candidates | 33 | 41 |
| Pages with reconstructed columns | 8 | 13 |
| Pages with negation differences | 45 | 51 |
| Pages with pregnancy differences | 24 | 24 |
| Pages with age differences | 29 | 36 |
| Pages with dose differences | 47 | 61 |
| P0 documents | 0 | 3 |
| P1 documents | 65 | 75 |
| P2 documents | 35 | 39 |
| P3 documents | 0 | 0 |

## Visual findings

- DRP-6328, page 1. Two panels are visible but only 64 canonical characters remain. Excluded from the 100. Re-extract from the render before use.
- DRP-11228-01, page 1. The printed 7–12 year dose reads 10 to 15 mL. OCR corrupts that range and other ages. Review the entire dosing block.
- DR-XY34979, page 1. The PDF says “it is known whether” in the pregnancy warning and refers to a syrup on a capsule insert. The child restriction includes “younger than 4 years” and the dosage line says one capsule every six hours. Preserve the printed wording and refer the inconsistency for review.
- DR-XY42700, page 1. The original order mixed application instructions into the pregnancy paragraph. Panel sorting restores the qualification about professional direction.

## Interpretation

PDF hashes, page counts, page slices, complete canonical span coverage, non-formatting character retention, detected section coverage, required product fields, unique chunk IDs and token recounts passed. These checks cannot prove PDF completeness or correct clinical meaning.

The [review queue](../../../01_selection/inputs/previous_selection.csv) lists every document. P0 identifies confirmed problems, P1 possible clinical differences or missing content, P2 other layout or extraction flags and P3 remaining documents. Independent OCR is noisy. Differences are review prompts and agreement cannot rule out errors. Inspect the original render before accepting a passage.

Local audit.json contains page evidence and duplicates.json lists matching chunk IDs across the pool. Repeated content remains in both datasets.
