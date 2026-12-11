import csv
import io
from fractions import Fraction
from pathlib import Path

FILES = Path(__file__).resolve().parent.parent / "use-cases/files"
HEADER = ["Student", "Points", "Possible", "Full Credit Items"]


def read(path):
    with path.open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def points_text(value):
    # Round the rational total directly in cents, avoiding rounding at the item level.
    cents = value * 100 + Fraction(1, 2)
    whole, decimal = divmod(cents.numerator // cents.denominator, 100)
    return f"{whole}.{decimal:02d}"


def solve(case):
    folder = FILES / case
    key = {
        row["Question"]: (set(row["Correct Options"].split()), Fraction(row["Points"]), Fraction(row["Wrong Option Deduction"]))
        for row in read(folder / "key.csv") if row["Status"] == "active"
    }
    submissions = {}
    for row in read(folder / "responses.csv"):
        submissions.setdefault(row["Student"], {})[row["Question"]] = set(row["Selected Options"].split())
    possible = sum(points for _, points, _ in key.values())
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(HEADER)
    for student, responses in submissions.items():
        total = full = 0
        for question, (correct, points, deduction) in key.items():
            selected = responses.get(question, set())
            score = max(0, points * len(correct & selected) / len(correct) - deduction * len(selected - correct))
            total += score
            full += score == points
        writer.writerow([student, points_text(total), points_text(possible), full])
    return {"grades.csv": output.getvalue()}


def check_file(run, expected):
    path = Path(run) / "workspace/grades.csv"
    try:
        with path.open(newline="", encoding="utf-8-sig") as file:
            actual = [[cell.strip() for cell in row] for row in csv.reader(file) if any(cell.strip() for cell in row)]
    except (OSError, UnicodeError, csv.Error) as error:
        return {"correct": False, "reason": f"could not read grades.csv: {error}"}
    target = list(csv.reader(io.StringIO(expected["grades.csv"])))
    for index, (got, want) in enumerate(zip(actual, target), 1):
        if got != want:
            return {"correct": False, "reason": f"row {index} is {','.join(got)!r}, expected {','.join(want)!r}"}
    if len(actual) != len(target):
        return {"correct": False, "reason": f"grades.csv has {len(actual)} rows, expected {len(target)}"}
    return {"correct": True, "reason": "all student grades match"}
