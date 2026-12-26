from he_081 import numerical_letter_grade


def test_original_1():
    assert numerical_letter_grade([4.0, 3, 1.7, 2, 3.5]) == ['A+', 'B', 'C-', 'C', 'A-']


def test_original_2():
    assert numerical_letter_grade([1.2]) == ['D+']
