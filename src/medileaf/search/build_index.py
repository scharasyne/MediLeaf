"""Build the dense passage embedding index for MediLeaf."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
from sentence_transformers import SentenceTransformer

DEFAULT_CORPUS_PATH = Path("experiments/model_evaluation/revised_leaflet_benchmark/chunks.jsonl")
DEFAULT_OUT_DIR = Path("data/index")
DEFAULT_MODEL_NAME = "intfloat/e5-small-v2"
DEFAULT_MODEL_REVISION = "ffb93f3bd4047442299a41ebb6fa998a38507c52"
PASSAGE_PREFIX = "passage: "


def load_chunks(corpus_path: Path) -> list[dict[str, Any]]:
    """Load passage records from a JSONL corpus file."""
    chunks: list[dict[str, Any]] = []
    with corpus_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            chunks.append(json.loads(line))
    return chunks


def build_index(
    corpus_path: Path = DEFAULT_CORPUS_PATH,
    out_dir: Path = DEFAULT_OUT_DIR,
    model_name: str = DEFAULT_MODEL_NAME,
    revision: str | None = DEFAULT_MODEL_REVISION,
    batch_size: int = 32,
) -> Path:
    """Embed leaflet chunks with `passage: ` prefix and save normalized vectors + chunk IDs."""
    chunks = load_chunks(corpus_path)
    if not chunks:
        raise ValueError(f"No chunks found in {corpus_path}")

    chunk_ids = [chunk["chunk_id"] for chunk in chunks]
    texts = [f"{PASSAGE_PREFIX}{chunk['text']}" for chunk in chunks]

    encoder = SentenceTransformer(model_name, revision=revision)
    embeddings = encoder.encode(
        texts,
        batch_size=batch_size,
        show_progress_bar=True,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )
    embeddings = np.asarray(embeddings, dtype=np.float32)

    out_dir.mkdir(parents=True, exist_ok=True)
    embeddings_path = out_dir / "embeddings.npy"
    chunk_ids_path = out_dir / "chunk_ids.json"
    meta_path = out_dir / "index_meta.json"

    np.save(embeddings_path, embeddings)
    chunk_ids_path.write_text(json.dumps(chunk_ids, indent=2) + "\n", encoding="utf-8")
    meta_path.write_text(
        json.dumps(
            {
                "model_name": model_name,
                "revision": revision,
                "corpus_path": str(corpus_path),
                "num_chunks": len(chunk_ids),
                "embedding_dim": int(embeddings.shape[1]),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return embeddings_path


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Build MediLeaf passage embedding index.")
    parser.add_argument(
        "--corpus",
        type=Path,
        default=DEFAULT_CORPUS_PATH,
        help="Path to chunks.jsonl corpus file.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Directory to write embeddings.npy and chunk_ids.json.",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL_NAME,
        help="SentenceTransformer model name.",
    )
    parser.add_argument(
        "--revision",
        default=DEFAULT_MODEL_REVISION,
        help="Model revision hash (pass empty string for latest).",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=32,
        help="Encoding batch size.",
    )
    args = parser.parse_args(argv)
    revision = args.revision or None

    embeddings_path = build_index(
        corpus_path=args.corpus,
        out_dir=args.out_dir,
        model_name=args.model,
        revision=revision,
        batch_size=args.batch_size,
    )
    print(f"Saved index to {embeddings_path.parent}")


if __name__ == "__main__":
    main()
