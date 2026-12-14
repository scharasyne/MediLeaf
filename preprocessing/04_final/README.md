# 4. Verify and publish the dataset

[verify.py](scripts/verify.py) checks the serialized candidate, writes [coverage.csv](reports/coverage.csv) and [QC.md](reports/QC.md), then publishes [chunks_100_english.jsonl](outputs/chunks_100_english.jsonl). Each row represents a distinct passage within a leaflet and product. Identical warnings for different products retain their own rows.

Use the leaflet ID to find the Step 2 JSON and open its `source_pdf` under [resources](../../resources/). Pages are one-based. Each pair in `source_spans` is a zero-based, end-exclusive interval in `canonical_text`. Use the ordered pairs for reordered columns. The outer `start` and `end` bound the intervals. For repeated text, use `occurrences` to recover individual headings, pages, flags and intervals. Count the top-level spans once. The optional `context_prefix` comes from `heading_spans` and is separate from the body. Use `before_cleanup` to inspect formatting changes.

The audit checks full coverage for every selected leaflet, including the six new members. It additionally compares the retained 94 against the earlier baseline by leaflet ID and source intervals. Manual review remains open for flagged text.
