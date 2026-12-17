"""Standardized R1-R6 retrieval strategies for MediLeaf."""

from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

from medileaf.search.build_index import (
    DEFAULT_CORPUS_PATH,
    DEFAULT_MODEL_NAME,
    DEFAULT_MODEL_REVISION,
    DEFAULT_OUT_DIR,
    load_chunks,
)

StrategyName = Literal["R1", "R2", "R3", "R4", "R5", "R6"]
DEFAULT_CROSS_ENCODER = "cross-encoder/ms-marco-MiniLM-L-6-v2"
QUERY_PREFIX = "query: "


def tokenize(text: str) -> list[str]:
    """Lowercase \\w+ tokenization matching 04_model_evaluation.ipynb."""
    return re.findall(r"\w+", text.casefold())


@dataclass
class RetrievedPassage:
    chunk_id: str
    leaflet_id: str | None
    product_id: str | None
    medication_name: str
    active_ingredients: list[str]
    strength: list[str]
    formulation: list[str]
    section_heading: str | None
    source_pages: list[int]
    text: str
    retrieval_rank: int
    retrieval_score: float
    reranking_score: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _medication_name(chunk: dict[str, Any]) -> str:
    brand = (chunk.get("brand") or "").strip()
    meds = [m.strip() for m in (chunk.get("medication_names") or []) if m and m.strip()]
    ings = [a.strip() for a in (chunk.get("active_ingredients") or []) if a and a.strip()]
    if brand and brand.lower() != "unbranded":
        return brand
    if meds and meds[0].lower() != "unbranded":
        return meds[0]
    if ings:
        return ings[0]
    return chunk.get("group") or "Unknown Product"


def _to_passage(
    chunk: dict[str, Any],
    rank: int,
    retrieval_score: float,
    reranking_score: float | None = None,
) -> RetrievedPassage:
    product_ids = chunk.get("product_ids") or []
    return RetrievedPassage(
        chunk_id=chunk["chunk_id"],
        leaflet_id=chunk.get("leaflet_id"),
        product_id=chunk.get("primary_product_id") or (product_ids[0] if product_ids else None),
        medication_name=_medication_name(chunk),
        active_ingredients=chunk.get("active_ingredients") or [],
        strength=chunk.get("strengths") or [],
        formulation=chunk.get("formulations") or [],
        section_heading=chunk.get("section_title"),
        source_pages=chunk.get("source_pages") or [],
        text=chunk.get("text", ""),
        retrieval_rank=rank,
        retrieval_score=float(retrieval_score),
        reranking_score=float(reranking_score) if reranking_score is not None else None,
    )


class UnifiedRetriever:
    """Supports R1 (BM25), R2 (Dense), R3 (Hybrid RRF), and R4-R6 (Cross-Encoder reranked)."""

    def __init__(
        self,
        corpus_path: Path = DEFAULT_CORPUS_PATH,
        index_dir: Path = DEFAULT_OUT_DIR,
        dense_model_name: str = DEFAULT_MODEL_NAME,
        dense_revision: str | None = DEFAULT_MODEL_REVISION,
        cross_encoder_name: str = DEFAULT_CROSS_ENCODER,
    ) -> None:
        self.chunks = load_chunks(corpus_path)
        self.chunk_ids = [c["chunk_id"] for c in self.chunks]
        self.id_to_idx = {cid: i for i, cid in enumerate(self.chunk_ids)}

        # Sparse (BM25)
        self.bm25 = BM25Okapi([tokenize(c["text"]) for c in self.chunks])

        # Dense (E5-small-v2)
        emb_path = index_dir / "embeddings.npy"
        ids_path = index_dir / "chunk_ids.json"
        self.embeddings = np.load(emb_path).astype(np.float32, copy=False)
        indexed_ids: list[str] = json.loads(ids_path.read_text(encoding="utf-8"))
        if indexed_ids != self.chunk_ids:
            raise ValueError("Index chunk_ids.json does not match corpus order.")
        self.encoder = SentenceTransformer(dense_model_name, revision=dense_revision)

        # Lazy-loaded CrossEncoder for R4-R6
        self._cross_encoder_name = cross_encoder_name
        self._cross_encoder: CrossEncoder | None = None

    @property
    def cross_encoder(self) -> CrossEncoder:
        if self._cross_encoder is None:
            self._cross_encoder = CrossEncoder(self._cross_encoder_name)
        return self._cross_encoder

    def _sparse_rank(self, query: str, k: int) -> list[tuple[int, float]]:
        scores = self.bm25.get_scores(tokenize(query))
        top_idx = np.argsort(-scores)[:k]
        return [(int(i), float(scores[i])) for i in top_idx]

    def _dense_rank(self, query: str, k: int) -> list[tuple[int, float]]:
        q_vec = self.encoder.encode(
            f"{QUERY_PREFIX}{query.strip()}",
            normalize_embeddings=True,
            convert_to_numpy=True,
        ).astype(np.float32, copy=False)
        scores = self.embeddings @ q_vec
        top_idx = np.argsort(-scores)[:k]
        return [(int(i), float(scores[i])) for i in top_idx]

    def _hybrid_rrf(
        self, query: str, candidate_k: int, rrf_k: int = 60
    ) -> list[tuple[int, float]]:
        sparse = self._sparse_rank(query, candidate_k)
        dense = self._dense_rank(query, candidate_k)
        rrf_scores: dict[int, float] = {}
        for rank, (idx, _) in enumerate(sparse, start=1):
            rrf_scores[idx] = rrf_scores.get(idx, 0.0) + 1.0 / (rrf_k + rank)
        for rank, (idx, _) in enumerate(dense, start=1):
            rrf_scores[idx] = rrf_scores.get(idx, 0.0) + 1.0 / (rrf_k + rank)
        return sorted(rrf_scores.items(), key=lambda x: -x[1])[:candidate_k]

    def retrieve(
        self,
        query: str,
        strategy: StrategyName = "R2",
        top_k: int = 5,
        candidate_k: int = 20,
    ) -> tuple[list[RetrievedPassage], float]:
        """Run the selected retrieval strategy and return (passages, latency_ms)."""
        t0 = time.perf_counter()
        cleaned = query.strip()
        if not cleaned:
            return [], 0.0

        use_rerank = strategy in ("R4", "R5", "R6")
        base_k = candidate_k if use_rerank else top_k

        if strategy in ("R1", "R4"):
            candidates = self._sparse_rank(cleaned, base_k)
        elif strategy in ("R2", "R5"):
            candidates = self._dense_rank(cleaned, base_k)
        elif strategy in ("R3", "R6"):
            candidates = self._hybrid_rrf(cleaned, base_k)
        else:
            raise ValueError(f"Unknown strategy: {strategy}")

        if not use_rerank:
            passages = [
                _to_passage(self.chunks[idx], rank=r, retrieval_score=score)
                for r, (idx, score) in enumerate(candidates[:top_k], start=1)
            ]
        else:
            pairs = [(cleaned, self.chunks[idx]["text"]) for idx, _ in candidates]
            rerank_scores = self.cross_encoder.predict(pairs)
            combined = [
                (idx, ret_score, float(rr_score))
                for (idx, ret_score), rr_score in zip(candidates, rerank_scores)
            ]
            combined.sort(key=lambda x: -x[2])
            passages = [
                _to_passage(
                    self.chunks[idx],
                    rank=r,
                    retrieval_score=ret_score,
                    reranking_score=rr_score,
                )
                for r, (idx, ret_score, rr_score) in enumerate(combined[:top_k], start=1)
            ]

        latency_ms = (time.perf_counter() - t0) * 1000.0
        return passages, latency_ms
