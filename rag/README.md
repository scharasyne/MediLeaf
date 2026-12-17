# Philippine FDA OTC RAG setup

This environment supports the OTC prototype in the [implementation guide](../docs/otc_rag_implementation_guide.pdf). It uses CPython 3.12 on Windows x64 and a project-local CPU PyTorch build. The selected corpus lives in the sibling `Final 100 PIL Dataset` folder.

## Step 5 environment

| Component | Setup |
|---|---|
| Python | `.venv/rag/Scripts/python.exe` with [locked dependencies](requirements-win-py312.lock.txt) |
| PDF and OCR | PyMuPDF, Windows OCR, and Tesseract 5.5.5 with pytesseract and English data |
| Splitting and retrieval | LangChain text splitters, Sentence Transformers, rank-bm25, Qdrant client |
| Models | BGE Small English v1.5 embeddings and Qwen2.5 0.5B Instruct generation at the [recorded revisions](models.json) |
| Interface | FastAPI, Uvicorn, and Streamlit |

Run the offline smoke test from the repository root. It uses neutral fixture text, runs a temporary in-memory Qdrant collection, and tests both local model weights. The server launch is in Step 8 of the guide.

```powershell
& .venv/rag/Scripts/python.exe rag/smoke_test.py
```

## Rebuild the environment

Use `uv` with an installed 64-bit Python 3.12, [micromamba](https://mamba.readthedocs.io/en/latest/installation/micromamba-installation.html), and the Windows English OCR language pack. Run from the MediLeaf repository root.

```powershell
uv venv .venv/rag --python 3.12
uv pip sync rag/requirements-win-py312.lock.txt --python .venv/rag/Scripts/python.exe
micromamba create -y -p .venv/rag-tools/ocr --file rag/tesseract-win-64.lock.txt
```

Download the two public model snapshots into `.venv/rag-models` with the pinned Hugging Face CLI from the environment. Use the full revisions in `models.json`. The environment smoke test checks the revision recorded in each local download.

```powershell
& .venv/rag/Scripts/hf.exe download BAAI/bge-small-en-v1.5 --revision 5c38ec7c405ec4b44b94cc5a9bb96e735b38267a --include '*.json' '*.txt' 'model.safetensors' --local-dir .venv/rag-models/embedding
& .venv/rag/Scripts/hf.exe download Qwen/Qwen2.5-0.5B-Instruct --revision 7ae557604adf67be50417f59c2c2f167def9a775 --include '*.json' '*.txt' 'model.safetensors' --local-dir .venv/rag-models/generation
```

## Rebuild the corpus artifacts

```powershell
& .venv/rag/Scripts/python.exe rag/build_corpus.py manifest
& .venv/rag/Scripts/python.exe rag/build_corpus.py extract
```

See the [corpus and extraction notes](../resources/Final%20100%20PIL%20Dataset/Steps%203%20and%204.md) for the selection scope and review status.
