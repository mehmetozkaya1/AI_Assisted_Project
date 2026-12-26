from he_080 import is_happy


def test_original_1():
    assert is_happy('a') == False, 'a'


def test_original_2():
    assert is_happy('aa') == False, 'aa'
