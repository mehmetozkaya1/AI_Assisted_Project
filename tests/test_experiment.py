import copy
import json
import re
from types import SimpleNamespace

import pytest

from mutant2edge.config import load_config
from mutant2edge.experiments.runner import Experiment, draw_sample, read_jsonl
from test_hypothesis import hyp_answer
from test_pipeline import KILLER, M44, as_answer
from test_suite import M47, M54

C0_SUITE = "from calendar_utils import is_valid_day\n\ndef test_zero():\n    assert is_valid_day(0, 4) is False\n"
KILL_54 = "from calendar_utils import is_valid_day\n\ndef test_last():\n    assert is_valid_day(31, 1) is True\n"
NAME_RULE = re.compile(r"Name the function `test_mutant_(m_\d+)")


class SmartLLM:
    """Answers by prompt type: C0 suite kills m_0047; per-mutant prompts get a killing test; 1 credit per call."""
    model, effort = "fake", None

    def __init__(self):
        self.stats = SimpleNamespace(credits=0.0)
        self.calls = 0

    def fork(self):
        return SmartLLM()

    def complete(self, prompt, *, prompt_version, repeat=0):
        self.calls += 1
        self.stats.credits += 1.0
        if "high line and branch coverage" in prompt:
            text = as_answer(C0_SUITE)
        elif "Do not write the test yet" in prompt:
            text = hyp_answer()
        else:
            text = as_answer({"m_0044": KILLER, "m_0054": KILL_54}[NAME_RULE.search(prompt).group(1)])
        return SimpleNamespace(text=text, cache_key="k", cached=False, input_tokens=1, output_tokens=1,
                               credits=1.0, latency_s=0.0, stop_reason="end_turn")


@pytest.fixture
def setup(tmp_path):
    mutants = tmp_path / "mutants"
    mutants.mkdir()
    with (mutants / "toy.jsonl").open("w", encoding="utf-8") as f:
        for m in (M44, M47, M54):
            f.write(json.dumps(m.to_dict()) + "\n")
    cfg = copy.deepcopy(load_config())
    cfg["experiment"].update(sample_per_subject=5, sample_seed=1, credit_limit=100)
    cfg["validation"]["reruns_for_flakiness"] = 1
    return cfg, mutants, tmp_path / "out"


def make(cfg, mutants, out, llm):
    return Experiment("t", cfg, llm, mutants_dir=mutants, out_root=out, strategies=("C0", "C1", "C2", "C3"))


def test_sample_is_reproducible_and_capped(setup):
    _, mutants, _ = setup
    assert draw_sample(mutants, 2, 7) == draw_sample(mutants, 2, 7)
    assert len(draw_sample(mutants, 2, 7)["toy"]) == 2


def test_full_protocol_on_toy(setup):
    cfg, mutants, out = setup
    llm = SmartLLM()
    make(cfg, mutants, out, llm).run([0])
    runs = {r["strategy"]: r for r in read_jsonl(out / "t" / "runs.jsonl")}
    assert runs["C0"]["killed"] == {"m_0047": ["test_zero"]}
    for s in ("C1", "C2", "C3"):
        assert runs[s]["n_killed"] == 3 and runs[s]["alive"] == []
        assert runs[s]["killed"]["m_0047"] == "C0" and runs[s]["killed"]["m_0044"] == "round 1"
    assert runs["C1"]["credits_spent"] == 2 and runs["C2"]["credits_spent"] == 4    # C2: hypothesis + test
    meta = json.loads((out / "t" / "meta.json").read_text())
    assert meta["model"] == "fake" and "git_commit" in meta


def test_resume_skips_finished_units(setup):
    cfg, mutants, out = setup
    make(cfg, mutants, out, SmartLLM()).run([0])
    again = SmartLLM()
    make(cfg, mutants, out, again).run([0])
    assert again.calls == 0


def test_parallel_workers_give_same_results(setup):
    cfg, mutants, out = setup
    exp = make(cfg, mutants, out, SmartLLM())
    exp.run([0, 1], workers=2)
    runs = read_jsonl(out / "t" / "runs.jsonl")
    assert len(runs) == 8                                   # 2 repeats x 4 strategies, no lost lines
    for r in runs:
        assert r["n_killed"] == (1 if r["strategy"] == "C0" else 3)
        assert r["credits_spent"] == {"C0": 1, "C1": 2, "C2": 4, "C3": 4}[r["strategy"]]
    assert exp.spent() == 2 * (1 + 2 + 4 + 4)               # credits of all worker clients are counted


def test_stops_at_credit_limit(setup):
    cfg, mutants, out = setup
    cfg["experiment"]["credit_limit"] = 2
    llm = SmartLLM()
    make(cfg, mutants, out, llm).run([0])
    strategies = [r["strategy"] for r in read_jsonl(out / "t" / "runs.jsonl")]
    assert strategies == ["C0"] and llm.stats.credits <= 3
