from grading import check as check_answer, solve

EXPECTED = solve("010", 1)


def check(run):
    return check_answer(run, EXPECTED)
