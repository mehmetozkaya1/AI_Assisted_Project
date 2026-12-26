from he_140 import fix_spaces


def test_original_1():
    assert fix_spaces('Example') == 'Example', 'This prints if this assert fails 1 (good for debugging!)'


def test_original_2():
    assert fix_spaces('Mudasir Hanif ') == 'Mudasir_Hanif_', 'This prints if this assert fails 2 (good for debugging!)'
