from calendar_utils import is_valid_day

def test_typical_day():
    assert is_valid_day(15, 6)

def test_bad_month():
    assert not is_valid_day(10, 13)