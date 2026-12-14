# Exam processing and grading

The [frozen task set](tasks.md) defines the five tasks in [report.yaml](report.yaml), their versions, evaluation cases and offline verification. All five current versions qualified as hard across the [initial pilot](tasks.md#codex-difficulty-pilot) and [revised open-response pilot](tasks.md#revised-open-response-pilot). The [current report](report.pdf) and its [reproduction instructions](experiments.md) cover this task set.

## Build the current report

From the repository root with the recorded runs in `outputs/`, run

```bash
uv run --with matplotlib reports/cf57/make_numbers.py
uv run --with matplotlib reports/cf57/make_analysis.py
latexmk -cd -pdf reports/cf57/report.tex
```

## Task setup

The `uv run` commands in the `ATTRIBUTION.md` files for `exam-digitization`, `regents-ela-grading`, and `regents-ela-transcribed` no longer work because `reports/ys121-ru/` no longer exists. Those files remain unchanged to preserve the task hashes used by existing runs.

Run `bash install.sh` for full setup. To run the preparation scripts separately, use these paths from the repository root.

```bash
uv run reports/cf57/fetch_ela.py
uv run reports/cf57/prepare_digitization.py
```
