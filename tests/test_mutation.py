from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from mutant2edge.metrics.score import mutation_score
from mutant2edge.mutation.cosmic_ray_runner import clean_diff, status_of, to_records


def spec(line, col, op="core/X", occ=0):
    return NS(module_path=Path("pkg/mod.py"), operator_name=op, occurrence=occ,
              start_pos=(line, col), end_pos=(line, col + 1), definition_name="f")


def result(test="survived", worker="normal", diff="--- mutation diff ---\n--- a\\pkg\\mod.py\n+++ b\\pkg\\mod.py\n-x\n+y"):
    return NS(test_outcome=NS(value=test), worker_outcome=NS(value=worker), diff=diff)


def item(job, sp):
    return NS(job_id=job, mutations=(sp,))


def test_ids_are_stable_and_ordered_by_position():
    pairs = [(item("b", spec(9, 0)), result()), (item("a", spec(3, 4)), result("killed"))]
    ms = to_records(pairs)
    assert [m.mutant_id for m in ms] == ["m_0001", "m_0002"]
    assert [m.job_id for m in ms] == ["a", "b"]
    assert ms[0].status == "killed" and ms[1].status == "survived"
    assert to_records(list(reversed(pairs))) == ms


def test_clean_diff_drops_header_and_backslashes():
    d = clean_diff(result().diff)
    assert d.splitlines()[0] == "--- a/pkg/mod.py"
    assert "mutation diff" not in d


def test_status_of_worker_error_and_pending():
    assert status_of(None) == "pending"
    assert status_of(result(worker="abnormal")) == "abnormal"


def test_mutation_score():
    statuses = ["killed"] * 6 + ["survived"] * 4 + ["incompetent"]
    assert mutation_score(statuses) == pytest.approx(0.6)
    assert mutation_score(statuses, n_equivalent=2) == pytest.approx(0.75)
    assert mutation_score([]) is None
    with pytest.raises(ValueError):
        mutation_score(statuses, n_equivalent=5)