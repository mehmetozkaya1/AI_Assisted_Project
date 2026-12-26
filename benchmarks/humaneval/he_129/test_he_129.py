from he_129 import minPath


def test_original_1():
    assert minPath([[1, 2, 3], [4, 5, 6], [7, 8, 9]], 3) == [1, 2, 1]


def test_original_2():
    assert minPath([[5, 9, 3], [4, 1, 6], [7, 8, 2]], 1) == [1]
