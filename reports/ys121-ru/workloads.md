# Grading workload audit

Text length is the mean whitespace word count per answer, including blanks. Image length is the total number of response pages. Hits count byte-identical answer strings after CSV or JSON decoding within one question and roster. Similarity is mean pairwise Jaccard overlap of case-folded word sets within questions, excluding blank answers and empty unions. Scans have no transcription-based estimates.

| Task | Case | Split | Answers | Length | Repeat hits | Similarity |
|---|---|---|---:|---:|---:|---:|
| MCQ | 001 | Development | 1100 | 1.0 words | 974 | 0.475 |
| MCQ | 002 | Development | 32 | 2.2 words | 5 | 0.210 |
| MCQ | 003 | Development | 40 | 1.6 words | 11 | 0.272 |
| MCQ | 004 | Development | 48 | 2.1 words | 10 | 0.172 |
| MCQ | 005 | Evaluation | 160 | 1.6 words | 83 | 0.202 |
| Open response | 001 | Development | 5 | 34.6 words | 0 | 0.087 |
| Open response | 002 | Development | 10 | 124.2 words | 0 | 0.274 |
| Open response | 003 | Development | 10 | 64.1 words | 0 | 0.215 |
| Open response | 004 | Evaluation | 15 | 162.9 words | 0 | 0.263 |
| Open response | 005 | Evaluation | 20 | 67.4 words | 1 | 0.335 |
| Algebra II | 001 | Development | 3 | 3 pages | — | — |
| Algebra II | 002 | Development | 4 | 4 pages | — | — |
| Algebra II | 003 | Development | 4 | 4 pages | — | — |
| Algebra II | 004 | Development | 3 | 6 pages | — | — |
| Algebra II | 005 | Evaluation | 5 | 5 pages | — | — |
| ELA | 001 | Development | 5 | 7 pages | — | — |
| ELA | 002 | Development | 3 | 6 pages | — | — |
| ELA | 003 | Development | 3 | 4 pages | — | — |
| ELA | 004 | Development | 5 | 9 pages | — | — |
| ELA | 005 | Evaluation | 10 | 16 pages | — | — |
| Algebra + text | 001 | Development | 3 | 20.3 words | — | — |
| Algebra + text | 002 | Development | 4 | 66.2 words | — | — |
| Algebra + text | 003 | Development | 4 | 79.8 words | — | — |
| Algebra + text | 004 | Development | 3 | 49.0 words | — | — |
| Algebra + text | 005 | Evaluation | 5 | 97.0 words | — | — |
| ELA text | 001 | Development | 5 | 220.8 words | — | — |
| ELA text | 002 | Development | 3 | 387.7 words | — | — |
| ELA text | 003 | Development | 3 | 305.7 words | — | — |
| ELA text | 004 | Development | 5 | 423.4 words | — | — |
| ELA text | 005 | Evaluation | 10 | 325.5 words | — | — |

## Pi baseline on DeepSeek V4.1 Flash through Nebius

Each packet must pass every check to count as correct. Individual marks exclude totals and histograms. Signed error is predicted minus reference grade. All errors are in raw points. Within one is uninformative for binary MCQ marks. Times are median seconds per run. Costs are summed over trials.

