from he_040 import triples_sum_to_zero


def test_original_1():
    assert triples_sum_to_zero([1, 3, 5, 0]) == False


def test_original_2():
    assert triples_sum_to_zero([1, 3, 5, -1]) == False
