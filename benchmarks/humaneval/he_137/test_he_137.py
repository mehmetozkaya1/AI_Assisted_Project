from he_137 import compare_one


def test_original_1():
    assert compare_one(1, 2) == 2


def test_original_2():
    assert compare_one(1, 2.5) == 2.5
