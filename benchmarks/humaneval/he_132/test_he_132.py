from he_132 import is_nested


def test_original_1():
    assert is_nested('[[]]') == True, 'This prints if this assert fails 1 (good for debugging!)'


def test_original_2():
    assert is_nested('[]]]]]]][[[[[]') == False
