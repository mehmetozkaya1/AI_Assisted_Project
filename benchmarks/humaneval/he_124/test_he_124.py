from he_124 import valid_date


def test_original_1():
    assert valid_date('03-11-2000') == True


def test_original_2():
    assert valid_date('15-01-2012') == False
