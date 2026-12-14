# Rebuilding the historical multilingual corpus

This stage reads the local `resources/PIL Text Extraction/step4_direct` JSON and the PDFs under `resources`. The screened folder supplies membership only. The 117 unique PDF hashes and the 59 screened files do not designate a unique set of 100. The provisional selection takes ten per medicine group, ranking confirmed problems last, then preferring screened membership, English, pages without OCR flags and finally ascending leaflet ID. It includes six Spanish leaflets and products outside the screened OTC scope. The [queue](../../01_selection/inputs/previous_selection.csv) records membership and hashes. All 117 remain available.

## Run locally

Use Python 3.12 or newer and install `python3 -m pip install -e '.[passages]'`. The tested versions were PyMuPDF 1.28.2 and tokenizers 0.23.3. The pinned multilingual cased WordPiece tokenizer.json comes from the local Hugging Face cache for `tabularisai/multilingual-sentiment-analysis` revision `eea032081f8d247b4303ef3565e7cec1b6f201c9`. Only its tokenizer is used. Set MEDILEAF_TOKENIZER to a local copy if outside the cache. The runner checks SHA-256 bf1b59b7b11c95f194f51708d918eea378e09d05f84c0e1656dc5180e8117088. The 250-token target excludes special tokens and metadata. Other tokenizers may count differently.

The local independent transcripts already exist. To regenerate them on macOS with Swift and Vision, run the following from the repository root. Vision results can change across OS releases. Keep the transcripts to reproduce the exact review flags. Build hashes record the inputs.

```sh
python3 preprocessing/01_selection/scripts/render_qc.py
swiftc preprocessing/01_selection/scripts/vision.swift -o preprocessing/01_selection/inputs/check
preprocessing/01_selection/inputs/check preprocessing/01_selection/inputs/vision/*.png
```

Run the same four-document pilot, tests and full build. The pilot writes separately to preprocessing/03_passages/history/pilot. It includes Tusedex, a rotated carton, a Spanish six-page leaflet and the damaged Kidiron scan.

```sh
python3 -m medileaf passages PIL-04c6196436c095f3 PIL-0d4ac7d0018f5233 PIL-36d1059995a4bf72 PIL-dd1ea1d47f081bfb
python3 -m unittest discover -s preprocessing/03_passages/tests
python3 -m medileaf passages
```

## Reading and auditing the output

Under `preprocessing/03_passages/history/passages/`, chunks_100.jsonl contains the provisional subset and chunks.jsonl contains the full pool. Do not concatenate them. Each row names the primary product, retains all mappings with their registered wording and splits strength from formulation heuristically. Multi-product leaflets require manual attribution. A null heading denotes text before the first recognized heading or an unstructured page. Section IDs are local to each leaflet. A heading is stored on every continuation and included in passage text only where printed.

**Use source_spans for exact offsets.** Each pair is a zero-based, end-exclusive Python character interval in the original canonical_text, including separator whitespace. Pages are one-based. The start and end fields bound the intervals and may enclose unrelated text on reordered pages. To reconstruct the raw passage in reading order, use the following expression.

```python
raw = "".join(document["canonical_text"][a:b] for a,b in chunk["source_spans"])
```

Panel boundaries come from visual inspection of 13 interleaved pages in this release. The builder orders regions within panels, attaches detached bullets by geometry, collapses dot leaders, joins wrapped lines, and uses tabs for likely adjacent cells. It preserves word spelling and printed hyphens. Section detection uses English and Spanish patterns, casing and numbered headings. Long passages break at paragraphs, bullets, sentences or long enumerations. Introductory labels and qualifying clauses stay attached where recognized. Oversize indivisible units are flagged. Paragraph, list, heading, column and table associations remain heuristic. Recheck gutters before applying this to changed PDFs.

Audit.json records page flags, unmatched heading candidates, missing-word samples, order reversals of unique three-word sequences and clinical term differences with lines from both sources. These are page-level count comparisons. Equal counts can hide a changed association, and OCR or punctuation can produce false alarms. Review both columns of the original rendered page, especially tables, negation, dose, age, pregnancy and qualifications. The independent transcript never replaces clinical text. Flags generally apply to all chunks touching a page. Duplicate flags and duplicates.json refer to the full pool after whitespace folding. Repeated warnings and headings are retained. Review the [report](reports/passage_qc.md) before using these drafts.
