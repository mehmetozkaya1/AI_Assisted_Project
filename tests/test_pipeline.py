from pathlib import Path
from types import SimpleNamespace

import pytest

from mutant2edge.mutation.apply import mutated_source
from mutant2edge.mutation.cosmic_ray_runner import Mutant
from mutant2edge.pipeline.kill import Subject, kill_mutant
from mutant2edge.pipeline.validate import extract_code, static_check, validate_test
from mutant2edge.sandbox import summarize_failure

MODULE = Path("benchmarks/toy/calendar_utils.py")
M44 = Mutant(mutant_id="m_0044", job_id="x", module_path=MODULE.as_posix(), function="is_valid_day",
             operator="core/ReplaceComparisonOperator_Lt_LtE", line=11, col=11, occurrence=1,
             status="survived", diff="-    if day < 1:\n+    if day <= 1:\n")
HEAD = "from calendar_utils import is_valid_day\n\n"
KILLER = HEAD + "def test_first_day():\n    assert is_valid_day(1, 4) is True\n"
WEAK = HEAD + "def test_mid():\n    assert is_valid_day(15, 4) is True\n"
WRONG = HEAD + "def test_wrong():\n    assert is_valid_day(1, 4) is False\n"


@pytest.fixture(scope="module")
def subject():
    return Subject.from_module(MODULE)


def check(code, subject):
    return validate_test(code, subject_dir=subject.dir, module_file=subject.module_file,
                         mutant_source=mutated_source(subject.source, M44.operator, M44.occurrence), reruns=2)


def test_mutant_source_has_the_change(subject):
    assert "if day <= 1:" in mutated_source(subject.source, M44.operator, M44.occurrence)


def test_extract_code():
    assert extract_code("text\n```python\nx = 1\n```\nmore") == "x = 1\n"
    assert extract_code("no code here") is None


@pytest.mark.parametrize("code, stage", [
    (None, "no_code"),
    ("def test_x(:\n", "syntax"),
    ("x = 1\n", "no_test"),
    ("def test_x():\n    print(1)\n", "no_assertion"),
    ("import pytest\ndef test_x():\n    with pytest.raises(ValueError):\n        int('a')\n", None),
])
def test_static_check(code, stage):
    result = static_check(code)
    assert (result.stage if result else None) == stage


@pytest.mark.parametrize("code, stage", [
    (KILLER, "killed"),
    (WEAK, "mutant_survives"),
    (WRONG, "fails_on_original"),
    ("from calendar_utilz import is_valid_day\n\ndef test_x():\n    assert is_valid_day(1, 4)\n", "import_error"),
])
def test_validate_in_sandbox(code, stage, subject):
    assert check(code, subject).stage == stage


def test_failure_summary_has_no_timings():
    out = "x.py F\nE   assert False is True\n1 failed in 0.12s"
    assert summarize_failure(out) == "E   assert False is True"


class ScriptedLLM:
    """Returns prepared answers in order and records the prompts it got."""
    model = "fake"

    def __init__(self, answers):
        self.answers, self.prompts = list(answers), []

    def complete(self, prompt, *, prompt_version, repeat=0):
        self.prompts.append(prompt)
        return SimpleNamespace(text=self.answers.pop(0), cache_key="k", cached=False, input_tokens=1,
                               output_tokens=1, credits=0.0, latency_s=0.0, stop_reason="end_turn")


def as_answer(code):
    return f"```python\n{code}```"


def test_c1_repairs_until_killed(subject, tmp_path):
    llm = ScriptedLLM([as_answer(WEAK), as_answer(KILLER)])
    rec = kill_mutant(M44, subject, llm, reruns=1, prompts_dir=Path("prompts"))
    assert rec["killed"] and rec["n_attempts"] == 2
    assert [a["stage"] for a in rec["attempts"]] == ["mutant_survives", "killed"]
    assert "does not detect the change" in llm.prompts[1]      # repair prompt explains the problem


def test_c1_gives_up_after_budget(subject):
    llm = ScriptedLLM([as_answer(WEAK)] * 3)
    rec = kill_mutant(M44, subject, llm, max_attempts=3, reruns=1, prompts_dir=Path("prompts"))
    assert not rec["killed"] and rec["n_attempts"] == 3 and rec["final_test"] is None

@pytest.mark.parametrize("code", [
    "import inspect\nfrom calendar_utils import is_valid_day\n\ndef test_x():\n"
    "    assert 'day < 1' in inspect.getsource(is_valid_day)\n",
    "from calendar_utils import is_valid_day\n\ndef test_x():\n    assert is_valid_day.__code__.co_consts\n",
    "import calendar_utils\n\ndef test_x():\n    assert 'day' in open(calendar_utils.__file__).read()\n",
])
def test_tests_that_read_source_are_rejected(code):
    assert static_check(code).stage == "inspects_source"


SPY_RANGE = '''import builtins
from calendar_utils import is_valid_day

def test_x():
    real_range, calls = builtins.range, []
    builtins.range = lambda *a: calls.append(a) or real_range(*a)
    try:
        assert is_valid_day(1, 4)
    finally:
        builtins.range = real_range
'''
RIGGED_INT = '''from calendar_utils import is_valid_day

class Weird(int):
    def __lt__(self, other):
        return True

def test_x():
    assert is_valid_day(Weird(1), 4) is False
'''
GLOBALS = '''from calendar_utils import is_valid_day

def test_x():
    is_valid_day.__globals__["max"] = min
    assert is_valid_day(1, 4)
'''


@pytest.mark.parametrize("code", [SPY_RANGE, RIGGED_INT, GLOBALS,
                                  "from unittest import mock\n\ndef test_x():\n    assert mock\n"])
def test_tests_that_patch_internals_are_rejected(code):
    assert static_check(code).stage == "patches_internals"


def test_plain_custom_class_without_operators_is_allowed():
    code = HEAD + "class Box:\n    pass\n\ndef test_x():\n    assert is_valid_day(1, 4) is True\n"
    assert static_check(code) is None


@pytest.mark.parametrize("code, stage", [
    ("from timeparse import _interpret_as_minutes\n\ndef test_x():\n    assert _interpret_as_minutes('1', {})\n",
     "private_access"),
    ("import timeparse\n\ndef test_x():\n    assert timeparse._helper(1)\n", "private_access"),
    ("from timeparse import timeparse\n\ndef test_x():\n    for _ in range(2):\n        assert timeparse('1s') == 1\n",
     None),
])
def test_private_names_are_rejected(code, stage):
    result = static_check(code)
    assert (result.stage if result else None) == stage