| Task | Case | Packets | Marks | Exact % | Within one % | MAE | Bias | Seconds | USD |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MCQ | 001 | 3/3 | 3300/3300 | 100.0 | 100.0 | 0.000 | +0.000 | 32.7 | 0.056 |
| MCQ | 002 | 1/3 | 93/96 | 96.9 | 100.0 | 0.031 | +0.031 | 57.4 | 0.065 |
| MCQ | 003 | 3/3 | 120/120 | 100.0 | 100.0 | 0.000 | +0.000 | 11.1 | 0.022 |
| MCQ | 004 | 3/3 | 144/144 | 100.0 | 100.0 | 0.000 | +0.000 | 7.8 | 0.015 |
| MCQ | 005 | 3/3 | 480/480 | 100.0 | 100.0 | 0.000 | +0.000 | 12.8 | 0.025 |
| **MCQ** | All | 13/15 | 4137/4140 | 99.9 | 100.0 | 0.001 | +0.001 | 13.8 | 0.182 |
| Open response | 001 | 0/3 | 25/75 | 33.3 | 88.0 | 0.787 | -0.040 | 27.5 | 0.032 |
| Open response | 002 | 0/3 | 67/150 | 44.7 | 90.7 | 0.647 | +0.313 | 25.9 | 0.049 |
| Open response | 003 | 0/3 | 16/150 | 10.7 | 72.0 | 1.193 | +0.993 | 20.3 | 0.037 |
| Open response | 004 | 0/3 | 90/225 | 40.0 | 93.3 | 0.667 | +0.062 | 51.5 | 0.090 |
| Open response | 005 | 0/3 | 54/300 | 18.0 | 75.7 | 1.070 | +0.617 | 42.5 | 0.072 |
| **Open response** | All | 0/15 | 252/900 | 28.0 | 83.0 | 0.896 | +0.436 | 33.4 | 0.281 |
| Algebra II | 001 | 2/3 | 8/9 | 88.9 | 100.0 | 0.111 | +0.111 | 53.4 | 0.063 |
| Algebra II | 002 | 0/3 | 9/12 | 75.0 | 100.0 | 0.250 | +0.250 | 100.1 | 0.111 |
| Algebra II | 003 | 0/5 | 7/12 | 58.3 | 83.3 | 0.583 | +0.583 | 163.9 | 0.191 |
| Algebra II | 004 | 2/3 | 8/9 | 88.9 | 100.0 | 0.111 | +0.111 | 220.9 | 0.128 |
| Algebra II | 005 | 0/3 | 6/15 | 40.0 | 100.0 | 0.600 | +0.600 | 156.4 | 0.152 |
| **Algebra II** | All | 4/17 | 38/57 | 66.7 | 96.5 | 0.368 | +0.368 | 141.8 | 0.645 |
| ELA | 001 | 0/3 | 11/15 | 73.3 | 100.0 | 0.267 | -0.267 | 37.5 | 0.059 |
| ELA | 002 | 1/3 | 7/9 | 77.8 | 100.0 | 0.222 | -0.222 | 23.6 | 0.051 |
| ELA | 003 | 2/3 | 9/9 | 100.0 | 100.0 | 0.000 | +0.000 | 20.1 | 0.051 |
| ELA | 004 | 0/3 | 9/15 | 60.0 | 100.0 | 0.400 | +0.000 | 29.7 | 0.064 |
| ELA | 005 | 0/3 | 16/30 | 53.3 | 100.0 | 0.467 | -0.400 | 51.2 | 0.089 |
| **ELA** | All | 3/15 | 52/78 | 66.7 | 100.0 | 0.333 | -0.231 | 32.6 | 0.314 |
| Algebra + text | 001 | 3/3 | 9/9 | 100.0 | 100.0 | 0.000 | +0.000 | 86.1 | 0.076 |
| Algebra + text | 002 | 0/3 | 9/12 | 75.0 | 100.0 | 0.250 | +0.250 | 47.5 | 0.086 |
| Algebra + text | 003 | 0/3 | 6/12 | 50.0 | 100.0 | 0.500 | +0.500 | 111.9 | 0.124 |
| Algebra + text | 004 | 3/3 | 9/9 | 100.0 | 100.0 | 0.000 | +0.000 | 90.8 | 0.115 |
| Algebra + text | 005 | 0/3 | 6/15 | 40.0 | 100.0 | 0.600 | +0.600 | 71.2 | 0.111 |
| **Algebra + text** | All | 6/15 | 39/57 | 68.4 | 100.0 | 0.316 | +0.316 | 87.9 | 0.512 |
| ELA text | 001 | 0/3 | 11/15 | 73.3 | 100.0 | 0.267 | -0.267 | 16.0 | 0.038 |
| ELA text | 002 | 0/3 | 5/9 | 55.6 | 100.0 | 0.444 | -0.444 | 14.7 | 0.047 |
| ELA text | 003 | 3/3 | 9/9 | 100.0 | 100.0 | 0.000 | +0.000 | 12.7 | 0.039 |
| ELA text | 004 | 0/3 | 9/15 | 60.0 | 100.0 | 0.400 | -0.267 | 22.4 | 0.055 |
| ELA text | 005 | 0/3 | 27/30 | 90.0 | 100.0 | 0.100 | -0.033 | 34.4 | 0.058 |
| **ELA text** | All | 3/15 | 61/78 | 78.2 | 100.0 | 0.218 | -0.167 | 21.0 | 0.237 |

