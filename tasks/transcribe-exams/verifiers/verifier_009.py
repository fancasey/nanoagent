from exam import check_file, expected_file

EXPECTED = expected_file("009", 21, 23)


def check(run):
    return check_file(run, EXPECTED)
