from he_123 import get_odd_collatz


def test_original_1():
    assert get_odd_collatz(14) == [1, 5, 7, 11, 13, 17]


def test_original_2():
    assert get_odd_collatz(5) == [1, 5]
