"""Generate -> validate -> repair loop for one surviving mutant (configuration C1).

C1 = MuTAP/MutGen-style prompt: source + existing tests + mutant diff, "write a test that kills it".
C2/C3 will add the edge-case hypothesis step in front of the same loop.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from mutant2edge.mutation.apply import mutated_source
from mutant2edge.mutation.cosmic_ray_runner import Mutant
from mutant2edge.pipeline.prompts import PROMPTS_DIR, load_prompt
from mutant2edge.pipeline.validate import extract_code, validate_test

PROBLEMS = {   # what the repair prompt tells the model, per failed validation stage
    "no_code": "Your answer did not contain a ```python code block.",
    "syntax": "The code is not valid Python.",
    "no_test": "There is no test function (its name must start with `test`).",
    "no_assertion": "The test does not assert anything.",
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


def kill_mutant_c1(mutant: Mutant, subject: Subject, client, *, max_attempts: int = 3, reruns: int = 3,
                   timeout_s: float = 10.0, repeat: int = 0, prompts_dir: Path = PROMPTS_DIR) -> dict:
    """Try up to `max_attempts` times (1 generation + repairs). Returns one JSON-ready record."""
    first, repair = load_prompt("c1_mutation", prompts_dir), load_prompt("repair", prompts_dir)
    mutant_src = mutated_source(subject.source, mutant.operator, mutant.occurrence)
    task = first.render(module_name=subject.module_name, module_file=subject.module_file, source=subject.source,
                        existing_tests=subject.existing_tests, diff=mutant.diff, mutant_id=mutant.mutant_id)
    prompt, template = task, first
    attempts, final_test = [], None

    for n in range(1, max_attempts + 1):
        resp = client.complete(prompt, prompt_version=template.version, repeat=repeat)
        code = extract_code(resp.text)
        v = validate_test(code, subject_dir=subject.dir, module_file=subject.module_file,
                          mutant_source=mutant_src, reruns=reruns, timeout_s=timeout_s)
        attempts.append({"attempt": n, "prompt_version": template.version, "cache_key": resp.cache_key,
                         "cached": resp.cached, "input_tokens": resp.input_tokens,
                         "output_tokens": resp.output_tokens, "credits": resp.credits,
                         "latency_s": resp.latency_s, "stop_reason": resp.stop_reason,
                         "stage": v.stage, "detail": v.detail, "test_code": code})
        if v.killed:
            final_test = code
            break
        prompt, template = repair.render(task=task, previous_test=code or resp.text, problem=PROBLEMS[v.stage],
                                         details=v.detail or "-"), repair

    return {"strategy": "C1", "mutant_id": mutant.mutant_id, "operator": mutant.operator, "line": mutant.line,
            "module": mutant.module_path, "repeat": repeat, "model": getattr(client, "model", None),
            "killed": final_test is not None, "n_attempts": len(attempts), "final_test": final_test,
            "attempts": attempts}