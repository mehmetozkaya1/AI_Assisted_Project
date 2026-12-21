"""Mutation score as defined in CLAUDE.md section 6."""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable


def mutation_score(statuses: Iterable[str], n_equivalent: int = 0) -> float | None:
    """killed / (total - confirmed equivalent). Incompetent mutants are left out of total.

    Returns None when there is nothing to score.
    """
    counts = Counter(s for s in statuses if s != "incompetent")
    total = sum(counts.values()) - n_equivalent
    if n_equivalent < 0 or n_equivalent > counts["survived"]:
        raise ValueError("equivalent mutants must be a subset of the surviving ones")
    return None if total <= 0 else counts["killed"] / total