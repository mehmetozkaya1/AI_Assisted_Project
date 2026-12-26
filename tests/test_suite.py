from pathlib import Path

import pytest

from mutant2edge.mutation.cosmic_ray_runner import Mutant
from mutant2edge.pipeline.c0 import run_c0
from mutant2edge.pipeline.kill import Subject
from mutant2edge.pipeline.suite import drop_tests, evaluate_suite
from test_pipeline import M44, MODULE, ScriptedLLM, as_answer

M47 = Mutant(mutant_id="m_0047", job_id="x", module_path=MODULE.as_posix(), function="is_valid_day",
             operator="core/NumberReplacer", line=11, col=13, occurrence=21, status="survived", diff="")
M54 = Mutant(mutant_id="m_0054", job_id="x", module_path=MODULE.as_posix(), function="is_valid_day",
             operator="core/ReplaceComparisonOperator_LtE_Lt", line=13, col=15, occurrence=0, status="survived",
             diff="")
TARGETS = [M44, M47, M54]

SUITE = '''from calendar_utils import is_valid_day

def test_first_day():
    assert is_valid_day(1, 4) is True        # kills m_0044 (day <= 1)

def test_day_zero():
    assert is_valid_day(0, 4) is False       # kills m_0047 (day < 0)

def test_wrong_expectation():
    assert is_valid_day(15, 4) is False      # fails on the original -> dropped

def test_no_assert():
    is_valid_day(3, 3)                       # no assertion -> dropped
'''


@pytest.fixture(scope="module")
def subject():
    return Subject.from_module(MODULE)


def evaluate(code, subject, reruns=2):
    return evaluate_suite(code, subject.dir, subject.module_file, subject.source, TARGETS, reruns=reruns)


def test_drop_tests_removes_only_named_functions():
    code = drop_tests(SUITE, {"test_day_zero"})
    assert "test_day_zero" not in code and "test_first_day" in code


def test_suite_keeps_passing_tests_and_builds_kill_matrix(subject):
    res = evaluate(SUITE, subject)
    assert res.error is None and res.n_tests == 4 and res.n_kept == 2
    assert res.dropped == {"test_no_assert": "no_assertion", "test_wrong_expectation": "fails_on_original"}
    assert res.killed == {"m_0044": ["test_first_day"], "m_0047": ["test_day_zero"]}
    assert res.alive == ["m_0054"]


def test_import_error_stops_before_mutants(subject):
    res = evaluate("from nowhere import x\n\ndef test_a():\n    assert x\n", subject)
    assert res.error == "import_error" and res.alive == ["m_0044", "m_0047", "m_0054"]


def test_c0_repairs_a_broken_file(subject):
    llm = ScriptedLLM(["no code, sorry", as_answer(SUITE)])
    rec = run_c0(subject, TARGETS, llm, reruns=1)
    assert [a["stage"] for a in rec["attempts"]] == ["no_code", "ok"]
    assert rec["n_killed"] == 2 and rec["n_targets"] == 3


XFAIL_SUITE = '''import pytest
import calendar_utils

@pytest.mark.xfail(strict=True)
def test_0():
    assert calendar_utils.is_valid_day(1, 4) is False    # expected to fail on the original
'''


def test_xfail_counts_as_assertion_and_kills_when_it_passes(subject):
    res = evaluate(XFAIL_SUITE, subject)
    assert res.dropped == {} and res.n_kept == 1
    assert list(res.killed) == ["m_0044"]      # on m_0044 the call returns False -> strict XPASS -> failure


def test_suite_drops_tests_that_read_source(subject):
    code = SUITE + "\n\nimport inspect\n\ndef test_peek():\n    assert 'day' in inspect.getsource(is_valid_day)\n"
    res = evaluate(code, subject)
    assert res.dropped["test_peek"] == "inspects_source" and "m_0044" in res.killed


def test_suite_drops_tests_using_rigged_classes(subject):
    code = SUITE + "\n\nclass Weird(int):\n    def __lt__(self, o):\n        return True\n\n" \
                   "def test_rigged():\n    assert is_valid_day(Weird(5), 4) is False\n"
    res = evaluate(code, subject)
    assert res.dropped["test_rigged"] == "patches_internals"
