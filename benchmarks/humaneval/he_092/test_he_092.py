from he_092 import any_int


def test_original_1():
    assert any_int(2, 3, 1) == True, 'This prints if this assert fails 1 (good for debugging!)'


def test_original_2():
    assert any_int(2.5, 2, 3) == False, 'This prints if this assert fails 2 (good for debugging!)'
