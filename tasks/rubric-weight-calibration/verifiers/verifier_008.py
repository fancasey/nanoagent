from calibration import check_answer, solve

EXPECTED = solve("008")


def check(run):
    return check_answer(run, EXPECTED)
