from he_110 import exchange


def test_original_1():
    assert exchange([1, 2, 3, 4], [1, 2, 3, 4]) == 'YES'


def test_original_2():
    assert exchange([1, 2, 3, 4], [1, 5, 3, 4]) == 'NO'
