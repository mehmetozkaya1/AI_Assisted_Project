import json
from pathlib import Path

import pytest

from mutant2edge.pipeline.hypothesis import parse_hypothesis
from mutant2edge.pipeline.kill import Subject, kill_mutant
from mutant2edge.pipeline.prompts import load_prompt
from test_pipeline import KILLER, M44, MODULE, WEAK, ScriptedLLM, as_answer


def hyp_answer(verdict="killable", category="boundary", **extra):
    h = {"mutant_id": "m_0044", "verdict": verdict, "edge_case_category": category,
         "distinguishing_input": "is_valid_day(1, 4)", "expected_original": "True",
         "expected_mutant": "False", "reasoning": "day == 1 is the boundary", **extra}
    return f"```json\n{json.dumps(h)}\n```"


@pytest.fixture(scope="module")
def subject():
    return Subject.from_module(MODULE)


def test_parse_valid_hypothesis():
    h = parse_hypothesis("Here it is:\n" + hyp_answer())
    assert h["verdict"] == "killable" and h["distinguishing_input"] == "is_valid_day(1, 4)"


def test_parse_accepts_bare_json_and_unknown_category():
    h = parse_hypothesis(hyp_answer(category="weird").replace("```json", "").replace("```", ""))
    assert h["edge_case_category"] == "other"


@pytest.mark.parametrize("text", ["no json here", '```json\n{"verdict": "killable"}\n```',
                                  hyp_answer(verdict="maybe")])
def test_parse_rejects_bad_answers(text):
    with pytest.raises(ValueError):
        parse_hypothesis(text)


def test_all_prompts_share_the_same_context():
    """C1 and C2 must see exactly the same source/tests/diff text, so only the strategy differs."""
    marker = "```diff\n$diff\n```\n"
    heads = {name: load_prompt(name).text.split(marker)[0]
             for name in ("c1_mutation", "c2_hypothesis", "c2_generate")}
    assert len(set(heads.values())) == 1


def test_c2_uses_the_hypothesis_in_the_test_prompt(subject):
    llm = ScriptedLLM([hyp_answer(), as_answer(KILLER)])
    rec = kill_mutant(M44, subject, llm, strategy="C2", reruns=1)
    assert rec["status"] == "killed" and rec["hypothesis"]["edge_case_category"] == "boundary"
    assert "distinguishing input: is_valid_day(1, 4)" in llm.prompts[1]
    assert "test_mutant_m_0044_boundary" in llm.prompts[1]
    assert rec["llm_calls"] == 2


def test_unparsable_hypothesis_is_asked_again(subject):
    llm = ScriptedLLM(["sorry, no idea", hyp_answer(), as_answer(KILLER)])
    rec = kill_mutant(M44, subject, llm, strategy="C2", reruns=1)
    assert rec["status"] == "killed" and len(rec["hypothesis_calls"]) == 2
    assert "error" in rec["hypothesis_calls"][0]


def test_c2_still_tries_a_test_when_model_says_equivalent(subject):
    llm = ScriptedLLM([hyp_answer(verdict="likely_equivalent"), as_answer(WEAK)])
    rec = kill_mutant(M44, subject, llm, strategy="C2", max_attempts=1, reruns=1)
    assert rec["status"] == "alive" and rec["n_attempts"] == 1


def test_c3_triages_after_two_equivalent_votes(subject):
    llm = ScriptedLLM([hyp_answer(verdict="likely_equivalent")] * 2)
    rec = kill_mutant(M44, subject, llm, strategy="C3", triage_votes=2)
    assert rec["status"] == "triaged" and rec["equivalent_votes"] == 2 and rec["n_attempts"] == 0


def test_c3_second_vote_can_overrule(subject):
    llm = ScriptedLLM([hyp_answer(verdict="likely_equivalent"), hyp_answer(), as_answer(KILLER)])
    rec = kill_mutant(M44, subject, llm, strategy="C3", triage_votes=2, reruns=1)
    assert rec["status"] == "killed" and rec["equivalent_votes"] == 1