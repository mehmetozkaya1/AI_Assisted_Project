from he_119 import match_parens


def test_original_1():
    assert match_parens(['()(', ')']) == 'Yes'


def test_original_2():
    assert match_parens([')', ')']) == 'No'
