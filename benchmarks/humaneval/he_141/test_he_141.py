from he_141 import file_name_check


def test_original_1():
    assert file_name_check('example.txt') == 'Yes'


def test_original_2():
    assert file_name_check('1example.dll') == 'No'
