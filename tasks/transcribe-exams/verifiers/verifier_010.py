from exam import check_file, expected_file

EXPECTED = expected_file("010", 10, 14)


def check(run):
    return check_file(run, EXPECTED)
