# FDA corpus manifest and text extraction

## Step 3. Candidate manifest

The [research manifest](Step%203%20Research%20Manifest.csv) records 165 candidate FDA product registrations. The frozen selection contains 114 product mappings for 100 leaflets across 10 groups. Of the 51 excluded candidates, 48 sit outside the frozen allocation and three are package inserts. The [allocation](Redistribution.md), [group counts](Group%20Counts.csv), and [snapshot](Corpus%20Snapshot.json) document the seed, reserve substitutions, and SHA-256 values.

The manifest includes the archived product record and expiry, leaflet source and revision, selection decision, and earlier eligibility decision. Missing values reflect gaps in the archive. The `sha256` column identifies each product's archived FDA original. `selected_pdf_sha256` identifies the PDF in the frozen collection. Five product mappings have different original and selected file hashes, including shared or modified copies. The eligibility flags identify those mappings for review.

The selected mappings include 71 listed as OTC, 29 prescription, six household remedy, and eight with no recorded classification. An `included` row records membership in the frozen selection. The CSV retains prior screening findings about combinations, dosage form, and printed product or strength differences. Registration dates and classifications come from the archived FDA records.

## Step 4. Extraction and review

[Leaflet JSON files](Step%204%20Text%20Extraction/Leaflets/) preserve the selected PDF path and hash, the FDA mappings, page text, and layout regions. Page offsets are zero-based, end-exclusive offsets into `canonical_text`. Region offsets use the same convention within each page. Region boxes use PDF points from the top left. The [leaflet text index](Step%204%20Text%20Extraction/Leaflet%20Text%20Index.csv) carries normalized text hashes for duplicate review.

PyMuPDF provides native text. Windows OCR recovers scanned or damaged text when needed. Tesseract 5.5.5 independently compares rendered pages and can recover text from missed panels. The [extraction quality log](Step%204%20Text%20Extraction/Extraction%20Quality%20Log.csv) lists all pages and extraction flags. The measurement comparison counts numbers next to units that differ between the extractors. These differences can come from OCR noise, repeated panels, or incomplete text and require visual review. See the [extraction totals](Step%204%20Text%20Extraction/Extraction%20Summary.json).

Visual checks sampled all ten groups and investigated sparse text and OCR disagreements.

| FDA registration | Page | Finding |
|---|---:|---|
| DRP-14736, DRP-14735 | 1 | Native text primarily captured the artwork form. The two leaflet panels were cropped and OCRed at 450 DPI in reading order. Check the dose table against the original row and column positions. |
| DRP-852-03, DRP-852-05, DRP-9296, DRP-9296-01 | 1 | Tesseract recovered leaflet text missing from the primary extraction. Panel order, numbers, and units await second review. |
| DRP-15669 | 1 | Quarantined for garbled safety-critical text in the annotated, low-resolution artwork. The PDF and draft extraction are retained for review. |
| DR-XY25228, DR-XY27723 | 2 | Visual comparison confirmed that the short final pages are chiefly manufacturer and distributor details. |

Second-reviewer and pharmacist checks remain pending. Use the source pages to resolve uncertain readings and the prior product or formulation conflicts before using those passages as study evidence.

The [Step 5 environment](../../rag/README.md) contains the pinned setup and offline smoke test. The [retrieval evaluation workflow](../../experiments/model_evaluation/README.md) documents the notebooks built from this extraction.
