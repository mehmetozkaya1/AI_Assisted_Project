import pytest

from mutant2edge.metrics.stats import a12, a12_magnitude, wilcoxon_paired


def test_a12_extremes_and_ties():
    assert a12([2, 3], [0, 1]) == 1.0
    assert a12([0, 1], [2, 3]) == 0.0
    assert a12([1, 1], [1, 1]) == 0.5
    assert a12([1, 2], [1]) == 0.75          # one tie (0.5) + one win (1) over 2 pairs
    assert a12([], [1]) is None


@pytest.mark.parametrize("value, label", [(0.5, "negligible"), (0.58, "small"), (0.30, "medium"),
                                          (0.95, "large"), (None, "")])
def test_a12_magnitude(value, label):
    assert a12_magnitude(value) == label


def test_wilcoxon_all_ties_gives_p_one():
    r = wilcoxon_paired([0.5, 1.0, 0.0], [0.5, 1.0, 0.0])
    assert r["p_value"] == 1.0 and r["n_nonzero"] == 0 and r["statistic"] is None


def test_wilcoxon_clear_difference():
    x = [1.0] * 10
    y = [0.0] * 8 + [1.0, 1.0]
    r = wilcoxon_paired(x, y)
    assert r["n_nonzero"] == 8 and r["x_better"] == 8 and r["y_better"] == 0
    assert r["p_value"] < 0.01


def test_wilcoxon_needs_pairs():
    with pytest.raises(ValueError):
        wilcoxon_paired([1, 2], [1])
