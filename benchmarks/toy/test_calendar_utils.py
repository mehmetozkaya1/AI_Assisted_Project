from calendar_utils import is_valid_day

def test_normal_day():
    assert is_valid_day(15, 6) is True


def test_invalid_month():
    assert is_valid_day(10, 13) is False


def test_negative_day():
    assert is_valid_day(-3, 5) is False