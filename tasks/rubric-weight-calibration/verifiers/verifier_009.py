from calibration import check_answer, solve

EXPECTED = solve("009")


def check(run):
    return check_answer(run, EXPECTED)
