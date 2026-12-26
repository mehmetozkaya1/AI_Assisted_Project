from he_111 import histogram


def test_original_1():
    assert histogram('a b b a') == {'a': 2, 'b': 2}, 'This prints if this assert fails 1 (good for debugging!)'


def test_original_2():
    assert histogram('a b c a b') == {'a': 2, 'b': 2}, 'This prints if this assert fails 2 (good for debugging!)'
