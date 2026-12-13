# Where can grading algorithms save time and tokens?

Start with **exam digitization**. Compare exact page indexing with a Bloom filter per page before spending money on model runs. Use Algebra II and ELA to test whether selecting document context helps on scans. Keep logical grading as a demonstrated tool-use improvement and noisy MCQ as a controlled scaling experiment. These are research priorities. The course selection in [report.yaml](report.yaml) stays unchanged.

## Ten workloads ranked for the next experiments

Run `uv run reports/cf57/audit.py` from the project root with local outputs. The table uses DeepSeek V4.1 Flash 1017 on Pi except for the Codex digitization pilot. Tokens, tool calls and dollars are means per attempt. Input includes cached tokens. Time is median wall time. Passes require the entire case to pass. The ranking weighs measurable expense, fit to the algorithm and availability of controls.

| Rank | Workload | Passes | Input | Uncached | Output | Tools | Seconds | USD |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Digitization (Codex) | 10/10 | 143,498 | 15,088 | 7,312 | 10.2 | 20.8 | .01407 |
| 2 | Algebra II | 4/17 | 579,143 | 24,044 | 22,848 | 36.1 | 141.8 | .03796 |
| 3 | ELA (historical) | 3/15 | 137,466 | 40,757 | 6,790 | 12.7 | 32.6 | .02096 |
| 4 | Logical expressions | 28/30 | 64,565 | 6,155 | 8,513 | 9.8 | 22.1 | .01241 |
| 5 | Noisy MCQ | 13/15 | 81,478 | 8,944 | 7,514 | 9.5 | 13.8 | .01214 |
| 6 | Open response | 0/15 | 82,265 | 11,029 | 12,510 | 8.1 | 33.4 | .01875 |
| 7 | Transcription | 26/30 | 27,014 | 5,971 | 3,115 | 5.7 | 9.4 | .00566 |
| 8 | Keyword rubric | 29/30 | 11,645 | 3,974 | 2,065 | 3.9 | 6.3 | .00372 |
| 9 | Multiple select | 30/30 | 13,261 | 5,786 | 2,040 | 5.3 | 6.7 | .00423 |
| 10 | Weight calibration | 30/30 | 9,577 | 5,801 | 1,382 | 4.0 | 5.1 | .00342 |

The audit takes the first three completed predictions per case and preceding errors, including two Algebra connection failures. Codex has one trial per case. Its transcription comparison is 7/10, 6,779 uncached input tokens, 5,288 output and 18.2 seconds. Different tasks cannot establish a harness effect. ELA uses archived hash `e6bbf3ca`. The current task hashes to `fb19920e`. Rerun matched baselines before claiming gains on the current files.

## What the measurements support

- **Document selection.** Digitization has sparse requests and full imports in the [pilot](digitization.md). About 89% of input was cached. Deduplicating those tokens is worth less than reducing fresh context. For scans, the matched conditions (commit `bef05f771`, `reports/ys121-ru/workloads.tex`) suggest the value of changing representation. Median Algebra time fell from 141.8 to 87.9 seconds with typed work, and ELA from 32.6 to 21.0 seconds. Preparing that text was excluded. Include preparation in a live comparison. ELA has the largest uncached input, while Algebra has the most calls and generated tokens.
- **Logical grading.** No repeated target strings among 61 answers within cases. The existing exact tool uses cached subtree truth tables and repair search. Against Pi, median time fell from 22.1 to 6.2 seconds and output from 8,513 to 1,437 tokens, with 30/30 passes. Uncached input rose slightly to 6,199. Test randomized counterexample screening only against this exact tool, with exhaustive confirmation for survivors. These small truth tables may already be faster.
- **Open response.** Only one repeat among 60 answers within questions. Using the existing 16 two-byte MinHash bands on case-folded text, 76 of 120 within-question pairs shared a band. Only two of those 76 matched on all five panel grades. Even sharing all bands gave one match in three pairs. Use similarity for ordering only. Never copy grades. The per-grade baseline from the same historical workload table is 28% despite zero complete passes.
- **Lower priorities.** Transcription rose to 30/30 with tools, but uncached input rose to 8,830. Use it as a transfer check. The keyword replay (commit `bef05f771`, `reports/ys121-ru/replay.tex`) saw no within-call normalized repeats across 144 rows. A word set took 80 microseconds per call versus 122 for Bloom screening. Multiple select repeated 14 of 123 question/selection rows and calibration repeated six of 80 score vectors. With tools, median times moved from 6.7 to 6.6 and 5.1 to 7.3 seconds respectively. Both already passed every case.

## Scaling experiment

MCQ repeated 1,083 of 1,380 question/answer pairs within cases. Case 001 supplied 974 repeats. The stress test cycles its 55 rows in order, so larger classes mostly add duplicates. It times the verifier's option-selection function offline, excluding file parsing, model calls and CSV writing. Each cache starts empty. A 256-bit Bloom filter per question uses three hash positions and confirms positives in the same exact dictionary. All selected options matched direct evaluation.

| Students | Unique pairs | Direct CPU ms | Dictionary ms | Bloom + dictionary ms |
|---:|---:|---:|---:|---:|
| 10 | 55 | 0.172 | 0.079 | 0.166 |
| 100 | 126 | 1.747 | 0.345 | 1.203 |
| 1,000 | 126 | 17.998 | 1.375 | 9.946 |

Medians of 11 local timings. Hashing costs more than the dictionary lookups it avoids here. Even removing all selection work saves only milliseconds. To affect model latency, test a single call that grades the whole file and returns a compact summary. Measure that change separately from caching.

## First experiment and stopping rule

1. On searchable PDFs, derive literal question labels from the request and compare a direct scan, exact inverted index and per-page Bloom filter with exact confirmation. Keep extraction, continuation handling and returned spans identical. Report image-only, ambiguous and full-import cases separately. Never drop a page on an uncertain label.
2. Measure index construction plus query time, peak memory, false-positive pages and omitted required spans. Vary filter size and hash seeds. If the exact index returns identical spans, both should send identical context. Only the index's CPU or memory advantage can then be attributed to Bloom filtering.
3. Advance a probabilistic variant only with zero lost required spans and a measurable time or memory advantage. Compare the winning tool against vanilla Pi on identical cases with matched model, concurrency and interleaved trial order. Report paired differences in uncached input, output and elapsed time, plus cost, cached tokens, failures and deterministic verifier passes. Count indexing and retries. Keep existing pilot cases exploratory and reserve fresh documents for confirmation.
