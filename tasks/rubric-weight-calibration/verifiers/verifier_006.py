from calibration import check_answer, solve

EXPECTED = solve("006")


def check(run):
    return check_answer(run, EXPECTED)
