"""Small Python API and static web server for MediLeaf RAG."""

from __future__ import annotations

import argparse
import json
import os
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from medileaf.rag.generator import generate_answer
from medileaf.rag.retrieval import StrategyName, UnifiedRetriever
from medileaf.search.build_index import (
    DEFAULT_CORPUS_PATH,
    DEFAULT_MODEL_NAME,
    DEFAULT_MODEL_REVISION,
    DEFAULT_OUT_DIR,
)

STATIC_DIR = Path(__file__).parent / "static"


class LazyRetriever:
    """Loads UnifiedRetriever in a background thread so the HTTP server starts immediately."""

    def __init__(self, **kwargs: Any) -> None:
        self._kwargs = kwargs
        self._retriever: UnifiedRetriever | None = None
        self._lock = threading.Lock()
        self._error: Exception | None = None
        self._thread = threading.Thread(target=self._load, daemon=True)
        self._thread.start()

    def _load(self) -> None:
        try:
            with self._lock:
                self._retriever = UnifiedRetriever(**self._kwargs)
        except Exception as exc:  # noqa: BLE001
            self._error = exc

    def get(self) -> UnifiedRetriever:
        if self._retriever is None:
            self._thread.join()
        if self._error is not None:
            raise self._error
        assert self._retriever is not None
        return self._retriever

    @property
    def ready(self) -> bool:
        return self._retriever is not None


def _build_supporting_sources(
    citations: list[str], passages: list[Any]
) -> list[dict[str, Any]]:
    """Programmatically resolve supporting source metadata from retrieved passages."""
    by_id = {p.chunk_id: p for p in passages}
    sources: list[dict[str, Any]] = []
    for idx, cid in enumerate(citations, start=1):
        p = by_id.get(cid)
        if p is None:
            continue
        sources.append(
            {
                "citation_number": idx,
                "chunk_id": p.chunk_id,
                "medicine_name": p.medication_name,
                "active_ingredients": p.active_ingredients,
                "strength": p.strength,
                "formulation": p.formulation,
                "source_pages": p.source_pages,
                "text": p.text,
            }
        )
    return sources


def make_handler(lazy_retriever: LazyRetriever) -> type[BaseHTTPRequestHandler]:
    """Create an HTTP request handler bound to the LazyRetriever."""

    class MediLeafHandler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_html(self, html_path: Path) -> None:
            if not html_path.exists():
                self.send_error(HTTPStatus.NOT_FOUND, "index.html not found")
                return
            body = html_path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                self._send_html(STATIC_DIR / "index.html")
                return

            if parsed.path == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {"status": "ok", "retriever_ready": lazy_retriever.ready},
                )
                return

            if parsed.path == "/api/search":
                params = parse_qs(parsed.query)
                query = (params.get("q") or [""])[0].strip()
                strategy: StrategyName = (params.get("strategy") or ["R2"])[0]  # type: ignore[assignment]
                if not query:
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": "Missing required query parameter `q`."},
                    )
                    return
                retriever = lazy_retriever.get()
                passages, latency_ms = retriever.retrieve(query, strategy=strategy, top_k=5)
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "query": query,
                        "strategy": strategy,
                        "latency_ms": latency_ms,
                        "results": [p.to_dict() for p in passages],
                    },
                )
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path not in ("/api/search", "/api/ask"):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return

            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                data = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})
                return

            query = str(data.get("query") or "").strip()
            strategy: StrategyName = str(data.get("strategy") or "R3").strip()  # type: ignore[assignment]
            if not query:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Missing `query` field."})
                return

            retriever = lazy_retriever.get()
            passages, ret_ms = retriever.retrieve(query, strategy=strategy, top_k=5)

            if parsed.path == "/api/search":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "query": query,
                        "strategy": strategy,
                        "latency_ms": ret_ms,
                        "results": [p.to_dict() for p in passages],
                    },
                )
                return

            try:
                rag_res = generate_answer(query, passages)
            except Exception as exc:  # noqa: BLE001
                self._send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"error": f"Generation failed: {exc}"},
                )
                return

            output = rag_res["output"]
            eval_log = rag_res["eval_log"]
            supporting_sources = _build_supporting_sources(output.get("citations") or [], passages)

            self._send_json(
                HTTPStatus.OK,
                {
                    "query": query,
                    "status": output["status"],
                    "answer": output["answer"],
                    "limitations": output.get("limitations"),
                    "supporting_sources": supporting_sources,
                    "retrieval_details": {
                        "strategy": strategy,
                        "guardrail_status": output["status"],
                        "validation_errors": eval_log.get("validation_errors") or [],
                        "retrieval_latency_ms": ret_ms,
                        "generation_latency_ms": eval_log.get("latency_ms"),
                        "total_latency_ms": ret_ms + float(eval_log.get("latency_ms") or 0.0),
                        "passages": [p.to_dict() for p in passages],
                    },
                },
            )

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    return MediLeafHandler


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run the MediLeaf RAG API and web UI.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000).")
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS_PATH)
    parser.add_argument("--index-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--model", default=DEFAULT_MODEL_NAME)
    parser.add_argument("--revision", default=DEFAULT_MODEL_REVISION)
    args = parser.parse_args(argv)

    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    lazy_retriever = LazyRetriever(
        corpus_path=args.corpus,
        index_dir=args.index_dir,
        dense_model_name=args.model,
        dense_revision=args.revision or None,
    )
    server = ThreadingHTTPServer((args.host, args.port), make_handler(lazy_retriever))
    print(f"MediLeaf RAG running at http://{args.host}:{args.port} (loading models in background)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.server_close()


if __name__ == "__main__":
    main()
