# English leaflet preprocessing

For the frozen Philippine FDA collection, see the [Step 4 transcription and registration workflow](02_extraction/ph_step4/README.md) and its [release summary](02_extraction/ph_step4/reports/summary.json).

**Use [04_final/outputs/chunks_100_english.jsonl](04_final/outputs/chunks_100_english.jsonl)** for the pregnancy retrieval study. This release has 100 English leaflets, 210 pages and 2,286 passages. The [quality report](04_final/reports/QC.md) records the checks and the remaining manual review.

| Step | Instructions and executable script | Data and review files |
|---|---|---|
| 1. Verify originals and select English sources | [Selection](01_selection/README.md) · [select_leaflets.py](01_selection/scripts/select_leaflets.py) | [All 117 decisions](01_selection/outputs/selection.csv) |
| 2. Preserve page-aware extraction | [Source preparation](02_extraction/README.md) · [prepare.py](02_extraction/scripts/prepare.py) | [Original PDFs](../resources/Medicines%20-%20Verified%20PILs/) · [100 extracted records](02_extraction/outputs/leaflets.jsonl) · [Page index](02_extraction/outputs/pages.csv) |
| 3. Clean text and chunk by section | [Chunking](03_passages/README.md) · [chunk.py](03_passages/scripts/chunk.py) | [2,299 occurrences](03_passages/outputs/occurrences.jsonl) · [Page audit](03_passages/reports/page_audit.json) · [Pregnancy review](03_passages/reports/pregnancy_review.csv) |
| 4. Deduplicate and verify | [Verification](04_final/README.md) · [verify.py](04_final/scripts/verify.py) | [Final JSONL](04_final/outputs/chunks_100_english.jsonl) · [Coverage by leaflet](04_final/reports/coverage.csv) · [QC](04_final/reports/QC.md) |

Each step opens with a README. Use `scripts/` for code, `outputs/` for generated datasets and `reports/` for checks. Step 1 keeps frozen references and OCR transcripts in `inputs/`. Step 3 keeps regression tests in `tests/`. Earlier results live in the relevant step’s `history/` folder.

## Inclusion and exclusion criteria

1. **Source identity.** Count each distinct verified PDF once. Require matching PDF and extracted JSON hashes, leaflet ID, source path, product ID, page count and canonical page offsets. Re-render every original page and compare its pixels with the independent OCR input.
2. **English only.** Require English in the source decision log, extracted metadata and prior inventory. Cross-check the extracted language using common English and Spanish function words. Investigate conflicting classifications before proceeding. A country or brand alone cannot establish language.
3. **Document quality.** Hold the three previously confirmed P0 cases for review. DRP-6328 has severe extraction loss, DRP-11228-01 has corrupted dosage text and DR-XY34979 has an unresolved pregnancy statement and formulation discrepancy. Preserve lower-priority flags in the dataset.
4. **Keep 100 distinct leaflets.** Retain the 94 eligible English members of the previous 100. For each replacement round, take at most one candidate per group that has eligible reserves. Rank candidates within each group, then group winners, by prior Step 3 screening membership, P2 before P1, then ascending leaflet ID. Repeat until 100. This rule adds six documents from five groups. It limits disruption to the earlier sample. The group sizes now range from five to twelve.
5. **Study scope.** Pregnancy is the research focus. Membership and section retention are independent of pregnancy mentions. Keep all sections, including unrelated warnings and administration instructions. The dataset is multinational and includes 53 members of the original Philippine OTC screened cohort. No pediatric queries, annotations or evaluations are generated.
6. **Evidence preservation.** Preserve printed clinical wording, numbers, units, negations, conditions and source references. Flag questionable text for review. Merge exact repetitions only within the same leaflet and product. Require full direct character coverage and a 250-token maximum before publication.

## Why the sample changed

The original 117 included six Spanish AEMPS publications, five dextromethorphan and one clotrimazole. The previous rule took ten from each group and treated English as a preference. Each of those two groups contained exactly ten candidates, so all six entered that sample. Requiring English leaves five and nine eligible English sources respectively in those groups. The English selection excludes all six from downstream datasets. Historical originals and decision records remain available for provenance.

## Rebuild

From the repository root, use Python 3.12 or newer with the [pinned dependencies](requirements.txt). The [runner](run.py) executes the numbered scripts in order.

```sh
python3 -m pip install -r preprocessing/requirements.txt
python3 preprocessing/run.py
```

The full rebuild reads the original repository inputs and independent OCR cache described in Step 1. Step 3 uses the original PDFs under resources, the Step 1 transcripts, the Step 2 records and the [tokenizer](03_passages/README.md). The local full-text files are excluded from Git by the [folder rules](.gitignore). Keep the local folder with the project when working offline.
