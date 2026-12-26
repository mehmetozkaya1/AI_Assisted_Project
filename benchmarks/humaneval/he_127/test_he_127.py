from he_127 import intersection


def test_original_1():
    assert intersection((1, 2), (2, 3)) == 'NO'


def test_original_2():
    assert intersection((-1, 1), (0, 4)) == 'NO'
