from he_125 import split_words


def test_original_1():
    assert split_words('Hello world!') == ['Hello', 'world!']


def test_original_2():
    assert split_words('Hello,world!') == ['Hello', 'world!']
