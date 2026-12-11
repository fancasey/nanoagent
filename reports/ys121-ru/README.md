# Grading tools evaluation

Run these commands from the project root with the task contribution applied. The base model is DeepSeek V4.1 Flash through Nebius. Apply the supplied patch to register Qwen through Alibaba for Task 0. Both model IDs and provider settings are fixed by the experiment.

```bash
git apply --unidiff-zero reports/ys121-ru/task0-model.patch
bash install.sh
tasks='tasks=[logical-expression-grading,keyword-rubric,transcribe-exams,multiple-select-partial-credit,rubric-weight-calibration]'
./run.sh sweep "$tasks" 'harnesses=[codex]' max_parallel=4
./run.sh sweep "$tasks" 'models=[deepseek/deepseek-v4.1-flash-1017,qwen/qwen3.5-flash-02-23]'
./run.sh sweep "$tasks" 'harnesses=[pi,grading-tools]' repeats=3
uv run --with matplotlib reports/ys121-ru/make_numbers.py
latexmk -cd -pdf reports/ys121-ru/report.tex
```

The variant's folder must be tracked by Git so the runner can compute its version. Run folders are local under `outputs/`. The report script requires complete case coverage and selects current runs by task hash, harness version, and benchmark version. It uses the earliest eligible run for Task 0 and the earliest three per case for the comparison.
