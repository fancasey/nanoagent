"""Describe grading inputs and measure Pi against the original deterministic verifiers."""

import csv
import io
import json
import re
import sys
from collections import defaultdict
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations
from pathlib import Path
from statistics import mean, median

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "benchmark"))
import plugins  # noqa: E402
from run import harness_version  # noqa: E402

TASKS = {
    "noisy-mcq-grading": "MCQ",
    "semantic-open-grading": "Open response",
    "regents-algebra-grading": "Algebra II",
    "regents-ela-grading": "ELA",
    "regents-algebra-transcribed": "Algebra + text",
    "regents-ela-transcribed": "ELA text",
}
MODEL = "deepseek_deepseek-v4.1-flash-1017"


def answers(folder, label):
    groups = defaultdict(list)
    if label == "MCQ":
        with (folder / "responses.csv").open(newline="") as stream:
            for row in csv.DictReader(stream):
                for key, text in row.items():
                    if key != "Student":
                        groups[key].append(text)
    elif label == "Open response":
        for question in json.loads((folder / "papers.json").read_text()):
            groups[question["id"]] = [r["text"] for r in question["responses"]]
    return groups


def profile(folder, label):
    if label.endswith("text"):
        papers = list(folder.glob("*.txt"))
        return [len(papers), f"{mean(len(p.read_text().split()) for p in papers):.1f} words", "—", "—"]
    groups = answers(folder, label)
    if label in {"Algebra II", "ELA"}:
        scans = list(folder.glob("*-[0-9].png"))
        papers = {p.stem.rsplit("-", 1)[0] for p in scans}
        return [len(papers), f"{len(scans)} pages", "—", "—"]
    texts = [s for group in groups.values() for s in group]
    hits = sum(len(group) - len(set(group)) for group in groups.values())
    similarities = []
    for group in groups.values():
        words = [set(re.findall(r"\w+", s.casefold())) for s in group if s.strip()]
        for a, b in combinations(words, 2):
            if a | b:
                similarities.append(len(a & b) / len(a | b))
    return [len(texts), f"{mean(len(t.split()) for t in texts):.1f} words", hits, f"{mean(similarities):.3f}"]


def targets(task, case):
    name, func = {"MCQ": ("marking", "solve"), "Open response": ("panel", "expected")}.get(TASKS[task], ("ratings", "expected"))
    spec = spec_from_file_location(name, ROOT / "tasks" / task / "verifiers" / f"{name}.py")
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, func)(case)


def errors(folder, result, expected):
    if isinstance(expected, dict):
        wanted = list(csv.reader(io.StringIO(expected["grades.csv"])))
        with (folder / "workspace/grades.csv").open(encoding="utf-8-sig", newline="") as stream:
            got = [r for r in csv.reader(stream) if r]
        if got[0] != wanted[0] or [r[0] for r in wanted] != [r[0] for r in got]:
            raise ValueError(f"Roster or columns differ in {folder}")
        return [int(x) - int(y) for actual, correct in zip(got[1:], wanted[1:], strict=True) for x, y in zip(actual[1:], correct[1:], strict=True)]
    blocks = re.findall(r"<answer>(.*?)</answer>", result["result"]["final_message"], re.S)
    lines = [line.split() for line in blocks[-1].splitlines() if line.strip()]
    diffs = []
    for actual, line in zip(lines, expected, strict=True):
        want = line.split()
        if actual[0] != want[0]:
            raise ValueError(folder)
        if "counts" not in want and want[0] != "Total:":
            diffs.append(int(actual[1]) - int(want[1]))
    return diffs


def replay(folder, label, grades, expected):
    """Reuse the first predicted grade, keyed by exact response and question within a run."""
    rows = list(csv.reader(io.StringIO(expected["grades.csv"])))[1:]
    with grades.open(encoding="utf-8-sig", newline="") as stream:
        predictions = list(csv.reader(stream))[1:]
    groups = answers(folder, label)
    cache = {}
    changed = hits = correct = total = 0
    for j, (question, texts) in enumerate(groups.items()):
        for i, text in enumerate(texts):
            if label == "MCQ":
                predicted = predictions[i][j + 1]
                want = rows[i][j + 1]
            else:
                predicted = predictions[total][1:]
                want = rows[total][1:]
            key = (question, text)
            hits += key in cache
            reference = cache.setdefault(key, predicted)
            changed += reference != predicted
            correct += reference == want
            total += 1
    return total, hits, changed, correct


