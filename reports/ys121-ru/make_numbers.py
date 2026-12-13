"""The report's numbers, Task 0 tables and main figure, from the current runs in outputs/.

    uv run --with matplotlib reports/<NetID>/make_numbers.py

It reads report.yaml beside it (overrides as key=value after the script) and writes, beside it, numbers.tex (a macro for
every number the report states), task0.tex (one table per task) and main_plot.pdf. A run counts when it is of its task's
current code and the benchmark's current version, as in ./run.sh view. Every case of every task needs at least one such
run on every harness and model listed, or the script fails naming the first missing one. A run that ended in an error
(a 429 from the provider, say) is a failure, with its error as the reason.
"""

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from statistics import mean, median, stdev

import matplotlib.pyplot as plt
from omegaconf import MISSING
from slimconfig import Config, load_config

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "benchmark"))

import plugins  # noqa: E402
from run import harness_version  # noqa: E402

DIGITS = "Zero One Two Three Four Five Six Seven Eight Nine".split()


@dataclass
class ReportConfig(Config):
    tasks: list[str] = MISSING
    models: list[str] = MISSING
    harnesses: list[str] = MISSING
    comparison: list[str] = field(default_factory=list)
    repeats: int = 3


def macro(*parts: str) -> str:
    """A LaTeX macro name from names such as a harness's and a model's: letters only, digits spelled out."""
    words = re.split(r"[^A-Za-z]+", re.sub(r"\d", lambda d: f" {DIGITS[int(d.group())]} ", " ".join(parts)))
    return "".join(word[:1].upper() + word[1:] for word in words)


LATEX_ESCAPES = {
    **{char: "\\" + char for char in "&%$#_{}"},
    "\\": r"\textbackslash{}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    "<": r"\textless{}",
    ">": r"\textgreater{}",
    "→": r"\ensuremath{\to}",
}


def tex(text: str) -> str:
    text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text)
    text = " ".join(text.split())
    return " ".join(
        r"\allowbreak{}".join(
            "".join(LATEX_ESCAPES.get(char, char) for char in word[start:start + 18])
            for start in range(0, len(word), 18)
        )
        for word in text.split(" ")
    )


def short(model: str) -> str:
    return model.split("/")[-1]


def runs(config: ReportConfig, comparison=False) -> dict[tuple[str, str, str], list[dict]]:
    """Each (task, harness, model)'s current runs, failing unless every case of the task has one."""
    version = plugins.benchmark_version()
    hashes = {task: plugins.task_code_hash(task) for task in config.tasks}
    harnesses = config.comparison if comparison else config.harnesses
    models = config.models[:1] if comparison else config.models
    repeats = config.repeats if comparison else 1
    versions = {harness: harness_version(harness) for harness in harnesses}
    found: dict[tuple[str, str, str, str], list[dict]] = {}
    for path in sorted((ROOT / "outputs").glob("*/result.json")):
        result = json.loads(path.read_text(encoding="utf-8"))
        run = result["run"]
        if (run["benchmark_version"] == version and hashes.get(run["task"]) == run["task_code_hash"]
                and versions.get(run["harness"]) == run["harness_version"] and run["model"] in models):
            found.setdefault((run["task"], run["case"], run["harness"], run["model"]), []).append(result)
    grouped: dict[tuple[str, str, str], list[dict]] = {}
    for task in config.tasks:
        for harness in harnesses:
            for model in models:
                grouped[task, harness, model] = []
                for case in plugins.use_cases(task):
                    made = found.get((task, case.id, harness, model), [])
                    if len(made) < repeats:
                        raise SystemExit(f"{task} case {case.id} on {harness} and {model} has {len(made)} current runs, needs {repeats}")
                    grouped[task, harness, model].extend(made[:repeats])
    return grouped


def right(result: dict) -> bool:
    return result["result"]["error"] is None and result["result"]["check"]["correct"]


