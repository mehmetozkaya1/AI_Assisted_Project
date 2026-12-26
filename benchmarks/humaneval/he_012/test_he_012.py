from he_012 import longest


def test_original_1():
    assert longest([]) == None


def test_original_2():
    assert longest(['x', 'y', 'z']) == 'x'
