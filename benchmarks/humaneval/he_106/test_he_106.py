from he_106 import f


def test_original_1():
    assert f(5) == [1, 2, 6, 24, 15]


def test_original_2():
    assert f(7) == [1, 2, 6, 24, 15, 720, 28]
