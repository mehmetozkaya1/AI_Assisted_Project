from he_118 import get_closest_vowel


def test_original_1():
    assert get_closest_vowel('yogurt') == 'u'


def test_original_2():
    assert get_closest_vowel('full') == 'u'
