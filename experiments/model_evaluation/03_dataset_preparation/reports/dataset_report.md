# MediLeaf Pregnancy & Pediatric Safety Dataset Report

## 1. Audit of Prior Dataset & Methodological Defects Identified
An audit of the initial `chunks.jsonl` (1,224 chunks) and `queries.jsonl` (50 queries) revealed five critical defects:
1. **Multi-column reading-order interleaving:** Step 4 `two_columns_heuristic` split pages at `width / 2`, causing 3- and 4-column folded leaflets (e.g., `PIL-0badbca29477f377`) to interleave columns by y-coordinate.
2. **Mid-sentence chunk boundaries:** Splitting on `\n+` line-wraps left **541 / 1,224 (44.2%)** chunks starting mid-sentence (lowercase) and **17** tiny fragments (`< 15` words), plus CMYK printer-bar artifacts.
3. **Missing chunk metadata:** Chunks lacked `medication_names`, `active_ingredients`, `formulations`, `strengths`, and `product_ids` from `Manifest.csv`.
4. **Missing pediatric scope & lactation conflation:** Only 1 of 50 prior queries addressed pediatric dosing/restrictions, while 8 lactation queries were mixed into pregnancy.
5. **Dev/test medication-family leakage & non-mandatory multi-passage labels:** 9 of 10 active-ingredient families overlapped across dev/test, and near-duplicate sister leaflets were counted as multi-passage rather than `alternative` evidence.

## 2. Remediations Implemented
- **Reading-order & boundary repair (`02_chunking.ipynb`):** Added vertical-gutter column detection (`bbox` x-projection), repaired **35** multi-column native pages, stripped CMYK printer bars, joined wrapped lines before sentence-boundary splitting, and enriched all chunks with `Manifest.csv` medication metadata.
  - Lowercase-starting chunks dropped from **541 (44.2%)** to **49 (4.2%)**; tiny chunks (`< 15` words) dropped from **17** to **8**.
  - **1,176** frozen chunks (`c2baab6aa8e606c9fe2cfe5cafe1a72bef577099b11929daeeffc07eb016f8ec`), **0** truncated chunks across all 6 dense model tokenizers (`all-MiniLM-L6-v2` 256-token limit).
- **Quarantined source exclusion:** `PIL-3e3e2f99e3427fb8` (`DRP-15669`, Totalgesic) remains excluded due to unrecoverable garbled OCR on low-resolution artwork.
- **Balanced pregnancy + pediatric benchmark (`03_dataset_preparation.ipynb`):**
  - **50 queries**: `pregnancy` (28), `pediatric` (22); `single_passage` (35), `multi_passage` (9, each verified $\ge 2$ mandatory chunks), `unanswerable` (6, verified against full target leaflets).
  - **Medication-family disjoint split (30:70):** Dev (`15` queries: `Carbocisteine`, `Clotrimazole`, `Dextromethorphan`) vs. Test (`35` queries: `Ambroxol`, `Cetirizine`, `Ibuprofen`, `Loperamide`, `Loratadine`, `Paracetamol`, `Phenylephrine`). Zero family overlap; max cross-split query TF-IDF similarity = `0.5232`.
  - **Frozen test hashes:** `queries_test.jsonl` SHA-256 `d3a0599e0aec8fbbf96d74cd2b7e0e50bd8fafcc67ee2dd19159e5ba34023e85`; `qrels_test.tsv` SHA-256 `1e992c25b1bd4066807afdf63533ebdb759b9ed927e4850d123b1ae3db1f2c6c`.

## 3. Dataset Statistics
- **Corpus:** 99 validated leaflets, 1,176 chunks (median 73 words, max 196 words).
- **Judgments (`qrels.tsv`):** 1,282 judged pairs (`3`: 60, `2`: 2, `0`: 1,220).
- **Evidence (`evidence.jsonl`):** 62 traced spans (`mandatory`: 53, `alternative`: 7, `supporting`: 2).

## 4. Limitations & Pending Expert Review
- **Clinical review pending:** All annotations have `review_status = "draft_pending_pharmacist_review"` and must not be represented as pharmacist-validated ground truth.
- **OCR pages:** 35 native multi-column pages were reordered; OCR-only pages with complex multi-column layouts (e.g., `PIL-00e8151147191e77`) retain Step 4 OCR order and require visual PDF verification during pharmacist review.
