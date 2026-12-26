from he_147 import get_max_triples


def test_original_1():
    assert get_max_triples(5) == 1


def test_original_2():
    assert get_max_triples(6) == 4
