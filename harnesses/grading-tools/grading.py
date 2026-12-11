"""Exact grading operations on instructor-provided criteria and submissions."""

import csv
import json
import re
import unicodedata
from bisect import bisect_right
from collections import Counter
from fractions import Fraction
from functools import cache
from itertools import accumulate, count, product
from pathlib import Path

PRECEDENCE = {"OR": 1, "XOR": 2, "AND": 3}
OPERATORS = tuple(PRECEDENCE)
WORD = re.compile(r"[A-Za-z_][A-Za-z_0-9]*|[^\s]")
ROOT = Path.cwd().resolve()


def workspace_path(name):
    path = Path(name)
    resolved = (ROOT / path).resolve()
    if path.is_absolute() or not resolved.is_relative_to(ROOT):
        raise ValueError(f"path must be inside the workspace: {name}")
    return resolved


def read_csv(name):
    with workspace_path(name).open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def parse(text, variables):
    tokens = iter(WORD.findall(text))
    next_token = next(tokens, None)

    def pop():
        nonlocal next_token
        current = next_token
        next_token = next(tokens, None)
        return current

    def expression(minimum):
        token = pop()
        if token == "(":
            tree = expression(1)
            if pop() != ")":
                raise SyntaxError("expected a closing parenthesis")
        elif token == "NOT":
            tree = ("NOT", expression(4))
        elif token in variables:
            tree = (token,)
        else:
            raise SyntaxError(f"expected an operand, got {token!r}")
        while PRECEDENCE.get(next_token, 0) >= minimum:
            operator = pop()
            tree = (operator, tree, expression(PRECEDENCE[operator] + 1))
        return tree

    result = expression(1)
    if next_token is not None:
        raise SyntaxError(f"unexpected token {next_token!r}")
    return result


def edits(tree, leaves):
    operator, *children = tree
    yield ("NOT", tree)
    for leaf, binary in product(leaves, OPERATORS):
        yield (binary, leaf, tree)
        yield (binary, tree, leaf)
    if not children:
        yield from (leaf for leaf in leaves if leaf != tree)
    elif len(children) == 1:
        child = children[0]
        yield child
        for changed in edits(child, leaves):
            yield ("NOT", changed)
    else:
        left, right = children
        for binary in OPERATORS:
            if binary != operator:
                yield (binary, left, right)
        if len(left) == 1:
            yield right
        if len(right) == 1:
            yield left
        if len(left) == 3:
            inner, first, second = left
            yield (inner, first, (operator, second, right))
        if len(right) == 3:
            inner, second, third = right
            yield (inner, (operator, left, second), third)
        for changed in edits(left, leaves):
            yield (operator, changed, right)
        for changed in edits(right, leaves):
            yield (operator, left, changed)


def grade_logic(key, variables, column, responses_csv, student_column="Student"):
    if not 1 <= len(variables) <= 10 or len(set(variables)) != len(variables):
        raise ValueError("supply one to ten distinct variable names")
    leaves = tuple((name,) for name in variables)
    rows = 1 << len(variables)
    truth = (1 << rows) - 1
    masks = {
        name: sum(1 << row for row in range(rows) if row & (1 << index))
        for index, name in enumerate(variables)
    }

    @cache
    def mask(tree):
        operator, *children = tree
        if not children:
            return masks[operator]
        first = mask(children[0])
        if operator == "NOT":
            return truth ^ first
        second = mask(children[1])
        if operator == "AND":
            return first & second
        if operator == "OR":
            return first | second
        return first ^ second

    target = mask(parse(key, masks))

    @cache
    def distance(start):
        seen = {start}
        frontier = seen.copy()
        for steps in count():
            if any(mask(tree) == target for tree in frontier):
                return steps
            frontier = {neighbor for tree in frontier for neighbor in edits(tree, leaves)} - seen
            if not frontier:
                raise ValueError("no reachable repair")
            seen.update(frontier)

    lines = []
    for row in read_csv(responses_csv):
        try:
            tree = parse(row[column], masks)
        except SyntaxError:
            verdict = "fail, unreadable"
        else:
            steps = distance(tree)
            verdict = "pass" if steps == 0 else f"fail, {steps} edit{'s' if steps != 1 else ''}"
        lines.append(f"{row[student_column]}: {verdict}")
    return "\n".join(lines)


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def exact_decimal(value):
    numerator, remainder = divmod(value.numerator, value.denominator)
    digits = []
    seen = set()
    while remainder:
        if remainder in seen:
            raise ValueError(f"score {value} has no terminating decimal representation")
        seen.add(remainder)
        digit, remainder = divmod(remainder * 10, value.denominator)
        digits.append(str(digit))
    return f"{numerator}.{''.join(digits)}" if digits else str(numerator)


