# MediLeaf dataset and guide map

Use this map to follow a patient information leaflet (PIL) from the original PDF through the initial JSON extraction and into the section-aware passage dataset. All paths are relative to the repository root.

## Current English-only corpus

Use [the English JSONL](preprocessing/04_final/outputs/chunks_100_english.jsonl). The [preprocessing folder](preprocessing/README.md) contains the selection criteria, scripts, datasets and verification reports by step.

## Earlier multilingual corpus

Use [chunks_100_refined.jsonl](preprocessing/03_passages/history/passages/chunks_100_refined.jsonl) for the refined 100-leaflet corpus. All sections are included. The [quality report](preprocessing/03_passages/history/reports/pregnancy_qc.md) explains how to trace repeated passages and how to rebuild the dataset with `python3 -m medileaf refine`. Check the [pregnancy review queue](preprocessing/03_passages/history/reports/pregnancy_review.csv) for flagged source pages. The [coverage report](preprocessing/03_passages/history/reports/evidence_preservation.md) and [passage crosswalk](preprocessing/03_passages/history/reports/passage_crosswalk.csv) trace the baseline to the corrected export. The [restored evidence table](preprocessing/03_passages/history/reports/restored_evidence.csv) identifies the ten PDF-checked passages. Each product retains its own top-level rows. For exact repeats within a product, use the individual entries in `occurrences` to recover each original span group.

## 1. Original PDFs, project guide, and screening

| What you need | Where to find it |
|---|---|
| Original project guide | [`docs/otc_rag_implementation_guide.pdf`](docs/otc_rag_implementation_guide.pdf). Step 3 covers corpus screening and selection on page 4, Step 4 covers extraction and verification on pages 5–6, and Step 7 covers chunking on page 8. |
| Original source PDFs used for extraction | [`resources/Medicines - Verified PILs/`](resources/Medicines%20-%20Verified%20PILs/). This folder contains the 117 source PDFs organized by medicine group. |
| Source URLs and PDF hashes | [PDF inventory](data/manifests/pdf_inventory.csv) and [source collection index](data/manifests/source_collections.csv). The index also identifies earlier collections and repeated copies. |
| How the PDFs were reviewed | [Verified corpus notes](preprocessing/01_selection/history/verified_corpus.md) and [PDF selection decisions](resources/Medicines%20-%20Verified%20PILs/Decision%20Log.csv). |
| The 59 leaflets selected in Step 3 | [Screening manifest](data/manifests/step3_manifest.csv) for eligibility and product mappings and [frozen snapshot](data/manifests/step3_snapshot.json) for the selected leaflet IDs and hashes. |

## 2. Initial PDF-to-JSON extraction

| What you need | Where to find it |
|---|---|
| Initial extraction instructions | Read Step 4 in the [original project guide](docs/otc_rag_implementation_guide.pdf) and see the [regeneration commands in the README](README.md#regenerate-extraction). |
| Record of how the initial extraction was done | [`resources/PIL Text Extraction/README.md`](resources/PIL%20Text%20Extraction/README.md) describes native text extraction, OCR, reading order, and page offsets. The implementation is in [`preprocessing/02_extraction/scripts/extract.py`](preprocessing/02_extraction/scripts/extract.py). |
| Initial JSON for all 117 source PDFs | [`resources/PIL Text Extraction/step4_direct/`](resources/PIL%20Text%20Extraction/step4_direct/). There is one JSON file per leaflet. This is the input to the section-aware pipeline. |
| Initial JSON for the 59 screened PDFs | [`resources/PIL Text Extraction/step4_screened/`](resources/PIL%20Text%20Extraction/step4_screened/). Look up files by leaflet ID, for example `PIL-….json`. |
| Initial extraction checks and flagged pages | [Extraction summary](preprocessing/02_extraction/reports/extraction_summary.md), [page review queue](preprocessing/02_extraction/reports/extraction_review_queue.csv), and [extraction metrics](preprocessing/02_extraction/reports/extraction_metrics.json). |

The two `step4` folders above are the copies present in this checkout. The `data/raw/pils/` and `data/processed/v1/` paths mentioned in the main README are populated by the [corpus importer](README.md#import-and-verify-the-local-corpus).

## 3. Historical multilingual passage builds

| What you need | Where to find it |
|---|---|
| Guide for the implemented pipeline | [`preprocessing/03_passages/history/README.md`](preprocessing/03_passages/history/README.md) explains the pilot, how to rebuild the dataset, normalization, chunking, and how to read the source offsets. |
| Verification and cleaning results | [Quality-control report](preprocessing/03_passages/history/reports/passage_qc.md) summarizes the checks and visual findings. The [manual review queue](preprocessing/01_selection/inputs/previous_selection.csv) lists flagged leaflets, review priorities, and membership in the provisional 100. |
| Evidence for individual pages | [`preprocessing/03_passages/history/passages/audit.json`](preprocessing/03_passages/history/passages/audit.json) records reading-order flags, possible missing text, heading candidates, and clinical discrepancies flagged by the OCR comparison. |
| Provisional 100-leaflet chunk dataset | [`preprocessing/03_passages/history/passages/chunks_100.jsonl`](preprocessing/03_passages/history/passages/chunks_100.jsonl) contains 2,671 passages, one per line. The selection takes ten leaflets per medicine group and includes 50 of the 59 screened leaflets. |
| Full 117-leaflet chunk dataset | [`preprocessing/03_passages/history/passages/chunks.jsonl`](preprocessing/03_passages/history/passages/chunks.jsonl) contains all 3,096 passages, including the provisional subset. |
| Four-leaflet pilot | [`preprocessing/03_passages/history/pilot/`](preprocessing/03_passages/history/pilot/) contains the pilot chunks, page audit, and build metadata. |
| Duplicate checks and build inputs | [`duplicates.json`](preprocessing/03_passages/history/passages/duplicates.json) lists duplicate passage groups. [`build.json`](preprocessing/03_passages/history/passages/build.json) records the token limit, tokenizer hash, and OCR transcript hashes. |
| Pipeline code and tests | [`preprocessing/03_passages/scripts/engine/passages.py`](preprocessing/03_passages/scripts/engine/passages.py) implements the checks and chunking. [`preprocessing/01_selection/`](preprocessing/01_selection/) holds the PDF rendering and independent OCR scripts. [`preprocessing/03_passages/tests/test_passages.py`](preprocessing/03_passages/tests/test_passages.py) covers representative cases. |

To check a passage against its source, find the matching `<leaflet_id>.json` in the direct Step 4 folder. Use the passage's `source_spans` to locate the original characters in `canonical_text`, then use `pages` to find the relevant page in the PDF named by `source_pdf`. The chunk dataset contains the normalized text. The review queue and page audit identify passages that still require manual verification.
