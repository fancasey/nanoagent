from exam import check_file, expected_file

EXPECTED = expected_file("007", 11, 11)


def check(run):
    return check_file(run, EXPECTED)
