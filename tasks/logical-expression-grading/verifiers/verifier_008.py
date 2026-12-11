from grading import check as check_answer, solve

EXPECTED = solve("008", 1)


def check(run):
    return check_answer(run, EXPECTED)
