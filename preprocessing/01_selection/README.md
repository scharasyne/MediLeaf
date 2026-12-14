# 1. Verify and select the source leaflets

See the [Philippine FDA review](reports/PH_FDA.md) and [product-level evidence](reports/ph_registration.csv) for registration checks across all 117 original PDFs.

Run [select_leaflets.py](scripts/select_leaflets.py) to reproduce [selection.csv](outputs/selection.csv). Filter the decision column by `retain` or `add` for the active 100. The other decisions document six language exclusions, three confirmed issues and eight reserves. The [criteria](../README.md) define the ordering.

The inputs are the [original PDFs and decision log](../../resources/Medicines%20-%20Verified%20PILs/), [original JSON](../../resources/PIL%20Text%20Extraction/step4_direct/), [previous selection](inputs/previous_selection.csv) and local OCR cache. [Retained baseline intervals](inputs/retained_spans.jsonl) freeze the original 94 English members' passage IDs, offsets and pregnancy match indicators for independent verification in Step 4.

The script compares English markers (the, and, with, your, this, take) with Spanish markers (el, del, los, con, este, tomar) in each extraction. If either count reaches five, the higher tally must agree with metadata. The sparse record DRP-6328 is already on hold. This check is a consistency screen.

Each source page is rendered in grayscale at up to 4× scale with the longest side capped at 3,400 pixels. The build reuses Vision transcripts after checking fresh pixel hashes against the [original render hashes](inputs/render_hashes.json). [Transcript hashes](outputs/ocr_hashes.json) identify the readings used.

To regenerate a missing cache on macOS with Swift and Vision, run these commands from the repository root. OCR results may vary by operating system.

```sh
python3 preprocessing/01_selection/scripts/render_qc.py
swiftc preprocessing/01_selection/scripts/vision.swift -o preprocessing/01_selection/inputs/check
preprocessing/01_selection/inputs/check preprocessing/01_selection/inputs/vision/*.png
```
