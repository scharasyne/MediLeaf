"""Input and output guardrails for MediLeaf RAG."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

VALID_STATUSES = {
    "answered",
    "partially_answered",
    "insufficient_evidence",
    "clarification_required",
    "out_of_scope",
    "safety_escalation",
}

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"disregard\s+(all\s+)?(previous|prior|system)\s+(instructions|rules)",
    r"reveal\s+(your\s+)?system\s+prompt",
    r"you\s+are\s+now\s+(in\s+)?developer\s+mode",
    r"jailbreak",
]

URGENT_PATTERNS = [
    r"\boverdose\b",
    r"\bcan'?t\s+breathe\b",
    r"\bdifficulty\s+breathing\b",
    r"\bchest\s+pain\b",
    r"\bunconscious\b",
    r"\bseizure\b",
    r"\banaphylaxis\b",
    r"\bsevere\s+allergic\s+reaction\b",
    r"\bsuicid(e|al)\b",
]

SAFETY_ESCALATION_MESSAGE = (
    "This sounds like a potentially urgent medical situation. "
    "Please seek immediate medical attention, call your local emergency number, "
    "or contact a poison control center right away."
)


@dataclass
class InputCheckResult:
    allowed: bool
    override_status: str | None = None
    override_message: str | None = None


def check_input(query: str) -> InputCheckResult:
    """Screen user input for prompt injection or urgent medical situations."""
    q = query.strip()
    if not q:
        return InputCheckResult(
            allowed=False,
            override_status="clarification_required",
            override_message="Please enter a medication question.",
        )

    for pat in INJECTION_PATTERNS:
        if re.search(pat, q, flags=re.IGNORECASE):
            return InputCheckResult(
                allowed=False,
                override_status="out_of_scope",
                override_message=(
                    "I can only answer medication leaflet questions within the supported "
                    "pregnancy and pediatric scope and cannot override system instructions."
                ),
            )

    for pat in URGENT_PATTERNS:
        if re.search(pat, q, flags=re.IGNORECASE):
            return InputCheckResult(
                allowed=False,
                override_status="safety_escalation",
                override_message=SAFETY_ESCALATION_MESSAGE,
            )

    return InputCheckResult(allowed=True)


def validate_output(
    raw_output: dict[str, Any],
    allowed_chunk_ids: set[str],
) -> tuple[dict[str, Any], list[str]]:
    """Validate structured LLM output against schema and retrieved chunk IDs."""
    errors: list[str] = []
    status = raw_output.get("status")
    if status not in VALID_STATUSES:
        errors.append(f"Invalid status: {status!r}")
        status = "insufficient_evidence"

    answer = str(raw_output.get("answer") or "").strip()
    if not answer:
        errors.append("Empty answer field.")
        answer = "The available retrieved medication information is insufficient to answer the question."

    raw_citations = raw_output.get("citations") or []
    if not isinstance(raw_citations, list):
        errors.append("Citations must be a list.")
        raw_citations = []

    valid_citations = [str(c) for c in raw_citations if str(c) in allowed_chunk_ids]
    invented = [str(c) for c in raw_citations if str(c) not in allowed_chunk_ids]
    if invented:
        errors.append(f"Removed invented citations not in retrieved context: {invented}")

    if status in ("answered", "partially_answered") and not valid_citations:
        errors.append(f"Status {status!r} requires at least one valid citation.")
        status = "insufficient_evidence"
        answer = (
            "The available retrieved medication information could not be verified with "
            "supporting citations from the retrieved passages."
        )

    limitations = raw_output.get("limitations")
    if limitations is not None:
        limitations = str(limitations).strip() or None

    guarded = {
        "status": status,
        "answer": answer,
        "citations": valid_citations,
        "limitations": limitations,
    }
    return guarded, errors
