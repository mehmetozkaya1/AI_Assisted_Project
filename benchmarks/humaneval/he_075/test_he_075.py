from he_075 import is_multiply_prime


def test_original_1():
    assert is_multiply_prime(5) == False


def test_original_2():
    assert is_multiply_prime(30) == True