def score_keywords(groups, answers=None, responses_file=None, student_field="student_id", answer_field="answer"):
    if (answers is None) == (responses_file is None) or not groups or any(not group for group in groups):
        raise ValueError("provide nonempty groups and exactly one inline answer list or responses file")
    if responses_file is not None:
        suffix = Path(responses_file).suffix.lower()
        if suffix == ".json":
            rows = json.loads(workspace_path(responses_file).read_text(encoding="utf-8-sig"))
        elif suffix == ".csv":
            rows = read_csv(responses_file)
        else:
            raise ValueError("the responses file must be CSV or JSON")
        answers = [{"student": row[student_field], "answer": row[answer_field]} for row in rows]
    rules = [
        [(frozenset(map(normalize, alternative["all_of"])), frozenset(map(normalize, alternative.get("none_of", []))))
         for alternative in group]
        for group in groups
    ]
    phrases = set().union(*(terms for group in rules for alternative in group for terms in alternative))
    if "" in phrases or any(not required or required & excluded for group in rules for required, excluded in group):
        raise ValueError("alternatives need nonempty required phrases disjoint from exclusions")
    patterns = {phrase: re.compile(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)") for phrase in phrases}

    @cache
    def grade(text):
        if not text:
            return "1"
        hits = {phrase for phrase, pattern in patterns.items() if pattern.search(text)}
        matched = sum(any(required <= hits and not excluded & hits for required, excluded in group) for group in rules)
        return exact_decimal(1 + Fraction(3 * matched, len(rules)))

    return "\n".join(f"{row['student']}: {grade(normalize(row['answer']))}" for row in answers)


def score_selections(key_csv, responses_csv, output_csv):
    items = {}
    for row in read_csv(key_csv):
        if row["Status"] not in ("active", "void"):
            raise ValueError(f"invalid status for {row['Question']}")
        if row["Status"] == "active":
            correct = frozenset(row["Correct Options"].split())
            maximum = Fraction(row["Points"])
            penalty = Fraction(row["Wrong Option Deduction"])
            if not correct or maximum <= 0 or penalty < 0 or row["Question"] in items:
                raise ValueError(f"invalid scoring key for {row['Question']}")
            items[row["Question"]] = correct, maximum, penalty
    students = {}
    for row in read_csv(responses_csv):
        by_question = students.setdefault(row["Student"], {})
        if row["Question"] in by_question:
            raise ValueError(f"duplicate response for {row['Student']!r} on {row['Question']}")
        by_question[row["Question"]] = frozenset(row["Selected Options"].split())
    possible = sum(maximum for _, maximum, _ in items.values())

    @cache
    def grade(item, submitted):
        correct, maximum, penalty = items[item]
        exact = maximum * len(submitted & correct) / len(correct) - penalty * len(submitted - correct)
        return max(0, exact)

    def cents(value):
        rounded = int(value * 100 + Fraction(1, 2))
        integer, decimal = divmod(rounded, 100)
        return f"{integer}.{decimal:02d}"

    with workspace_path(output_csv).open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["Student", "Points", "Possible", "Full Credit Items"])
        for student, selections in students.items():
            scores = [grade(item, selections.get(item, frozenset())) for item in items]
            full = sum(score == spec[1] for score, spec in zip(scores, items.values()))
            writer.writerow([student, cents(sum(scores)), cents(possible), full])
    return {"rows_written": len(students), "output": output_csv}


def calibrate(responses_csv, candidates_csv, criteria, cutoffs, max_level, target_csv=None, historical_csv=None, historical_field="Grade"):
    if (target_csv is None) == (historical_csv is None):
        raise ValueError("provide a target count file or historical percentage grades")
    if max_level <= 0 or not criteria or len(set(criteria)) != len(criteria):
        raise ValueError("supply distinct criteria and a positive maximum level")
    if sorted(set(cutoffs)) != cutoffs or any(not 0 < value < 100 for value in cutoffs):
        raise ValueError("band cutoffs must be distinct increasing percentages between 0 and 100")
    size = len(cutoffs) + 1
    if target_csv is not None:
        counts = [int(row["Count"]) for row in read_csv(target_csv)]
    else:
        grouped = Counter(bisect_right(cutoffs, Fraction(row[historical_field])) for row in read_csv(historical_csv))
        counts = [grouped[band] for band in range(size)]
    if len(counts) != size or min(counts) < 0 or sum(counts) == 0:
        raise ValueError("supply a nonempty distribution of nonnegative counts, one per band")
    levels = Counter(tuple(int(row[name]) for name in criteria) for row in read_csv(responses_csv))
    total = levels.total()
    if not total or any(not 0 <= value <= max_level for row in levels for value in row):
        raise ValueError("responses must have criterion levels within the specified scale")
    # Compare cumulative proportions exactly, including when cohorts have different sizes.
    target = list(accumulate(counts))[:-1]
    reference_size = sum(counts)
    cutoffs = [value * max_level for value in cutoffs]
    evaluated = []
    for row in read_csv(candidates_csv):
        weights = [int(row[name]) for name in criteria]
        if min(weights) < 0 or sum(weights) != 100:
            raise ValueError(f"rubric weights must be nonnegative and sum to 100: {row['Rubric']}")
        actual = [0] * size
        for record, frequency in levels.items():
            band = bisect_right(cutoffs, sum(x * y for x, y in zip(record, weights)))
            actual[band] += frequency
        distance = sum(abs(Fraction(got) - Fraction(want * total, reference_size))
                       for got, want in zip(accumulate(actual), target))
        evaluated.append((distance, row["Rubric"], actual, dict(zip(criteria, weights))))
    if not evaluated:
        raise ValueError("no approved candidate rubrics")
    error, name, actual, weights = min(evaluated, key=lambda candidate: candidate[0])
    return {"rubric": name, "weights": weights, "error": str(error), "counts_in_band_order": actual}
