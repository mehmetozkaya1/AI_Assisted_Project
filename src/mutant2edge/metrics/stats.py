"""Statistics for paired strategy comparisons (CLAUDE.md §6): Wilcoxon signed-rank test and Vargha-Delaney A12."""
from __future__ import annotations

from collections.abc import Sequence


def a12(x: Sequence[float], y: Sequence[float]) -> float | None:
    """Vargha-Delaney A12: probability that a value from x is larger than one from y (ties count half).
    0.5 = no difference; > 0.5 = x tends to be larger."""
    if not x or not y:
        return None
    wins = sum((a > b) + 0.5 * (a == b) for a in x for b in y)
    return wins / (len(x) * len(y))


def a12_magnitude(a: float | None) -> str:
    """Thresholds of Vargha and Delaney (2000), applied to |A12 - 0.5|."""
    if a is None:
        return ""
    d = abs(a - 0.5)
    return "negligible" if d < 0.06 else "small" if d < 0.14 else "medium" if d < 0.21 else "large"


def wilcoxon_paired(x: Sequence[float], y: Sequence[float]) -> dict:
    """Two-sided Wilcoxon signed-rank test on paired values. Pairs with zero difference are dropped
    (zero_method='wilcox'); if every pair is tied, there is nothing to test and p = 1."""
    from scipy.stats import wilcoxon

    if len(x) != len(y):
        raise ValueError("paired samples must have the same length")
    diffs = [a - b for a, b in zip(x, y)]
    nonzero = sum(d != 0 for d in diffs)
    res = {"n_pairs": len(diffs), "n_nonzero": nonzero, "x_better": sum(d > 0 for d in diffs),
           "y_better": sum(d < 0 for d in diffs), "statistic": None, "p_value": 1.0}
    if nonzero:
        r = wilcoxon(x, y, zero_method="wilcox", alternative="two-sided")
        res.update(statistic=float(r.statistic), p_value=float(r.pvalue))
    return res
