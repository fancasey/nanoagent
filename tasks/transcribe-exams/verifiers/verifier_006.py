from exam import check_file, expected_file

EXPECTED = expected_file("006", 6, 9)


def check(run):
    return check_file(run, EXPECTED)
