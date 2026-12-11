import csv

from grades import FILES, check_answer, lines, rubric

with (FILES / "010" / "answers.csv").open(newline="", encoding="utf-8") as file:
    ANSWERS = [(row["student_id"], row["answer"]) for row in csv.DictReader(file)]

EXPECTED = lines(ANSWERS, rubric(["binary search"], ["sorted", "ascending"], ["midpoint", "middle"], ["halve", ["discard", "half"]]))


def check(run):
    return check_answer(run, EXPECTED)
