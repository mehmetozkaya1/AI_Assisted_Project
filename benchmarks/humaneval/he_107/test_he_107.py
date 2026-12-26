from he_107 import even_odd_palindrome


def test_original_1():
    assert even_odd_palindrome(123) == (8, 13)


def test_original_2():
    assert even_odd_palindrome(12) == (4, 6)
