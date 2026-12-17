# Retrieval evaluation workflow

These notebooks start from the frozen Philippine FDA collection of 100 patient information leaflets (PILs). The source notes cover the candidate manifest, PDF selection, and page-aware text extraction. The English-only pregnancy preprocessing pipeline uses a separate corpus. [Frozen corpus and extraction notes](../../resources/Final%20100%20PIL%20Dataset/Steps%203%20and%204.md) · [English-only preprocessing](../../preprocessing/README.md)

## 01. Validate the corpus

Checked the extracted JSON against the source PDFs, manifest, hashes, page counts, text offsets, and bounding boxes. Flagged near-duplicate leaflets for the later split checks. Of 100 leaflets, 99 proceeded to chunking and one was excluded for garbled OCR. [Validation notebook](01_corpus_validation/01_corpus_validation.ipynb)

- `outputs/` contains the [validated corpus manifest](01_corpus_validation/outputs/validated_corpus_manifest.json), which lists the eligible leaflets and the exclusion.
- `reports/` contains the [validation summary](01_corpus_validation/reports/validation_summary.json), [leaflet-level checks](01_corpus_validation/reports/validation_report.csv), and [near-duplicate pairs](01_corpus_validation/reports/near_duplicates.csv).

## 02. Repair reading order and build passages

Used the validation manifest to load the eligible leaflets. Reordered 35 multi-column pages, removed printer artifacts, and joined wrapped lines before splitting text into passages. The 1,176 passages retain leaflet and product IDs, source pages, and character offsets. The tokenizer audit recorded zero truncated passages across the six dense encoders. [Chunking notebook](02_chunking/02_chunking.ipynb)

- `outputs/` contains the [passages](02_chunking/outputs/chunks.jsonl) used to build the benchmark.
- `reports/` contains [corpus statistics and tokenizer checks](02_chunking/reports/corpus_stats.json).

## 03. Prepare the benchmark

Built 50 draft questions with graded passage relevance judgments and linked evidence. The benchmark covers 28 pregnancy questions and 22 pediatric questions. Medication families are disjoint across the development split (15 questions) and the held-out test split (35 questions). Pharmacist review is pending. [Dataset preparation notebook](03_dataset_preparation/03_dataset_preparation.ipynb)

- `outputs/` contains the [questions](03_dataset_preparation/outputs/queries.jsonl), [relevance judgments](03_dataset_preparation/outputs/qrels.tsv), and [evidence spans](03_dataset_preparation/outputs/evidence.jsonl). The development and test files use the `_dev` and `_test` suffixes.
- `reports/` contains the [annotation guidelines](03_dataset_preparation/reports/annotation_guidelines.md), [dataset report](03_dataset_preparation/reports/dataset_report.md), and [dataset statistics](03_dataset_preparation/reports/dataset_stats.json).

## 04. Compare retrievers

The evaluation notebook loads the Step 02 passages and Step 03 development questions and judgments. It compares BM25 with six dense encoders at ranks 1, 3, 5, and 10. It writes aggregate metrics, rankings, timings, and input hashes to `04_model_evaluation/reports/` when run. Reusable embeddings live in the Git-ignored `04_model_evaluation/cache/`. [Evaluation notebook](04_model_evaluation/04_model_evaluation.ipynb)

The saved development run used an earlier 1,224-passage corpus and different development files, as shown by the input hashes. Its executed notebook and reports are in `04_model_evaluation/history/initial_dev_run/`. Evaluation on the 1,176-passage corpus is pending. [Archived notebook](04_model_evaluation/history/initial_dev_run/04_model_evaluation.ipynb) · [Comparison table](04_model_evaluation/history/initial_dev_run/reports/comparison_dev.csv) · [Run manifest](04_model_evaluation/history/initial_dev_run/reports/evaluation_manifest.json)

The [preliminary evaluation notebook](history/preliminary_evaluation.ipynb) is an older experiment that uses the English-only preprocessing export and reviewer-supplied judgments.

## Run the notebooks

Open Jupyter from the repository root and run 01 through 04 in order. The kernel needs NumPy, pandas, PyMuPDF, scikit-learn, Transformers, rank-bm25, PyTorch, Sentence Transformers, and Matplotlib. Step 02 loads model tokenizers and Step 04 also loads model weights. The run manifest records the versions used in the archived development run.
