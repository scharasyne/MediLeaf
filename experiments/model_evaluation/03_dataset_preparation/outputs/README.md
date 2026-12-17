# Revised draft benchmark

- 50 queries: 15 development, 35 test. Original IDs and splits retained.
- 55 retained passage judgments; 7 cross-leaflet alternative judgments removed from this product-specific draft. These are unjudged, not explicitly irrelevant.
- 51 exact subspans; 4 full-chunk annotations. Offsets validated against unchanged extracted text, not original PDFs.
- 16 source-review flags; all 50 are pending pharmacist review and evaluation_eligible=false.
- No original PDF verification was possible from supplied files. Six unanswerable labels are provisional: the available extracted text is not proof that the original leaflet lacks information. Q005 has partial evidence of the age range, but no complete answer; empty qrels for refusal cases.
- Query text is the retrieval input. Target leaflet/product metadata is for annotation and optional explicit user-selected product context, not an oracle filter. If an unbranded product is ambiguous, define a user-visible product selection or ask for clarification; keep evaluation scope consistent.
- IR: qrels (TREC four columns: query_id, 0, chunk_id, relevance), gold_chunk_ids and required_chunk_ids. RAG: reference_answer and supporting evidence. Relevance judgments are provisional and not exhaustive across the corpus. Grade 2 supporting evidence is not necessarily mandatory.
- Keep reference answers, gold IDs, qrels and source review notes outside the retrieval index. Use the original chunks(1).jsonl unchanged.
- Q034 is now multi-passage because both the contraindication and consultation warning are needed. Q044 changes from an incorrect gastric-lavage threshold to overdose response; Q042 uses a non-boundary age but remains flagged. Q027 restores condition-specific scope. Q031 focuses on age boundaries instead of adding unsolicited dosage. Some other answers now include material qualifications.
- Evidence offsets are in the existing normalized document text coordinate system. Some complex or corrupted passages are intentionally retained in full. The draft should not be used for final metrics until adjudicated.

## Removed alternative mappings
- Q013 / PIL-c53394c85b9bf35a__c0003: Different leaflet; query explicitly scoped to target product/formulation.
- Q013 / PIL-c53394c85b9bf35a__c0006: Different leaflet; query explicitly scoped to target product/formulation.
- Q032 / PIL-e05ffd2277bfad81__c0009: Different leaflet; query explicitly scoped to target product/formulation.
- Q036 / PIL-acfa9efca392a425__c0004: Different leaflet; query explicitly scoped to target product/formulation.
- Q037 / PIL-6d33ed11de271a7d__c0005: Different leaflet; query explicitly scoped to target product/formulation.
- Q038 / PIL-897a67812ba850fc__c0003: Different leaflet; query explicitly scoped to target product/formulation.
- Q045 / PIL-47cfd417277cbdf8__c0003: Different leaflet; query explicitly scoped to target product/formulation.

## Source-review flags
- Q009: Interleaved source text; confirm pregnancy guidance against PDF.
- Q011: Capsule metadata vs syrup wording; possible OCR error in pregnancy paragraph.
- Q013: Dosing passage includes disordered formulation text; verify original.
- Q017: Total dose interval not explicit; verify original.
- Q018: Overlapping age boundaries in leaflet.
- Q019: Ambiguous physician-advice sentence.
- Q022: Contradictory or corrupted overlapping pediatric dosage rows.
- Q024: OCR corruption in contraindications.
- Q026: OCR corruption in both passages.
- Q027: Multi-column reading-order error.
- Q031: Exactly age 12 not explicitly covered.
- Q042: Source says SYMERIL, differs from Diaflu metadata; overlapping dosing ages.
- Q043: Interleaved stray wording in warning list.
- Q048: OCR corruption in pregnancy warning.
- Q049: OCR corruption in contraindications.
- Q050: Multi-column interleaving in dosage section.
