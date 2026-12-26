from he_099 import closest_integer


def test_original_1():
    assert closest_integer('10') == 10, 'Test 1'


def test_original_2():
    assert closest_integer('14.5') == 15, 'Test 2'
