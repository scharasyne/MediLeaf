# MediLeaf

The current [English-only preprocessing workflow](preprocessing/README.md) contains the [100-leaflet dataset](preprocessing/04_final/outputs/chunks_100_english.jsonl) and [verification results](preprocessing/04_final/reports/QC.md). The earlier corpus and extraction commands are documented below.

MediLeaf is a patient information leaflet corpus and extraction pipeline for an OTC medication RAG research prototype. The December 2026 release starts from 117 verified-format leaflets. Step 3 selects 59 Philippine FDA OTC leaflets from that pool, and Step 4 extracts page-aware text for the screened set and the full pool.

| Track | Leaflets | Pages | OCR pages | Pages for review |
|---|---:|---:|---:|---:|
| Step 3 screened | 59 | 81 | 36 | 67 |
| Direct extraction | 117 | 258 | 62 | 127 |

## Repository layout

| Path | Contents |
|---|---|
| `src/medileaf/` | Import, sample, extract, and validate the corpus |
| `data/manifests/` | PDF inventory, source links, product mappings, and the frozen Step 3 snapshot |
| `data/raw/pils/` | Local PDFs stored once under their SHA-256 hashes |
| `data/processed/v1/screened/` | Local JSON for the 59-leaflet screened track |
| `data/processed/v1/direct/` | Local JSON for the 117-leaflet direct track |
| [Preprocessing](preprocessing/README.md) | Step-specific scripts, datasets, and audit reports |
| [Model evaluation](experiments/model_evaluation/README.md) | Numbered notebooks, benchmark outputs, and results from the initial development run |
| `docs/` | Implementation guide and source policy |

## Verify the public checkout

Python 3.12 or later is required. The manifest and snapshot checks use only the standard library.

```powershell
python -m pip install -e .
python -m medileaf screen
python -m medileaf verify
```

## Import and verify the local corpus

Point the importer at the existing project workspace containing `Medicines`, `FDA PILs`, `Medicines - Verified PILs`, and `PIL Text Extraction`. The source collection manifest preserves all 310 PDF entries and maps them to 167 unique files.

```powershell
python -m medileaf import-workspace "C:\path\to\nlp project"
python -m medileaf verify --require-local
```

Each JSON file retains a stable leaflet ID, source path and hash, product mappings, page text, offsets, bounding boxes, and review flags. The local verification checks file hashes, page offsets, frozen membership, and text agreement for leaflets shared by both tracks.

## Regenerate extraction

On Windows with the English OCR language pack installed, install the OCR extra and use a fresh output directory.

```powershell
python -m pip install -e ".[ocr]"
python -m medileaf extract --output data/processed/regenerated
```

For text PDFs on another platform, install `.[pdf]` and run with `--native-only`. Pages needing OCR are marked for follow-up.

The [Step 3 manifest](data/manifests/step3_manifest.csv) records eligibility and source evidence. The [extraction report](preprocessing/02_extraction/reports/extraction_summary.md) and [page review queue](preprocessing/02_extraction/reports/extraction_review_queue.csv) record the outstanding review. See [data access and provenance](docs/data_access.md) for the local payloads and source terms.

## Web Search Prototype

The prototype indexes the evaluation passage corpus (`experiments/model_evaluation/revised_leaflet_benchmark/chunks.jsonl`) using `intfloat/e5-small-v2` (revision `ffb93f3bd4047442299a41ebb6fa998a38507c52`) and serves a local search API and web UI.

1. **Build the passage index** (saves normalized vectors to `data/index/embeddings.npy` and row-aligned chunk IDs to `data/index/chunk_ids.json`):

```bash
PYTHONPATH=src ./venv/bin/python -m medileaf.search.build_index
```

2. **Start the search API and web UI**:

```bash
HF_HUB_OFFLINE=1 PYTHONPATH=src ./venv/bin/python -m medileaf.search.server
```

Then open <http://127.0.0.1:8000> in your browser.

