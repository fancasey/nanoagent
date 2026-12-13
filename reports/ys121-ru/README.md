# Exam processing and grading

The [frozen task set](tasks.md) defines the five tasks in [report.yaml](report.yaml), their versions, evaluation cases and offline verification. All five current versions qualified as hard across the [initial pilot](tasks.md#codex-difficulty-pilot) and [revised open-response pilot](tasks.md#revised-open-response-pilot). The [current report](report.pdf) and its [reproduction instructions](experiments.md) cover this task set. The [historical report](historical-report.pdf) and notes below cover earlier experiments.

## Historical grading tools evaluation

The commands below describe the earlier checkout with its original report configuration and five-case grading packets. Do not use them to regenerate the frozen benchmark.

Run these commands from the project root with the task contribution applied. The base model is DeepSeek V4.1 Flash through Nebius. Apply the supplied patch to register Qwen through Alibaba for Task 0. Both model IDs and provider settings are fixed by the experiment.

```bash
git apply --unidiff-zero reports/ys121-ru/task0-model.patch
bash install.sh
tasks='tasks=[logical-expression-grading,keyword-rubric,transcribe-exams,multiple-select-partial-credit,rubric-weight-calibration]'
./run.sh sweep "$tasks" 'harnesses=[codex]' max_parallel=4
./run.sh sweep "$tasks" 'models=[deepseek/deepseek-v4.1-flash-1017,qwen/qwen3.5-flash-02-23]'
./run.sh sweep "$tasks" 'harnesses=[pi,grading-tools]' repeats=3
uv run --with matplotlib reports/ys121-ru/make_numbers.py
latexmk -cd -pdf reports/ys121-ru/historical-report.tex
```

The variant's folder must be tracked by Git so the runner can compute its version. Run folders are local under `outputs/`. The report script requires complete case coverage and selects current runs by task hash, harness version, and benchmark version. It uses the earliest eligible run for Task 0 and the earliest three per case for the comparison.

## Local keyword replay (section 9)

Run from the project root with the original grading-tools transcripts in outputs/. These commands make no model requests.

```bash
uv run reports/ys121-ru/replay.py
latexmk -cd -pdf reports/ys121-ru/historical-report.tex
latexmk -cd -c reports/ys121-ru/historical-report.tex
```

The script writes replay.tex from the first three current DeepSeek grading-tools runs per keyword case. It pairs calls and results by ID, takes the last successful scoring call, and reads attached rows from the original task files. The verifier receives only the formatted score lines. The experimental phrase-batches MCP server uses the literal check and exact cache. The replay supplies the original prompt directly, bypassing model transcription. The timing comparisons call the component functions locally with identical inputs. They exclude transport, file reads and verification. CPU times are medians of nine rounds of two workload passes, divided by the number of calls.

- The Bloom filters use 256 bits and three byte positions from BLAKE2b. Context selection advances six whitespace tokens at a time, overlapping by the longest phrase length minus one. The long-input stress test adds 60 copies of “preface” before and “appendix” after each answer.
- Batches contain up to three rows. Shuffle uses seed 480. MinHash takes bytewise minima over 32-byte word hashes. The first unassigned row anchors a batch with the two remaining rows sharing the most of its 16 two-byte bands, breaking ties in input order. This implementation compares all remaining signatures, so grouping can take quadratic time.
- Deltas encode matching blocks of at least eight characters as start and length in the anchor. Timing includes reconstruction checks. The dictionary spans the whole class. The duplicate stress test cycles through each roster ten times with distinct IDs. Neither stress test contributes to verifier accuracy.

## New grading workloads and Pi baseline

[Workload statistics and per-case results](workloads.md) include all four tasks, reported separately from the earlier comparison. Run from the repository root. The task directories must be tracked for hashing. The sweep sends anonymized inputs to the configured provider and incurs charges. The analysis uses local outputs only.

```bash
for task in noisy-mcq-grading semantic-open-grading regents-algebra-grading regents-ela-grading; do
  ./run.sh check task="$task"
done
./run.sh sweep 'tasks=[noisy-mcq-grading,semantic-open-grading,regents-algebra-grading,regents-ela-grading]' 'harnesses=[pi]' repeats=3 max_parallel=3
# Include the transcript conditions below before generating the tables.
uv run reports/ys121-ru/workloads.py
latexmk -cd -pdf reports/ys121-ru/historical-report.tex
latexmk -cd -c reports/ys121-ru/historical-report.tex
```

The original sessions ran a first trial and then two more, with up to five non-Algebra runs and three Algebra runs at a time. The two transcript conditions ran together afterward with up to seven concurrent runs. Latency includes provider variation and concurrency. The evaluation split is for comparison against future variants. It has already been scored by Pi.

- MCQ case 001 uses the supplied Data Science exam from [Dinesh K P (2026)](https://doi.org/10.17632/sf3kvjwknt.1) with 50 original rows and five supplied synthetic rows. Names were replaced with IDs. All 1,100 computed marks agreed with the supplied grade file after joining by name. Cases 002–005 are hand-authored rosters based on the original exam. Case 005 holds out responses only.
- Open response uses the supplied workbook `ALL 12 Ques scores 5 Evaluators 5 students.xlsx`. Each sheet contributes the prompt, model answer, five rubric dimensions and five answer texts. The verifier rounds the means of the individual rating columns in `ratings.csv`. All 300 results agreed with the supplied NLP CSV and mean-score workbook. The last two cases hold out questions. NQ012 preserves the original wording about a binary search tree even though the traversals describe a general binary tree.
- [Algebra II preparation and sources](algebra/README.md) describe the blinded scans. The prepared archive contains 278 papers. The five packets use 19.
- [NYSED ELA](https://www.nysedregents.org/hsela/) practice papers come from June and August 2025 and January 2026. Run `bash install.sh` or just `uv run reports/ys121-ru/fetch_ela.py` with curl available. Setup downloads three [official booklets](../../tasks/regents-ela-grading/ATTRIBUTION.md), checks SHA-256, caches them in `.cache/regents/YYYY-MM/ela/exam/` and supplies both task variants. Exclude local PDFs from shared archives. To regenerate practice papers, keep the three rating guides ending in `-rga.pdf`, `-rgb.pdf` and `-rgc.pdf` in the adjacent `scoring/` directory. Run `uv run reports/ys121-ru/prepare_ela.py` to reproduce the task from the original files. The script renders only rubric and practice-paper pages. It reads official ratings from separate commentary pages into a verifier-only file. The January packets are the evaluation split for both Regents tasks. The public sample papers may have been present in training data.

The analysis includes the first three completed predictions for each case and all preceding failed attempts. The benchmark counts an interrupted attempt toward repeats, so a failed connection requires a further trial for that case. For this batch two Algebra II case 003 connections failed. The two repeat calls used the same configuration with `./run.sh run task=regents-algebra-grading "case='003'" harness=pi model=deepseek/deepseek-v4.1-flash-1017 repeats=5`. Never retry a valid but wrong prediction for this analysis. The report counts transport failures in costs, time and packet failures. Only completed outputs enter per-grade metrics.

### Matched transcript conditions

The student transcripts live inside the two transcribed tasks under `use-cases/files/NNN/`, one UTF-8 text file per response. They are manual readings by coding agents using the public page images, with no automated judging. Those readings are approximate. They retain visible misspellings, mistakes and paragraph structure where legible. Brackets and double tildes can flag uncertain or deleted writing. Neither transcription labor nor its compute is included in model-run cost.

- ELA replaces handwritten submissions with text, keeping the exam PDF and rubric image. The rubric and passages still require document reading.
- Algebra II supplements the original pages with typed work, preserving printed questions, graph annotations and two-dimensional layouts. It measures the value of an aid, not the effect of removing vision.
- The prompts, case splits, reference levels and expected reports are matched. The file descriptions in the skills differ. The analysis fails on different grading targets. Public practice answers can be familiar to a model. The scan runs preceded the transcript runs, so caching, service conditions and concurrency can also affect comparisons.

Run these before generating the workload tables above for the complete comparison.

```bash
./run.sh check task=regents-ela-transcribed
./run.sh check task=regents-algebra-transcribed
./run.sh sweep 'tasks=[regents-algebra-transcribed,regents-ela-transcribed]' 'harnesses=[pi]' repeats=3 max_parallel=7
uv run reports/ys121-ru/workloads.py
```
