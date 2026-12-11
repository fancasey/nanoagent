import csv
import json
import re
from bisect import bisect_right
from itertools import accumulate
from pathlib import Path

FILES = Path(__file__).resolve().parent.parent / "use-cases/files"
CRITERIA = ("Reasoning", "Evidence", "Accuracy", "Clarity")
BANDS = ("Below 60", "60 to under 75", "75 to under 90", "90 or above")


def read(path):
    with path.open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def vector(row):
    return [int(row[criterion]) for criterion in CRITERIA]


def solve(case):
    folder = FILES / case
    levels = [vector(row) for row in read(folder / "responses.csv")]
    target = {row["Band"]: int(row["Count"]) for row in read(folder / "target.csv")}
    cumulative = list(accumulate(target[band] for band in BANDS[:-1]))
    candidates = []
    for row in read(folder / "candidates.csv"):
        weights = vector(row)
        counts = [0] * len(BANDS)
        for student in levels:
            weighted = sum(level * weight for level, weight in zip(student, weights))
            counts[bisect_right((180, 225, 270), weighted)] += 1
        error = sum(abs(got - want) for got, want in zip(accumulate(counts), cumulative))
        candidates.append((error, row["Rubric"], counts))
    error, rubric, counts = min(candidates, key=lambda candidate: candidate[0])
    return [f"Rubric: {rubric}", f"Error: {error}", *(f"{band}: {count}" for band, count in zip(BANDS, counts))]


def check_answer(run, expected):
    entries = json.loads((Path(run) / "transcript.json").read_text(encoding="utf-8"))["entries"]
    replies = [entry["content"] for entry in entries if entry["type"] == "assistant_message"]
    blocks = re.findall(r"<answer>(.*?)</answer>", replies[-1], re.S) if replies else []
    if not blocks:
        return {"correct": False, "reason": "the final reply has no answer block"}
    lines = [line.strip() for line in blocks[-1].splitlines() if line.strip()]
    for got, want in zip(lines, expected):
        if got != want:
            return {"correct": False, "reason": f"got {got!r}, expected {want!r}"}
    if len(lines) != len(expected):
        return {"correct": False, "reason": f"the answer has {len(lines)} lines, expected {len(expected)}"}
    return {"correct": True, "reason": "the rubric, distance and all band counts match"}
