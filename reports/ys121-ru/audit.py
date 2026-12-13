"""Print the DeepSeek workload audit from the repository root, without model calls."""

import csv
import json
import re
import sys
from collections import Counter
from itertools import combinations, cycle, islice
from pathlib import Path
from statistics import mean, median
from time import process_time
from timeit import repeat

sys.path.insert(0, "benchmark")
sys.path.extend(
    ["harnesses/phrase-batches", "tasks/semantic-open-grading/verifiers", "tasks/noisy-mcq-grading/verifiers"]
)
import marking  # noqa: E402
import panel  # noqa: E402
from batches import bands  # noqa: E402
from server import bits  # noqa: E402
from plugins import benchmark_version, task_code_hash  # noqa: E402
from run import harness_version  # noqa: E402

ORIGINAL = [
    "logical-expression-grading",
    "keyword-rubric",
    "transcribe-exams",
    "multiple-select-partial-credit",
    "rubric-weight-calibration",
]
# Preserve the pre-freeze five-packet runs. Open-response questions were subsequently repartitioned.
FIVE_CASE_PILOT = {
    "noisy-mcq-grading": "f4cce303",
    "semantic-open-grading": "f8ff7d32",
    "regents-algebra-grading": "23c65452",
    "regents-ela-grading": "e6bbf3ca",
}
DIGIT = "exam-digitization"
PILOT = {**FIVE_CASE_PILOT, DIGIT: "7390a5f5"}


def summarize(task, harness):
    version = PILOT[task] if task in PILOT else task_code_hash(task)
    pattern = (
        f"task-{task}--task-code-hash-{version}--benchmark-version-{benchmark_version()}"
        f"--case-*--harness-{harness}--harness-version-{harness_version(harness)}"
        "--model-deepseek_deepseek-v4.1-flash-1017--*/result.json"
    )
    target = 1 if harness == "codex" else 3
    counts = Counter()
    runs = []
    right = 0
    for path in sorted(Path("outputs").glob(pattern)):
        data = json.loads(path.read_text())
        case = data["run"]["case"]
        if counts[case] == target:
            continue
        runs.append(data["efficiency"])
        if not data["result"]["error"]:
            counts[case] += 1
            right += data["result"]["check"]["correct"]
    if counts != Counter({f"{n:03}": target for n in range(1, 6 if task in FIVE_CASE_PILOT else 11)}):
        raise ValueError((task, harness, counts))
    tokens = [r["tokens"] for r in runs]
    print(
        task,
        version,
        harness,
        f"{right}/{len(runs)}",
        round(mean(t["input"] for t in tokens)),
        round(mean(t["input"] - t["cached_input"] for t in tokens)),
        round(mean(t["output"] for t in tokens)),
        round(median(r["seconds"]["total"] for r in runs), 1),
        round(mean(r["tool_calls"] for r in runs), 1),
        round(mean(r["cost_usd"] for r in runs), 5),
    )


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def pilot_questions(folder):
    """Reassemble the historical question sets, including the two now used for calibration."""
    questions = json.loads((folder / "papers.json").read_text())
    if folder.name in {"002", "003"}:
        examples = json.loads((folder.parent / "001/calibration.json").read_text())
        questions.insert(0, examples[int(folder.name) - 2])
    return questions


def profile(task):
    sizes = []
    hits = []
    for folder in sorted(Path("tasks", task, "use-cases/files").glob("[0-9][0-9][0-9]")):
        if task == "noisy-mcq-grading" and folder.name > "005":
            continue
        if task == "semantic-open-grading":
            items = [
                (q["id"], r["text"]) for q in pilot_questions(folder) for r in q["responses"]
            ]
        else:
            records = rows(folder / "responses.csv")
            if task == "logical-expression-grading":
                question = int(folder.name) if int(folder.name) <= 5 else 1
                items = [r[f"Q{question}"] for r in records]
            elif task == "noisy-mcq-grading":
                items = [(q, a) for r in records for q, a in r.items() if q != "Student"]
            else:
                items = [tuple(v for k, v in r.items() if k != "Student") for r in records]
        sizes.append(len(items))
        hits.append(len(items) - len(set(items)))
    print(task, sum(hits), "repeats in", sum(sizes), "items", hits, sizes)


def open_pairs():
    comparisons = Counter()
    for source in sorted(Path("tasks/semantic-open-grading/use-cases/files").glob("*/papers.json")):
        grades = {key: [center for center, _ in criteria] for key, criteria in panel.targets(source.parent.name).items()}
        for q in pilot_questions(source.parent):
            def vector(answer):
                if "ratings" in answer:
                    return [panel.standard(votes)[0] for votes in answer["ratings"].values()]
                return grades[answer["id"]]

            for a, b in combinations(q["responses"], 2):
                x, y = a["text"].casefold(), b["text"].casefold()
                shared = len(bands(x) & bands(y))
                same = vector(a) == vector(b)
                for threshold in (0, 1, 4, 8, 16):
                    if shared >= threshold:
                        comparisons[threshold, same] += 1
    print("shared band minimum, equal grade vector", comparisons)


def scale():
    folder = Path("tasks/noisy-mcq-grading/use-cases/files/001")
    choices = {}
    for block in (folder / "exam.txt").read_text().strip().split("\n\n")[1:]:
        choices[block.split(".", 1)[0]] = {
            label.lower(): marking.normalize(option) for label, option in re.findall(r"^([A-Z])\. (.+)$", block, re.M)
        }
    roster = rows(folder / "responses.csv")
    for size in (10, 100, 1000):
        items = [(q, text) for row in islice(cycle(roster), size) for q, text in row.items() if q != "Student"]

        def direct():
            return [marking.selected(text, choices[q]) for q, text in items]

        def cached(bloom):
            cache = {}
            masks = dict.fromkeys(choices, 0)
            result = []
            for key in items:
                q, text = key
                if bloom:
                    mask = bits(text)
                    possible = masks[q] & mask == mask
                    masks[q] |= mask
                if (not bloom or possible) and key in cache:
                    result.append(cache[key])
                    continue
                cache[key] = marking.selected(text, choices[q])
                result.append(cache[key])
            return result

        if direct() != cached(False) or direct() != cached(True):
            raise ValueError("MCQ selection mismatch")
        print(
            size,
            len(set(items)),
            [
                round(median(repeat(f, number=1, repeat=11, timer=process_time)) * 1000, 3)
                for f in (direct, lambda: cached(False), lambda: cached(True))
            ],
        )


print("Task hash harness passes input uncached output median_s tools USD")
for name in ORIGINAL + list(PILOT):
    summarize(name, "codex" if name == DIGIT else "pi")
    if name in ORIGINAL:
        summarize(name, "grading-tools")
    if name == "transcribe-exams":
        summarize(name, "codex")


for name in (
    "logical-expression-grading",
    "multiple-select-partial-credit",
    "rubric-weight-calibration",
    "noisy-mcq-grading",
    "semantic-open-grading",
):
    profile(name)
open_pairs()
print("Students unique_items CPU_ms [direct, dictionary, Bloom + dictionary]")
scale()
