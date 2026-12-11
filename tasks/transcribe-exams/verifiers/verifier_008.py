from exam import check_file, expected_file

EXPECTED = expected_file("008", 19, 21)


def check(run):
    return check_file(run, EXPECTED)
