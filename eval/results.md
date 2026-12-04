# Evaluation results

LLM: **none (extractive answers)** · Embeddings: **hashing-1024** · 35 questions

| Metric | Value |
|---|---|
| Expected page in top 5 retrieved passages | **32/32 (100%)** |
| Answer cites the expected page | **32/32 (100%)** |
| "Not found" when the documents have no answer | 2/2 |
| Restricted document never retrieved or cited | 1/1 |
| Average time per answer | 3 ms |

| # | Category | Question | Expected | Top 5 hit | Cited |
|---|---|---|---|---|---|
| 1 | contract | Within how many days must the Employer hand over 80 per cent of the site? | GCC p.2 | ✅ | ✅ |
| 2 | contract | How soon must an oral instruction from the Engineer be confirmed in writing? | GCC p.3 | ✅ | ✅ |
| 3 | contract | When must the Contractor submit the Quality Assurance Plan? | GCC p.4 | ✅ | ✅ |
| 4 | contract | How long is the Defects Liability Period? | GCC p.7 | ✅ | ✅ |
| 5 | clause (variant A) | What does clause 13.3 say? | GCC p.8 | ✅ | ✅ |
| 6 | contract | What advance payment is the Contractor entitled to and against what guarantee? | GCC p.9 | ✅ | ✅ |
| 7 | contract | After how many days of non-payment can the Contractor suspend work? | GCC p.10 | ✅ | ✅ |
| 8 | contract | For how much must the Works be insured? | GCC p.11 | ✅ | ✅ |
| 9 | clause (variant A) | Quote clause 20.1 on the Contractor's claims | GCC p.12 | ✅ | ✅ |
| 10 | specification | What is the maximum plasticity index allowed for embankment soil? | SPEC p.2 | ✅ | ✅ |
| 11 | specification | What soaked CBR is required for the subgrade? | SPEC p.3 | ✅ | ✅ |
| 12 | specification | What is the compacted thickness of GSB? | SPEC p.4 | ✅ | ✅ |
| 13 | specification | What is the maximum aggregate impact value for WMM aggregate? | SPEC p.6 | ✅ | ✅ |
| 14 | specification | How long must a primed surface cure before bituminous laying? | SPEC p.7 | ✅ | ✅ |
| 15 | specification | What are the allowed air voids in compacted DBM? | SPEC p.8 | ✅ | ✅ |
| 16 | specification | What is the maximum gap under a 3 m straight edge on BC? | SPEC p.9 | ✅ | ✅ |
| 17 | amended rule | What is the compaction requirement for WMM? | CIR-01 p.1 | ✅ | ✅ |
| 18 | amended rule | Within how many days must the Employer pay an Interim Payment Certificate? | CIR-02 p.1 | ✅ | ✅ |
| 19 | amended rule | What is the minimum laying temperature of DBM? | CIR-03 p.1 | ✅ | ✅ |
| 20 | amended rule | What is the maximum limit on delay damages? | CIR-04 p.1 | ✅ | ✅ |
| 21 | amended rule | What is the maximum compacted thickness of each embankment layer? | CIR-05 p.1 | ✅ | ✅ |
| 22 | table (variant B) | How often should field density be tested on WMM? | QM p.3 | ✅ | ✅ |
| 23 | table (variant B) | What is the Marshall stability test frequency for DBM? | QM p.3 | ✅ | ✅ |
| 24 | table (variant B) | What is the thickness tolerance for BC? | QM p.4 | ✅ | ✅ |
| 25 | quality manual | Within how many working days must an NCR be closed? | QM p.5 | ✅ | ✅ |
| 26 | scanned page (OCR) | Which quarry is approved for PKG-3 aggregate and what is its Los Angeles abrasion value? | SCAN-AGG p.1 | ✅ | ✅ |
| 27 | scanned page (OCR) | What are the normal working hours during the monsoon? | SCAN-MONSOON p.1 | ✅ | ✅ |
| 28 | package minutes | Is fly ash permitted in the embankment between Km 22+000 and Km 25+500? | MOM-07 p.1 | ✅ | ✅ |
| 29 | package minutes | By when will the 11 kV line at Km 6+400 be shifted? | MOM-02 p.1 | ✅ | ✅ |
| 30 | package minutes | Where will the temporary diversion be built before the monsoon in PKG-3? | MOM-08 p.1 | ✅ | ✅ |
| 31 | conflict (variant D) | How many traffic marshals are needed at night work sites? | MOM-05 p.1 | ✅ | ✅ |
| 32 | plans | How many saplings must be planted for every tree felled? | EMP p.1 | ✅ | ✅ |
| 33 | access control (restricted) | Is fly ash permitted in the embankment between Km 22+000 and Km 25+500 from Tandwa? | (no answer / restricted) | – | ✅ |
| 34 | no answer | What is the warranty period for street lights? | (no answer / restricted) | – | ✅ |
| 35 | no answer | Who is the chief minister of the state? | (no answer / restricted) | – | ✅ |
