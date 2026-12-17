"""Context construction for evidence-grounded RAG generation."""

from __future__ import annotations

from dataclasses import dataclass

from medileaf.rag.retrieval import RetrievedPassage


@dataclass
class BuiltContext:
    text: str
    included_chunk_ids: list[str]
    omitted_chunk_ids: list[str]


def build_context(
    passages: list[RetrievedPassage],
    max_context_chars: int = 16000,
) -> BuiltContext:
    """Format retrieved passages with explicit boundaries and metadata."""
    blocks: list[str] = []
    included: list[str] = []
    omitted: list[str] = []
    total_chars = 0

    for p in passages:
        pages = ", ".join(str(x) for x in p.source_pages) if p.source_pages else "N/A"
        block = (
            f'<passage chunk_id="{p.chunk_id}" leaflet_id="{p.leaflet_id or "N/A"}" '
            f'product_id="{p.product_id or "N/A"}" rank="{p.retrieval_rank}">\n'
            f"Medication: {p.medication_name}\n"
            f"Active Ingredients: {', '.join(p.active_ingredients) or 'N/A'}\n"
            f"Strength: {', '.join(p.strength) or 'N/A'}\n"
            f"Formulation: {', '.join(p.formulation) or 'N/A'}\n"
            f"Section: {p.section_heading or 'N/A'} | Pages: {pages}\n"
            f"Text:\n{p.text}\n"
            f"</passage>"
        )
        if total_chars + len(block) > max_context_chars and included:
            omitted.append(p.chunk_id)
            continue
        blocks.append(block)
        included.append(p.chunk_id)
        total_chars += len(block) + 2

    wrapped = "<retrieved_evidence>\n" + "\n\n".join(blocks) + "\n</retrieved_evidence>"
    return BuiltContext(text=wrapped, included_chunk_ids=included, omitted_chunk_ids=omitted)
