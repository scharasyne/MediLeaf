# MediLeaf Pregnancy & Pediatric Safety Benchmark — Annotation Guidelines

## 1. Methodological Basis
- **Passage-level QA grounding:** Adapted from *FDARxBench* (passage-grounded questions, explicit clinical qualifications, zero unsupported extrapolation).
- **Bias & leakage mitigation:** Adapted from *RagPharma* (natural paraphrasing, avoiding registration-ID giveaways, medication-family split separation).
- **Relevance annotation:** Adapted from *Neural Reranking for UK Statutory Retrieval* (graded relevance `3/2/1/0`, explicit unjudged vs. irrelevant distinction, mandatory vs. alternative evidence roles).

## 2. Scope & Target Populations
- **Pregnancy:** Contraindications, trimester-specific restrictions, fetal/reproductive risks, conditional use, and pregnancy administration precautions.
- **Pediatric:** Age restrictions, weight-dependent dosing (`mg/kg`, `<= 30 kg`), pediatric contraindications, and pediatric adverse effects.
- **Lactation:** Treated as a separate category and excluded from pregnancy/pediatric question counts unless explicitly scoped.

## 3. Question Types
1. **`single_passage`:** One passage in the target leaflet provides complete, sufficient evidence.
2. **`multi_passage`:** Two or more distinct passages are **genuinely mandatory** to answer all parts of the question completely. Neither passage alone suffices.
3. **`unanswerable`:** Verified across the **entire** target leaflet that no passage provides sufficient evidence for the asked condition. Missing information must never be interpreted as medication safety.

## 4. Graded Relevance Scale (`qrels_*.tsv`)
- **`3` — Direct evidence:** Directly answers all or part of the question (including interchangeable sibling-leaflet passages).
- **`2` — Supporting evidence:** Provides meaningful conditions, qualifications, or clinical rationale.
- **`1` — Contextually related:** Mentions the topic/product but is insufficient to establish the answer.
- **`0` — Judged irrelevant:** Inspected in the candidate pool (BM25 top-15 + all target-leaflet chunks) and confirmed not relevant.
- **Unjudged:** Absent from `qrels_*.tsv`; must not be conflated with `0`.

## 5. Evidence Roles (`evidence.jsonl`)
- **`mandatory`:** Required passage(s) without which the reference answer is incomplete.
- **`supporting`:** Complementary passage providing clinical context or secondary conditions.
- **`alternative`:** Interchangeable passage from a near-duplicate sibling registration (`TF-IDF >= 0.85`) that provides equivalent evidence.

## 6. Expert Review Protocol
All AI-assisted draft annotations carry `review_status = "draft_pending_pharmacist_review"`. Independent pharmacist reviewers must verify:
1. Clinical accuracy and completeness of `reference_answer` against the source PDF.
2. Mandatory vs. alternative evidence completeness across all sections of the leaflet.
3. Confirmation of `unanswerable` status against the full source PDF (including OCR pages).