def why(result: dict) -> str:
    outcome = result["result"]
    if outcome["error"] is None:
        return re.sub(r"'[^'\n]+/workspace/([^'\n]+)'", r"'workspace/\1'", outcome["check"]["reason"])
    error = outcome["error"]
    message = re.search(r'"message"\s*:\s*("(?:[^"\\]|\\.)*")', error)
    prefix, _, body = error.partition(": {")
    if body.startswith(('"error"', '"type":"error"')) and message:
        return f"{prefix}. {json.loads(message[1])}"
    return error


def stats(results: list[dict]) -> dict[str, float]:
    """Runs, runs right, mean tokens and seconds per run, and total cost."""
    tokens = [r["efficiency"]["tokens"] for r in results]
    seconds = [r["efficiency"]["seconds"]["total"] for r in results]
    return {
        "runs": len(results),
        "right": sum(map(right, results)),
        "cached": mean(t["cached_input"] for t in tokens),
        "input": mean(t["input"] for t in tokens),
        "uncached": mean(t["input"] - t["cached_input"] for t in tokens),
        "output": mean(t["output"] for t in tokens),
        "seconds": mean(seconds),
        "median_seconds": median(seconds),
        "cost": sum(r["efficiency"]["cost_usd"] for r in results),
    }


def numbers(config: ReportConfig, grouped: dict[tuple[str, str, str], list[dict]]) -> str:
    """For each harness and model over all the tasks, e.g. \\CodexDeepseekVFourOneFlashOneZeroOneSevenAccuracy, its
    stats; then \\TotalRuns and \\TotalCost of every run counted."""
    lines = []
    for harness in config.harnesses:
        for model in config.models:
            s = stats([r for task in config.tasks for r in grouped[task, harness, model]])
            values = {"Runs": s["runs"], "Right": s["right"], "Accuracy": f"{100 * s['right'] / s['runs']:.0f}", "Input": f"{s['input']:,.0f}",
                      "Output": f"{s['output']:,.0f}", "Seconds": f"{s['seconds']:.1f}", "Cost": f"{s['cost']:.2f}"}
            lines += [f"\\newcommand{{\\{macro(harness, short(model))}{key}}}{{{value}}}" for key, value in values.items()]
    every = [r for made in grouped.values() for r in made]
    lines += [f"\\newcommand{{\\TotalRuns}}{{{len(every)}}}", f"\\newcommand{{\\TotalCost}}{{{sum(r['efficiency']['cost_usd'] for r in every):.2f}}}"]
    return "\n".join(lines) + "\n"


def task0(config: ReportConfig, grouped: dict[tuple[str, str, str], list[dict]]) -> str:
    """One table per task: a row per model and harness with the mean of each measurement over its runs and the runs right,
    then every failed run with the verifier's reason or the harness's error."""
    parts = []
    for task in config.tasks:
        rows, failures = [], []
        for model in config.models:
            for harness in config.harnesses:
                made = grouped[task, harness, model]
                s = stats(made)
                rows.append(f"{tex(short(model))} & {tex(harness)} & {s['cached']:,.0f} & {s['input']:,.0f} & {s['output']:,.0f} & {s['right']}/{s['runs']} & {s['seconds']:.1f} \\\\")
                failures += [
                    f"\\item {tex(short(model))} / {tex(harness)} / case {r['run']['case']}. {tex(why(r))}"
                    for r in made if not right(r)
                ]
        parts += [
            f"\\paragraph{{{tex(task)}.}}",
            "\\begin{center}\\small",
            "\\begin{tabular}{llrrrcr}\\toprule",
            "Model & Harness & Cached & Input (incl.\\ cached) & Output & Right & Latency (s) \\\\\\midrule",
            *rows,
            "\\bottomrule\\end{tabular}\\end{center}",
            "\\noindent Failed runs",
            *(["\\begin{itemize}\\raggedright", *failures, "\\end{itemize}"] if failures else [" None."]),
        ]
    return "\n".join(parts)