def summarize(records):
    diffs = [x for _, scores in records for x in scores]
    passed = sum(not r["result"]["error"] and r["result"]["check"]["correct"] for r, _ in records)
    eff = [r["efficiency"] for r, _ in records]
    return [
        f"{passed}/{len(records)}",
        f"{diffs.count(0)}/{len(diffs)}",
        f"{100 * diffs.count(0) / len(diffs):.1f}",
        f"{100 * sum(abs(x) <= 1 for x in diffs) / len(diffs):.1f}",
        f"{mean(map(abs, diffs)):.3f}",
        f"{mean(diffs):+.3f}",
        f"{median(e['seconds']['total'] for e in eff):.1f}",
        f"{sum(e['cost_usd'] for e in eff):.3f}",
    ]


def main():
    lines = [
        "# Grading workload audit",
        "",
        "Text length is the mean whitespace word count per answer, including blanks. Image length is the total number of response pages. Hits count byte-identical answer strings after CSV or JSON decoding within one question and roster. Similarity is mean pairwise Jaccard overlap of case-folded word sets within questions, excluding blank answers and empty unions. Scans have no transcription-based estimates.",
        "",
        "| Task | Case | Split | Answers | Length | Repeat hits | Similarity |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    results = [
        "",
        "## Pi baseline on DeepSeek V4.1 Flash through Nebius",
        "",
        "Each packet must pass every check to count as correct. Individual marks exclude totals and histograms. Signed error is predicted minus reference grade. All errors are in raw points. Within one is uninformative for binary MCQ marks. Times are median seconds per run. Costs are summed over trials.",
        "",
        "| Task | Case | Packets | Marks | Exact % | Within one % | MAE | Bias | Seconds | USD |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    with (ROOT / "tasks/semantic-open-grading/verifiers/ratings.csv").open() as stream:
        scores = [list(map(int, row[2:])) for row in list(csv.reader(stream))[1:]]
    gaps = [mark - (sum(row) - mark + 2) // 4 for row in scores for mark in row]
    human = 100 * gaps.count(0) / len(gaps)
    unanimous = sum(len(set(row)) == 1 for row in scores)
    combined = []
    failures = []
    usage = ["", "## Mean usage per run", "", "| Task | Model calls | Tool calls | Uncached input tokens | Output tokens |", "|---|---:|---:|---:|---:|"]
    split_rows = ["", "## Individual mark agreement by split", "", "| Task | Development | Evaluation |", "|---|---:|---:|"]
    cache = defaultdict(list)
    table = [r"\begin{center}\small\setlength{\tabcolsep}{4pt}\begin{tabular}{lrrrrrrr}\toprule", r"Task & Packets & Marks & Exact (\%) & MAE & Bias & Median (s) & Cost (\$) \\\midrule"]
    stability = [
        "",
        "## Repeatability",
        "",
        "The same individual mark must agree across all three trials to count as stable. Stability includes consistently wrong grades.",
        "",
        "| Task | Stable marks | Always correct |",
        "|---|---:|---:|",
    ]
    matched = {}
    comparison = [r"\begin{center}\small\begin{tabular}{lrrrr}\toprule", r"Input & Calls & Tool uses & Uncached input & Output \\\midrule"]
    for task, label in TASKS.items():
        version = plugins.task_code_hash(task)
        records = []
        splits = defaultdict(list)
        repeated = []
        for case in plugins.use_cases(task):
            folder = ROOT / "tasks" / task / "use-cases/files" / case.id
            split = "Evaluation" if case.id == "005" or (label == "Open response" and case.id == "004") else "Development"
            lines.append("| " + " | ".join(map(str, [label, case.id, split, *profile(folder, label)])) + " |")
            expected = targets(task, case.id)
            if task.endswith("-transcribed"):
                original = task.replace("-transcribed", "-grading")
                if targets(original, case.id) != expected:
                    raise ValueError(f"Different grading target for {task}, case {case.id}")
            pattern = (
                f"task-{task}--task-code-hash-{version}--benchmark-version-{plugins.benchmark_version()}--case-{case.id}"
                f"--harness-pi--harness-version-{harness_version('pi')}--model-{MODEL}--*/result.json"
            )
            trials = []
            completed = []
            for path in sorted((ROOT / "outputs").glob(pattern)):
                result = json.loads(path.read_text())
                if result["result"]["error"]:
                    failures.append(f"- {label} {case.id} · {result['run']['started_at']} · {result['result']['error']} · ${result['efficiency']['cost_usd']:.4f}")
                    trials.append((result, []))
                    continue
                trials.append((result, errors(path.parent, result, expected)))
                completed.append(trials[-1][1])
                if isinstance(expected, dict):
                    cache[label].append(replay(folder, label, path.parent / "workspace/grades.csv", expected))
                if len(completed) == 3:
                    break
            if len(completed) != 3:
                raise ValueError(f"Need three trials for {task} {case.id}, got {len(completed)}")
            repeated.extend(zip(*completed, strict=True))
            results.append("| " + " | ".join([label, case.id, *summarize(trials)]) + " |")
            records.extend(trials)
            splits[split].extend(trials)
        matched[label] = repeated
        stable = sum(len(set(errors)) == 1 for errors in repeated)
        right = sum(not any(errors) for errors in repeated)
        stability.append(f"| {label} | {stable}/{len(repeated)} | {right}/{len(repeated)} |")
        summary = summarize(records)
        results.append("| **" + label + "** | All | " + " | ".join(summary) + " |")
        combined.extend(records)
        split_rows.append("| " + " | ".join([label, *[summarize(splits[split])[1] for split in ("Development", "Evaluation")]]) + " |")
        eff = [r["efficiency"] for r, _ in records]
        calls = mean(e["model_calls"] for e in eff)
        tools = mean(e["tool_calls"] for e in eff)
        inputs = mean(e["tokens"]["input"] - e["tokens"]["cached_input"] for e in eff)
        outputs = mean(e["tokens"]["output"] for e in eff)
        usage.append(f"| {label} | {calls:.1f} | {tools:.1f} | {inputs:,.0f} | {outputs:,.0f} |")
        if task.startswith("regents-"):
            comparison.append(f"{label} & {calls:.1f} & {tools:.1f} & {inputs:,.0f} & {outputs:,.0f}" + r" \\")
        table.append(" & ".join([label, *summary[:3], *summary[4:]]) + r" \\")
    spent = sum(r["efficiency"]["cost_usd"] for r, _ in combined)
    results.append(f"\nTotal provider cost for {len(combined)} runs was ${spent:.4f}.")
    table.extend([r"\bottomrule\end{tabular}\end{center}", rf"\newcommand{{\PilotCost}}{{{spent:.2f}}}", rf"\newcommand{{\PilotRuns}}{{{len(combined)}}}"])
    results.extend(
        [
            "",
            "## Interrupted attempts",
            "",
            "These count against packet success, time and cost. Grade metrics and repeatability use the first three completed trials per case, including incorrect predictions.",
            "",
            *failures,
        ]
    )
    table.append(rf"\newcommand{{\PilotFailures}}{{{len(failures)}}}")
    results.extend(usage + split_rows + stability)
    results.extend(
        [
            "",
            "## Matched Regents papers",
            "",
            "For each paper compare the sum of absolute errors over three trials. ELA text replaces the student scans. Algebra text supplements them. Preparation time is excluded. Neither transcription is an independently certified reading.",
            "",
            "| Task | Lower error with text | Same | Higher error with text |",
            "|---|---:|---:|---:|",
        ]
    )
    comparison.extend(
        [r"\bottomrule\end{tabular}\end{center}", r"\begin{center}\small\begin{tabular}{lrrr}\toprule", r"Task & Lower error with text & Equal error & Higher error with text \\\midrule"]
    )
    for original, typed in [("ELA", "ELA text"), ("Algebra II", "Algebra + text")]:
        changes = [sum(map(abs, b)) - sum(map(abs, a)) for a, b in zip(matched[original], matched[typed], strict=True)]
        row = [original, str(sum(x < 0 for x in changes)), str(changes.count(0)), str(sum(x > 0 for x in changes))]
        results.append("| " + " | ".join(row) + " |")
        comparison.append(" & ".join(row) + r" \\")
    comparison.append(r"\bottomrule\end{tabular}\end{center}")
    (HERE / "modalities.tex").write_text("\n".join(comparison) + "\n")
    results.append(
        f"\n### Human comparison for open responses\n\nAll five evaluators agreed on {unanimous} of {len(scores)} criteria. Each evaluator matched the other four evaluators’ rounded mean in {human:.1f}% of comparisons (pooled MAE {mean(map(abs, gaps)):.2f}, half points rounded up). The model target includes all five evaluators."
    )
    table.extend([rf"\newcommand{{\HumanAgreement}}{{{human:.1f}}}", rf"\newcommand{{\Unanimous}}{{{unanimous}/{len(scores)}}}"])
    results.extend(
        [
            "",
            "## First-grade cache replay",
            "",
            "Within each run, reuse the first predicted mark or five-score vector for an identical answer on the same question. A changed prediction may improve or worsen accuracy. The baseline already saw the entire packet, so these counts measure potential reuse only.",
            "",
            "| Task | Answers | Hits | Changed predictions | Correct after reuse |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for label, data in cache.items():
        totals = list(map(sum, zip(*data)))
        results.append("| " + " | ".join([label, *map(str, totals)]) + " |")
        prefix = label.replace(" ", "")
        for suffix, n in zip(["Answers", "Hits", "Changes"], totals[:3], strict=True):
            table.append(rf"\newcommand{{\{prefix}{suffix}}}{{{n}}}")
    (HERE / "workloads.tex").write_text("\n".join(table) + "\n")
    (HERE / "workloads.md").write_text("\n".join(lines + results) + "\n")
    print("\n".join(results))


if __name__ == "__main__":
    main()
