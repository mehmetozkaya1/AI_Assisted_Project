from he_143 import words_in_sentence


def test_original_1():
    assert words_in_sentence('This is a test') == 'is'


def test_original_2():
    assert words_in_sentence('lets go for swimming') == 'go for'