def comparison_tables(config, grouped):
    model = config.models[0]
    out = [
        r"\begin{center}\footnotesize\setlength{\tabcolsep}{4pt}",
        r"\begin{tabular}{llrrrrr}\toprule",
        r"Task & Harness & Right & Uncached & Output & Latency (s) & Cost (\$) \\\midrule",
    ]
    variation = [
        r"\begin{center}\footnotesize",
        r"\begin{tabular}{llrrr}",
        r"\multicolumn{5}{c}{Standard deviation across trial rounds} \\[3pt]\toprule",
        r"Task & Harness & Accuracy (pp) & Uncached & Latency (s) \\\midrule",
    ]
    macros = []
    for task in config.tasks:
        for harness in config.comparison:
            made = grouped[task, harness, model]
            s = stats(made)
            prefix = macro(task, harness)
            trials = [stats(made[i::config.repeats]) for i in range(config.repeats)]
            values = {
                "Right": f"{s['right']}/{s['runs']}",
                "Uncached": f"{s['uncached']:,.0f}",
                "Latency": f"{s['seconds']:.1f}",
                "MedianLatency": f"{s['median_seconds']:.1f}",
                "Output": f"{s['output']:,.0f}",
                "AccuracySD": f"{stdev(100 * t['right'] / t['runs'] for t in trials):.1f}",
                "UncachedSD": f"{stdev(t['uncached'] for t in trials):,.0f}",
                "LatencySD": f"{stdev(t['seconds'] for t in trials):.1f}",
            }
            macros.extend(f"\\newcommand{{\\{prefix}{name}}}{{{value}}}" for name, value in values.items())
            out.append(f"{task} & {harness} & {values['Right']} & {values['Uncached']} & {values['Output']} & {values['Latency']} & {s['cost']:.2f} \\\\")
            variation.append(f"{task} & {harness} & {values['AccuracySD']} & {values['UncachedSD']} & {values['LatencySD']} \\\\")
    footer = r"\bottomrule\end{tabular}\end{center}"
    out += [footer, *variation, footer]
    return "\n".join(out), "\n".join(macros)


def figure(config: ReportConfig, grouped: dict[tuple[str, str, str], list[dict]], harnesses: list[str]) -> None:
    """The share of runs right and mean uncached input tokens per run on the first model."""
    model = config.models[0]
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(7, 5), sharex=True)
    width = 0.8 / len(harnesses)
    for i, harness in enumerate(harnesses):
        xs = [t + (i - (len(harnesses) - 1) / 2) * width for t in range(len(config.tasks))]
        s = [stats(grouped[task, harness, model]) for task in config.tasks]
        top.bar(xs, [100 * x["right"] / x["runs"] for x in s], width, label=harness)
        bottom.bar(xs, [x["uncached"] for x in s], width)
    top.set_ylabel("Runs right (%)")
    bottom.set_ylabel("Uncached input tokens per run")
    bottom.set_xticks(range(len(config.tasks)), config.tasks, rotation=20, ha="right", fontsize=8)
    top.legend(fontsize=8, ncol=len(harnesses))
    top.set_title(model, fontsize=9)
    fig.tight_layout()
    fig.savefig(HERE / "main_plot.pdf")


def main(config: ReportConfig) -> None:
    grouped = runs(config)
    macros = numbers(config, grouped)
    plotted = grouped
    figure_harnesses = config.harnesses
    if config.comparison:
        if config.repeats < 3:
            raise ValueError("the comparison requires at least three trials per case")
        plotted = runs(config, comparison=True)
        figure_harnesses = config.comparison
        table, extra = comparison_tables(config, plotted)
        (HERE / "comparison.tex").write_text(table + "\n", encoding="utf-8")
        macros += extra + f"\n\\newcommand{{\\TrialsPerCase}}{{{config.repeats}}}\n"
    (HERE / "numbers.tex").write_text(macros, encoding="utf-8")
    (HERE / "task0.tex").write_text(task0(config, grouped), encoding="utf-8")
    figure(config, plotted, figure_harnesses)
    print(f"wrote numbers.tex, task0.tex and main_plot.pdf in {HERE}")


if __name__ == "__main__":
    main(load_config(ReportConfig, [str(HERE / "report.yaml"), *sys.argv[1:]]))
