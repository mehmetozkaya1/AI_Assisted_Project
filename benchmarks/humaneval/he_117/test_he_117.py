from he_117 import select_words


def test_original_1():
    assert select_words('Mary had a little lamb', 4) == ['little'], 'First test error: ' + str(select_words('Mary had a little lamb', 4))


def test_original_2():
    assert select_words('Mary had a little lamb', 3) == ['Mary', 'lamb'], 'Second test error: ' + str(select_words('Mary had a little lamb', 3))
