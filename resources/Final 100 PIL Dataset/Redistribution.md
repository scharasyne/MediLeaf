# Step 3 redistribution

Frozen on December 15, 2026. The final dataset contains **100 distinct FDA-listed patient information leaflets across 10 medicine groups**.

## Reserve substitutions

Bisacodyl and aluminum hydroxide tied for the lowest availability at five PILs each. Carbocisteine and loratadine were the two reserves with more than 10 eligible PILs. The table pairs the two reserves with the original group slots they fill.

| Original group | Original PILs available | Reserve used | Reserve PILs available | Reserve PILs in final dataset |
|---|---:|---|---:|---:|
| Bisacodyl | 5 | Loratadine | 13 | 11 |
| Aluminum hydroxide | 5 | Carbocisteine | 17 | 11 |

The reserve groups left out were **oral rehydration salts, calcium carbonate, and sodium alginate**.

## Redistribution

The implementation guide on page 4 describes replacement and redistribution as alternative ways to handle a group with fewer than 10 eligible PILs. For this dataset, the approved sequence was to make the two swaps first and then redistribute the remaining unused slots.

After the swaps, loperamide supplied **8** PILs and left **2** slots open, dextromethorphan supplied **7** and left **3** open, and clotrimazole supplied **8** and left **2** open. The other seven groups each filled 10 slots. The initial allocation was **93 PILs**.

The seven open slots went one each to paracetamol, phenylephrine, ibuprofen, cetirizine, ambroxol, carbocisteine, and loratadine. Each of those groups finished at **11 PILs**.

| Medicine group | Available PILs | Initial allocation | Slots left open | Extra slots received | Final PILs |
|---|---:|---:|---:|---:|---:|
| Paracetamol | 27 | 10 | 0 | 1 | 11 |
| Phenylephrine | 14 | 10 | 0 | 1 | 11 |
| Loratadine | 13 | 10 | 0 | 1 | 11 |
| Loperamide | 8 | 8 | 2 | 0 | 8 |
| Carbocisteine | 17 | 10 | 0 | 1 | 11 |
| Ibuprofen | 11 | 10 | 0 | 1 | 11 |
| Cetirizine | 18 | 10 | 0 | 1 | 11 |
| Ambroxol | 11 | 10 | 0 | 1 | 11 |
| Dextromethorphan | 7 | 7 | 3 | 0 | 7 |
| Clotrimazole | 8 | 8 | 2 | 0 | 8 |
| **Total for allocation** |  | **93** | **7** | **7** | **100** |

## Selection record

The input was the [FDA PIL ingredient assessment](../Archive/FDA%20PILs/Step%203%20All%20Medicines/Open%20Step%203%20All%20Medicines.html). Combination leaflets could qualify in each matching group. For the final dataset, a shared leaflet fills **one slot in one group**. Its FDA registration mappings and source links are recorded in the manifest. A reproducible seed of **42** ordered candidates across composition, strength, and dosage form; shared leaflets were reassigned as needed to meet the approved counts.

The [manifest](Manifest.csv) has one row per FDA product mapping. Count unique **leaflet_id** values for the number of documents. The [corpus snapshot](Corpus%20Snapshot.json) records the 100 selected file paths, SHA-256 hashes, group assignments, and FDA source links.

The selected dataset PDFs are in [PDFs](PDFs/), organized by assigned medicine. The manifest links to the exact FDA originals in the [archive](../Archive/README.md).

The [research manifest and extraction notes](Steps%203%20and%204.md) cover the candidate decisions, page-aware text, and review findings.
