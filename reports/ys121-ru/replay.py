"""Replay recorded keyword calls offline. No model requests or verifier inputs to the scorer."""

import csv
import json
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from importlib import import_module
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import process_time
from timeit import repeat

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TASK = ROOT / "tasks/keyword-rubric"
sys.path[:0] = [str(ROOT / "harnesses/phrase-batches"), str(TASK / "verifiers"), str(ROOT / "benchmark")]
from batches import batches  # noqa: E402
from server import evaluate, fingerprint, literal_groups, normalize, score, select_context  # noqa: E402
from plugins import benchmark_version, task_code_hash  # noqa: E402
from run import harness_version  # noqa: E402


def calls():
    task_hash = task_code_hash(TASK.name)
    version = harness_version("grading-tools")
    pattern = (
        f"task-{TASK.name}--task-code-hash-{task_hash}--benchmark-version-{benchmark_version()}"
        f"--case-*--harness-grading-tools--harness-version-{version}--model-deepseek_deepseek-v4.1-flash-1017--*/transcript.json"
    )
    counts = Counter()
    for path in sorted((ROOT / "outputs").glob(pattern)):
        case = json.loads(path.with_name("result.json").read_text())["run"]["case"]
        if counts[case] == 3:
            continue
        entries = json.loads(path.read_text())["entries"]
        results = {e["tool_call_id"]: e["content"] for e in entries if e["type"] == "tool_result" and not e["is_error"]}
        event = next(e for e in reversed(entries) if e["type"] == "assistant_tool_call" and e["content"]["name"] == "mcp__grading__score_keywords" and e["tool_call_id"] in results)
        args = event["content"]["arguments"]
        groups = [[a["all_of"] + ["!" + p for p in a.get("none_of", [])] for a in group] for group in args["groups"]]
        if "answers" in args:
            rows = [(r["student"], r["answer"]) for r in args["answers"]]
        else:
            source = TASK / "use-cases/files" / case / args["responses_file"]
            with source.open(newline="", encoding="utf-8-sig") as stream:
                data = json.load(stream) if source.suffix == ".json" else csv.DictReader(stream)
                rows = [(r[args["student_field"]], r[args["answer_field"]]) for r in data]
        counts[case] += 1
        yield case, groups, rows, results[event["tool_call_id"]]
    if counts != Counter({p.stem: 3 for p in (TASK / "use-cases").glob("*.json")}):
        raise ValueError(counts)


def check(case, output):
    with TemporaryDirectory() as tmp:
        message = {"type": "assistant_message", "content": f"<answer>{output}</answer>"}
        Path(tmp, "transcript.json").write_text(json.dumps({"entries": [message]}))
        return import_module(f"verifier_{case}").check(tmp)["correct"]


def size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def delta(base, text):
    parts = []
    last = 0
    for start, offset, length in SequenceMatcher(None, base, text, autojunk=False).get_matching_blocks():
        if length >= 8:
            if offset > last:
                parts.append(text[last:offset])
            parts.append([start, length])
            last = offset + length
    if last < len(text):
        parts.append(text[last:])
    restored = "".join(x if isinstance(x, str) else base[x[0] : x[0] + x[1]] for x in parts)
    if restored != text:
        raise ValueError("Lossy delta")
    return parts


def payload(rows, mode):
    texts = [text for _, text in rows]
    if mode == "dictionary":
        dictionary = {t: i for i, t in enumerate(dict.fromkeys(texts))}
        return size([list(dictionary), [[i, name, dictionary[t]] for i, (name, t) in enumerate(rows)]])
    total = 0
    for indices in batches(list(map(normalize, texts)) if mode == "lsh" else texts, mode):
        base = texts[indices[0]]
        total += size([[i, rows[i][0], texts[i] if i == indices[0] or mode == "plain" else delta(base, texts[i])] for i in indices])
    return total


def timing(fn, n):
    return median(repeat(fn, number=2, repeat=9, timer=process_time)) * 1e6 / (2 * n)


def context(groups, rows, filtered, validate=False):
    phrases = {normalize(p.removeprefix("!")) for group in groups for alt in group for p in alt}
    if filtered:
        masks = [fingerprint(re.findall(r"\w+", p)) for p in phrases]
        overlap = max(len(p.split()) for p in phrases) - 1
    payload = []
    for name, text in rows:
        chunks = select_context(text, masks, overlap) if filtered else [normalize(text)]
        if validate:
            for phrase in phrases:
                pattern = re.compile(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)")
                if bool(pattern.search(normalize(text))) != any(pattern.search(c) for c in chunks):
                    raise ValueError("Changed phrase evidence")
        payload.append([name, chunks])
    return size(payload)


