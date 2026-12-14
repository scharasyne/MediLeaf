"""Exercise the Step 5 tools locally with neutral fixture text."""

import json
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_text_splitters import RecursiveCharacterTextSplitter
from PIL import Image, ImageDraw, ImageFont
import pymupdf
import pytesseract
from qdrant_client import QdrantClient, models
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer
from streamlit.testing.v1 import AppTest
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

RAG = Path(__file__).resolve().parent
LOCAL = RAG.parent / ".venv"


def check_pdf_and_ocr():
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((30, 40), "Environment check")
        assert page.get_text().strip() == "Environment check"

    ocr = LOCAL / "rag-tools/ocr"
    pytesseract.pytesseract.tesseract_cmd = str(ocr / "Library/bin/tesseract.exe")
    os.environ["TESSDATA_PREFIX"] = str(ocr / "share/tessdata")
    image = Image.new("RGB", (450, 100), "white")
    ImageDraw.Draw(image).text(
        (20, 25), "Environment check", font=ImageFont.load_default(size=32), fill="black"
    )
    text = pytesseract.image_to_string(
        image, lang="eng", config="--psm 7", timeout=20
    )
    assert text.strip() == "Environment check", text
    return str(pytesseract.get_tesseract_version())


def model_path(name, revision):
    path = LOCAL / "rag-models" / name
    metadata = path / ".cache/huggingface/download/model.safetensors.metadata"
    assert metadata.read_text(encoding="utf-8").splitlines()[0] == revision
    return path


def check_models():
    torch.set_num_threads(2)
    pinned = json.loads((RAG / "models.json").read_text(encoding="utf-8"))
    docs = ["apricot orchard", "ocean tides", "mountain weather"]
    splitter = RecursiveCharacterTextSplitter(chunk_size=10, chunk_overlap=2, length_function=len)
    chunks = splitter.split_text("apricot orchard ocean tides")
    assert len(chunks) > 1 and all(len(chunk) <= 10 for chunk in chunks)
    bm25 = BM25Okapi([doc.split() for doc in docs])
    assert int(bm25.get_scores(["apricot"]).argmax()) == 0

    model = SentenceTransformer(
        str(model_path("embedding", pinned["embedding"]["revision"])), device="cpu", local_files_only=True
    )
    embeddings = model.encode(docs, normalize_embeddings=True)
    assert embeddings.shape == (len(docs), 384)
    qdrant = QdrantClient(":memory:")
    qdrant.create_collection("smoke", vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE))
    qdrant.upsert("smoke", [models.PointStruct(id=i, vector=row.tolist()) for i, row in enumerate(embeddings)])
    assert qdrant.query_points("smoke", query=embeddings[0].tolist(), limit=1).points[0].id == 0
    qdrant.close()

    generator_path = model_path("generation", pinned["generation"]["revision"])
    tokenizer = AutoTokenizer.from_pretrained(generator_path, local_files_only=True)
    generator = AutoModelForCausalLM.from_pretrained(generator_path, local_files_only=True, use_safetensors=True)
    inputs = tokenizer("The capital of France is", return_tensors="pt")
    with torch.inference_mode():
        sample = generator.generate(**inputs, max_new_tokens=2, do_sample=False)
    assert sample.shape[1] > inputs.input_ids.shape[1]
    return pinned


def main():
    result = {"tesseract": check_pdf_and_ocr()}
    api = FastAPI()

    @api.get("/health")
    def health():
        return {"status": "ok"}

    assert TestClient(api).get("/health").json() == {"status": "ok"}
    app = AppTest.from_string("import streamlit as st\nst.write('Environment check')").run()
    assert not app.exception and app.markdown[0].value == "Environment check"
    result["models"] = check_models()
    result["passed"] = ["PyMuPDF", "pytesseract", "LangChain splitting", "BM25", "Sentence Transformers",
                        "Qdrant local client", "causal generation", "FastAPI", "Streamlit"]
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
