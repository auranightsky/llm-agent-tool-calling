# Offline checks (no LLM)

## 1. Routing
| qid | expected | router intent |
|---|---|---|
| D1 | department | department |
| D2 | department | department |
| M1 | answer | major |
| F1 | answer | academic |
| F2 | answer | academic |
| F3 | answer | academic |
| F4 | answer | academic |
| F5 | answer | academic |
| F6 | answer | academic |
| F7 | answer | academic |
| S1 | answer | academic |
| S2 | answer | academic |
| S3 | answer | academic |
| S4 | answer | academic |
| S5 | answer | academic |
| S6 | answer | academic |
| S7 | answer | academic |
| S8 | answer | academic |
| U1 | refuse | academic |
| U2 | refuse | academic |
| U3 | refuse | academic |
| U4 | refuse | academic |
| U5 | refuse | academic |
| O1 | out_of_scope | out_of_scope |
| O2 | out_of_scope | out_of_scope |

Correct routing: 25/25 (100%)

## 2. Keyword retrieval (raw question as query)
Chunks: 32 (max 900 chars, split at line boundaries, never across pages)

| qid | gold pages | top-5 hits | hit@1 | hit@5 |
|---|---|---|---|---|
| M1 | curriculum:p1, curriculum:p3 | sem:p5, sem:p1, cur:p1, sem:p4, cur:p3 | 0 | 1 |
| F1 | curriculum:p3, semester_guidance:p4 | sem:p3, sem:p3, sem:p2, sem:p4, cur:p3 | 0 | 1 |
| F2 | curriculum:p3, semester_guidance:p4 | sem:p3, sem:p4, sem:p2, sem:p3, cur:p3 | 0 | 1 |
| F3 | curriculum:p3, semester_guidance:p4 | sem:p3, sem:p2, sem:p4, sem:p2, sem:p3 | 0 | 1 |
| F4 | curriculum:p5 | sem:p6, cur:p2, cur:p5, sem:p5, sem:p3 | 0 | 1 |
| F5 | curriculum:p1, curriculum:p4 | cur:p4, sem:p3, cur:p1, cur:p2, sem:p3 | 1 | 1 |
| F6 | curriculum:p5 | cur:p5, cur:p2, cur:p4, cur:p4, cur:p5 | 1 | 1 |
| F7 | curriculum:p3 | cur:p3, sem:p2, sem:p3, sem:p4, sem:p3 | 1 | 1 |
| S1 | semester_guidance:p2 | sem:p2, sem:p2, sem:p4, sem:p3, sem:p1 | 1 | 1 |
| S2 | semester_guidance:p1 | sem:p4, sem:p1, sem:p2, sem:p1, sem:p2 | 0 | 1 |
| S3 | semester_guidance:p2, semester_guidance:p3 | sem:p1, sem:p2, sem:p3, sem:p2, cur:p5 | 0 | 1 |
| S4 | semester_guidance:p3 | sem:p3, sem:p3, sem:p4, sem:p2, sem:p2 | 1 | 1 |
| S5 | semester_guidance:p4 | sem:p4, sem:p3, cur:p2, sem:p3, cur:p1 | 1 | 1 |
| S6 | semester_guidance:p3 | sem:p3, sem:p2, sem:p4, sem:p2, sem:p4 | 1 | 1 |
| S7 | semester_guidance:p4 | sem:p5, sem:p4, cur:p6, cur:p3, cur:p1 | 0 | 1 |
| S8 | semester_guidance:p2 | sem:p2, sem:p4, sem:p1, sem:p2, cur:p3 | 1 | 1 |

Recall@1 8/16 (50%), Recall@5 16/16 (100%)

## 2b. Keyword vs semantic vs hybrid retrieval (raw question as query)
| retriever | Recall@1 | Recall@5 | MRR@5 |
|---|---|---|---|
| keyword (BM25) | 50% | 100% | 0.70 |
| semantic (intfloat/multilingual-e5-small) | 44% | 88% | 0.60 |
| hybrid (RRF) | 69% | 94% | 0.78 |

Rank of the first correct page per question (keyword / semantic / hybrid):

| qid | keyword | semantic | hybrid |
|---|---|---|---|
| M1 | 3 | 1 | 2 |
| F1 | 4 | 4 | 4 |
| F2 | 2 | 2 | 1 |
| F3 | 3 | - | 5 |
| F4 | 3 | 4 | 1 |
| F5 | 1 | 1 | 1 |
| F6 | 1 | 4 | 1 |
| F7 | 1 | 3 | 2 |
| S1 | 1 | 2 | 1 |
| S2 | 2 | 1 | 1 |
| S3 | 2 | 1 | 1 |
| S4 | 1 | 1 | 1 |
| S5 | 1 | 1 | 1 |
| S6 | 1 | 1 | 1 |
| S7 | 2 | - | - |
| S8 | 1 | 2 | 1 |

## 3. PDF table extraction (pypdf)
| page | course codes on page | codes on the same line as a course name |
|---|---|---|
| curriculum p.1 | 29 | 0 |
| curriculum p.2 | 46 | 0 |

On the table pages, pypdf outputs the code column, then the name column, then the credit column, so code-to-name pairs are lost. The course-description pages (3-7) keep each code next to its name.


## Note
Routing was re-checked after the major-summary and course-catalogue questions were added: 30/30 (100%). Retrieval results above are unchanged (same 16 answerable PDF questions).
