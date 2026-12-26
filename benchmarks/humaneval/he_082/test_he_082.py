from he_082 import prime_length


def test_original_1():
    assert prime_length('Hello') == True


def test_original_2():
    assert prime_length('abcdcba') == True