Total provider cost for 92 runs was $2.1724.

## Interrupted attempts

These count against packet success, time and cost. Grade metrics and repeatability use the first three completed trials per case, including incorrect predictions.

- Algebra II 003 · 20261211T215236410658 · POST /api/v1/chat/completions failed in the proxy: ConnectionResetError: [Errno 54] Connection reset by peer · $0.0151
- Algebra II 003 · 20261211T215246977830 · RunnerError: Request timed out.: This operation was aborted (20) · $0.0130

## Mean usage per run

| Task | Model calls | Tool calls | Uncached input tokens | Output tokens |
|---|---:|---:|---:|---:|
| MCQ | 8.8 | 9.5 | 8,944 | 7,514 |
| Open response | 8.2 | 8.1 | 11,029 | 12,510 |
| Algebra II | 26.8 | 36.1 | 24,044 | 22,848 |
| ELA | 9.5 | 12.7 | 40,757 | 6,790 |
| Algebra + text | 21.7 | 29.7 | 19,988 | 21,356 |
| ELA text | 5.7 | 6.7 | 29,691 | 5,587 |

## Individual mark agreement by split

| Task | Development | Evaluation |
|---|---:|---:|
| MCQ | 3657/3660 | 480/480 |
| Open response | 108/375 | 144/525 |
| Algebra II | 32/42 | 6/15 |
| ELA | 36/48 | 16/30 |
| Algebra + text | 33/42 | 6/15 |
| ELA text | 34/48 | 27/30 |

## Repeatability

The same individual mark must agree across all three trials to count as stable. Stability includes consistently wrong grades.

| Task | Stable marks | Always correct |
|---|---:|---:|
| MCQ | 1378/1380 | 1378/1380 |
| Open response | 233/300 | 61/300 |
| Algebra II | 15/19 | 11/19 |
| ELA | 19/26 | 14/26 |
| Algebra + text | 19/19 | 13/19 |
| ELA text | 19/26 | 16/26 |

## Matched Regents papers

For each paper compare the sum of absolute errors over three trials. ELA text replaces the student scans. Algebra text supplements them. Preparation time is excluded. Neither transcription is an independently certified reading.

| Task | Lower error with text | Same | Higher error with text |
|---|---:|---:|---:|
| ELA | 8 | 14 | 4 |
| Algebra II | 3 | 15 | 1 |

### Human comparison for open responses

All five evaluators agreed on 21 of 300 criteria. Each evaluator matched the other four evaluators’ rounded mean in 47.6% of comparisons (pooled MAE 0.64, half points rounded up). The model target includes all five evaluators.

## First-grade cache replay

Within each run, reuse the first predicted mark or five-score vector for an identical answer on the same question. A changed prediction may improve or worsen accuracy. The baseline already saw the entire packet, so these counts measure potential reuse only.

| Task | Answers | Hits | Changed predictions | Correct after reuse |
|---|---:|---:|---:|---:|
| MCQ | 4140 | 3249 | 0 | 4137 |
| Open response | 180 | 3 | 0 | 0 |
