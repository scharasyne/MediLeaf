# 2. Prepare the English PDFs and extracted text

[prepare.py](scripts/prepare.py) checks source hashes and stages the 100 English records in [leaflets.jsonl](outputs/leaflets.jsonl). Each line preserves the original Step 4 JSON fields, including canonical text, page offsets, region boxes and extraction method. The original extraction used PyMuPDF and Windows OCR. Reusing these records preserves the character coordinates used by the baseline.

Resolve each record’s `source_pdf` relative to [resources](../../resources/). The [source manifest](../01_selection/outputs/selection.csv) maps leaflet IDs to those files. [pages.csv](outputs/pages.csv) lists page numbers, extraction methods and independent OCR hashes. [Step 1 OCR](../01_selection/inputs/vision/) contains the independent comparison text keyed by PDF SHA-256 and page number.
