from he_006 import parse_nested_parens


def test_original_1():
    assert parse_nested_parens('(()()) ((())) () ((())()())') == [2, 3, 1, 3]


def test_original_2():
    assert parse_nested_parens('() (()) ((())) (((())))') == [1, 2, 3, 4]