def main():
    data = list(calls())
    real = [(g, r) for _, g, r, _ in data]
    repeated = [(g, [(f"{name}-{j}", text) for j in range(10) for name, text in rows]) for g, rows in real]
    passed = sum(check(c, out) for c, _, _, out in data)
    guarded = []
    changed = fixed = harmed = right = 0
    for case, groups, rows, out in data:
        prompt = json.loads((TASK / "use-cases" / f"{case}.json").read_text())["prompt"]
        guarded.append((groups, rows, prompt))
        changed += literal_groups(groups, prompt) != groups
        before = check(case, out)
        after = check(case, score(groups, prompt, rows=rows))
        right += after
        fixed += after and not before
        harmed += before and not after
    guarded_time = timing(lambda: [score(g, prompt, rows=r) for g, r, prompt in guarded], len(data))
    lines = [
        rf"\newcommand{{\GuardTime}}{{{guarded_time:.0f}}}",
        rf"\newcommand{{\LiteralRight}}{{{right}/{len(data)}}}",
        rf"\newcommand{{\Changed}}{{{changed}}}",
        rf"\newcommand{{\Fixed}}{{{fixed}}}",
        rf"\newcommand{{\Harmed}}{{{harmed}}}",
        rf"\newcommand{{\ReplayRight}}{{{passed}/{len(data)}}}",
        rf"\newcommand{{\ReplayRows}}{{{sum(len(r) for _, r in real)}}}",
        r"\begin{center}\small\begin{tabular}{lrrrr}\toprule",
        r"& \multicolumn{2}{c}{Recorded} & \multicolumn{2}{c}{Ten copies per answer} \\",
        r"Scoring strategy & Searches & $\mu$s/call & Searches & $\mu$s/call \\\midrule",
    ]
    for mode, label in [
        ("plain", "Direct"),
        ("exact", "Exact cache"),
        ("seen", "Bloom before cache"),
        ("set", "Cache + word set"),
        ("bloom", "Cache + Bloom"),
        ("random", "Cache + shuffle"),
        ("lsh", "Cache + LSH"),
        ("ordered", "Ordered span reuse"),
        ("reuse", "LSH + span reuse"),
        ("combined", "LSH + reuse + Bloom"),
    ]:
        cells = [label]
        for workload in (real, repeated):
            stats = Counter()
            for (_, _, _, out), (groups, rows) in zip(data, workload, strict=True):
                actual = evaluate(groups, rows, mode, stats)
                expected = out if workload is real else evaluate(groups, rows, "plain")
                if actual != expected:
                    raise ValueError((mode, actual, expected))
            elapsed = timing(lambda: [evaluate(g, r, mode) for g, r in workload], len(data))
            cells.extend([f"{stats['searches']:,}", f"{elapsed:.0f}"])
        lines.append(" & ".join(cells) + r" \\")
    lines.extend(
        [
            r"\bottomrule\end{tabular}\end{center}",
            r"\begin{center}\small\begin{tabular}{lrrrr}\toprule",
            r"& \multicolumn{2}{c}{Recorded} & \multicolumn{2}{c}{Ten copies per answer} \\",
            r"Encoding & Bytes & $\mu$s/call & Bytes & $\mu$s/call \\\midrule",
        ]
    )
    for mode, label in [("plain", "Full rows"), ("exact", "Delta, original order"), ("random", "Delta, shuffled"), ("lsh", "Delta, LSH"), ("dictionary", "Exact dictionary")]:
        cells = [label]
        for workload in (real, repeated):

            def encode():
                return sum(payload(r, mode) for _, r in workload)

            cells.extend([f"{encode():,}", f"{timing(encode, len(data)):.0f}"])
        lines.append(" & ".join(cells) + r" \\")
    lines.append(r"\bottomrule\end{tabular}\end{center}")
    padded = [(g, [(name, "preface " * 60 + t + " appendix" * 60) for name, t in rows]) for g, rows in real]
    for filtered, label, workload in [(False, "Full", real), (True, "Filtered", real), (False, "LongFull", padded), (True, "LongFiltered", padded)]:
        total = sum(context(g, r, filtered, True) for g, r in workload)
        elapsed = timing(lambda: [context(g, r, filtered) for g, r in workload], len(workload))
        lines.extend([rf"\newcommand{{\{label}Bytes}}{{{total:,}}}", rf"\newcommand{{\{label}Time}}{{{elapsed:.0f}}}"])
    (HERE / "replay.tex").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
