from he_095 import check_dict_case


def test_original_1():
    assert check_dict_case({'p': 'pineapple', 'b': 'banana'}) == True, 'First test error: ' + str(check_dict_case({'p': 'pineapple', 'b': 'banana'}))


def test_original_2():
    assert check_dict_case({'p': 'pineapple', 'A': 'banana', 'B': 'banana'}) == False, 'Second test error: ' + str(check_dict_case({'p': 'pineapple', 'A': 'banana', 'B': 'banana'}))
