"""Generate -> validate -> repair loop for one surviving mutant, for configurations C1-C3.

C1  source + existing tests + mutant diff -> "write a test that kills it" (MuTAP/MutGen style)
C2  same context -> edge-case hypothesis (JSON) -> test that uses the hypothesised input
C3  C2 + equivalence triage: if the model says `likely_equivalent` in `triage_votes` hypothesis
    calls, no test is generated and the mutant goes to the triage list for manual checking.
All three share the same validation, repair prompt and attempt budget.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from mutant2edge.mutation.apply import mutated_source
from mutant2edge.mutation.cosmic_ray_runner import Mutant
from mutant2edge.pipeline.hypothesis import parse_hypothesis
from mutant2edge.pipeline.prompts import PROMPTS_DIR, load_prompt
from mutant2edge.pipeline.validate import extract_code, validate_test

STRATEGIES = ("C1", "C2", "C3")

PROBLEMS = {   # what the repair prompt tells the model, per failed validation stage
    "no_code": "Your answer did not contain a ```python code block.",
    "syntax": "The code is not valid Python.",
    "no_test": "There is no test function (its name must start with `test`).",
    "no_assertion": "The test does not assert anything.",
    "inspects_source": "The test reads or inspects source code (inspect, dis, ast, __code__, files). Test only "
                       "observable behaviour: return values and raised exceptions.",
    "patches_internals": "The test patches built-ins, globals or module attributes, uses mocks, or defines classes "
                         "that override operators. Call the public functions with ordinary input values only.",
    "private_access": "The test uses a private name (starting with `_`). Test only the public functions.",
    "import_error": "The test file could not be imported or collected by pytest.",
    "fails_on_original": "The test FAILS on the original module, so an expected value is wrong for the original code.",
    "flaky": "The test gives different results when it is run several times.",
    "mutant_survives": "The test passes on the original module AND on the mutant, so it does not detect the change.",
}


@dataclass
class Subject:
    """The module under test, as the prompts and the sandbox need it."""
    dir: Path
    module_file: str
    module_name: str
    source: str
    existing_tests: str

    @classmethod
    def from_module(cls, module_path: str | Path) -> "Subject":
        path = Path(module_path)
        tests = "\n\n".join(p.read_text(encoding="utf-8") for p in sorted(path.parent.glob("test_*.py")))
        return cls(path.parent, path.name, path.stem, path.read_text(encoding="utf-8"), tests or "# (none)")


def _call_info(resp, version: str) -> dict:
    return {"prompt_version": version, "cache_key": resp.cache_key, "cached": resp.cached, "input_tokens": resp.input_tokens, "output_tokens": resp.output_tokens, "credits": resp.credits, "latency_s": resp.latency_s, "stop_reason": resp.stop_reason}


def hypothesize(values: dict, client, *, triage: bool, triage_votes: int, repeat: int, prompts_dir: Path) -> tuple[dict | None, int, list[dict]]:
    """Ask for an edge-case hypothesis. Returns (last valid hypothesis, equivalent votes, call log).

    An unparsable answer is asked again. Without triage (C2) the first valid answer is used.
    With triage (C3) a `likely_equivalent` answer is asked again until `triage_votes` agree.
    Repeated calls get a `#k` suffix on the prompt version, so they are not served from the cache.
    """
    tpl = load_prompt("c2_hypothesis", prompts_dir)
    prompt = tpl.render(**values)
    hyp, votes, calls = None, 0, []
    for k in range(max(2, triage_votes)):
        version = tpl.version if k == 0 else f"{tpl.version}#{k}"
        resp = client.complete(prompt, prompt_version=version, repeat=repeat)
        try:
            h = parse_hypothesis(resp.text)
        except ValueError as e:
            calls.append({**_call_info(resp, version), "error": str(e), "answer": resp.text[:1000]})
            continue
        calls.append({**_call_info(resp, version), "hypothesis": h})
        hyp = h
        if h["verdict"] == "killable":
            break
        votes += 1
        if not triage or votes >= triage_votes:
            break
    return hyp, votes, calls


def generate_and_repair(task: str, template, client, subject: Subject, mutant_src: str, *, max_attempts: int, reruns: int, timeout_s: float, repeat: int, prompts_dir: Path) -> tuple[list[dict], str | None]:
    repair = load_prompt("repair", prompts_dir)
    prompt, attempts = task, []
    for n in range(1, max_attempts + 1):
        resp = client.complete(prompt, prompt_version=template.version, repeat=repeat)
        code = extract_code(resp.text)
        v = validate_test(code, subject_dir=subject.dir, module_file=subject.module_file, mutant_source=mutant_src, reruns=reruns, timeout_s=timeout_s)
        attempts.append({"attempt": n, **_call_info(resp, template.version), "stage": v.stage, "detail": v.detail, "test_code": code})
        if v.killed:
            return attempts, code
        prompt, template = repair.render(task=task, previous_test=code or resp.text, problem=PROBLEMS[v.stage], details=v.detail or "-"), repair
    return attempts, None


def kill_mutant(mutant: Mutant, subject: Subject, client, *, strategy: str = "C1", max_attempts: int = 3, reruns: int = 3, timeout_s: float = 10.0, repeat: int = 0, triage_votes: int = 2, prompts_dir: Path = PROMPTS_DIR) -> dict:
    """Run one strategy on one mutant. Returns one JSON-ready record; `status` is killed | alive | triaged."""
    if strategy not in STRATEGIES:
        raise ValueError(f"unknown strategy {strategy!r}")
    values = dict(module_name=subject.module_name, module_file=subject.module_file, source=subject.source, existing_tests=subject.existing_tests, diff=mutant.diff, mutant_id=mutant.mutant_id)
    rec = {"strategy": strategy, "mutant_id": mutant.mutant_id, "operator": mutant.operator, "line": mutant.line, "module": mutant.module_path, "repeat": repeat, "model": getattr(client, "model", None), "hypothesis": None, "equivalent_votes": 0, "hypothesis_calls": [], "attempts": [], "final_test": None}

    if strategy == "C1":
        template = load_prompt("c1_mutation", prompts_dir)
        task = template.render(**values)
    else:
        hyp, votes, calls = hypothesize(values, client, triage=strategy == "C3", triage_votes=triage_votes, repeat=repeat, prompts_dir=prompts_dir)
        rec.update(hypothesis=hyp, equivalent_votes=votes, hypothesis_calls=calls)
        if hyp is None:
            return _finish(rec, "alive")
        if strategy == "C3" and hyp["verdict"] == "likely_equivalent" and votes >= triage_votes:
            return _finish(rec, "triaged")
        template = load_prompt("c2_generate", prompts_dir)
        task = template.render(**values, category=hyp["edge_case_category"], distinguishing_input=hyp["distinguishing_input"], expected_original=hyp["expected_original"], expected_mutant=hyp["expected_mutant"], reasoning=hyp["reasoning"])

    mutant_src = mutated_source(subject.source, mutant.operator, mutant.occurrence)
    attempts, final_test = generate_and_repair(task, template, client, subject, mutant_src, max_attempts=max_attempts, reruns=reruns, timeout_s=timeout_s, repeat=repeat, prompts_dir=prompts_dir)
    rec.update(attempts=attempts, final_test=final_test)
    return _finish(rec, "killed" if final_test else "alive")


def _finish(rec: dict, status: str) -> dict:
    """Add status and cost totals. Tokens count every call (also cached ones: that is the method's cost);
    credits_spent counts only what this run actually paid."""
    calls = rec["hypothesis_calls"] + rec["attempts"]
    rec.update(status=status, killed=status == "killed", n_attempts=len(rec["attempts"]), llm_calls=len(calls), input_tokens=sum(c["input_tokens"] for c in calls), output_tokens=sum(c["output_tokens"] for c in calls), credits_spent=round(sum(c["credits"] for c in calls), 4))
    return rec