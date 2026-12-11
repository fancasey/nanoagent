import csv

from grades import FILES, check_answer, lines, rubric

with (FILES / "009" / "answers.csv").open(newline="", encoding="utf-8") as file:
    ANSWERS = [(row["student_id"], row["answer"]) for row in csv.DictReader(file)]

EXPECTED = lines(ANSWERS, rubric(["shared lock"], ["exclusive lock"], [(["deadlock"], ["deadlock free"])], ["rollback", ["abort", "transaction"]]))


def check(run):
    return check_answer(run, EXPECTED)
