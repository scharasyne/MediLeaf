# Section-aware corpus for pregnancy information retrieval

The [refined JSONL](../passages/chunks_100_refined.jsonl) covers all sections of the existing 100-leaflet cohort. Membership follows the selected rows in the [original queue](../../../01_selection/inputs/previous_selection.csv). The 100 include six Spanish leaflets. Pregnancy terms guide boundary checks and manual review only.

| Check | Result |
|---|---:|
| Leaflets with complete canonical offset coverage | 100 |
| Source passage occurrences | 2294 |
| Product-specific passages | 2281 |
| Duplicate occurrences linked to a retained passage | 13 |
| Text equal to its section heading after whitespace folding | 0 |
| Maximum WordPiece tokens excluding special tokens | 250 |
| Occurrences above 250 tokens | 0 |
| Pages in the [pregnancy review queue](pregnancy_review.csv) | 103 |
| Pages with different nearby clinical terms | 14 |
| Occurrences flagged for suspicious pregnancy wording | 4 |

## Verification priorities

Check the original PDF before accepting the wording. On DRP-7407 the extracted first-three-month restriction ends with “months of pregnant”. DR-XY30477 contains “pregnant of breastfeeding”. Both readings also appear in independent OCR. DRP-13914 has a damaged breastfeeding term. The corpus retains these readings and flags them for review.

The CSV lists page-level candidates, including cases where OCR supplies the only evidence. Compare the original render with the canonical reading for each discrepancy. The check counts negations, conditions, time periods and risk terms within 135 characters of a pregnancy reference in either reading. Page layout and recognition noise can produce false differences. Matching terms alone cannot verify meaning. Manual clinical review remains open.

## Source recovery and reproduction

Each product retains its own passages. Exact repeated text within the same leaflet and product shares a row. The top-level `source_spans` and pages cover all repetitions. For individual source boundaries, headings and review IDs, use `occurrences` when present. Count either the combined spans or the occurrence spans once. See the [coverage and evidence report](evidence_preservation.md).

For conditional pregnancy list items, `context_prefix` identifies a repeated governing heading in the exported text. Its `heading_spans` point to the original heading. Body offsets cover each source character once.

The builder checks PDF and JSON hashes, page slices, detected group coverage, character order before formatting cleanup, and complete nonoverlapping half-open source intervals. Use `before_cleanup` where present to inspect formatting changes. Coverage measures the extracted text and cannot establish that all PDF content was captured.

Run `python3 -m medileaf refine` after the [passage setup](../README.md). Use the existing selection CSV and local independent transcripts. The [original audit](../passages/audit.json) contains the page evidence. The refined build assigns new occurrence IDs.
