"""C0: coverage-oriented LLM baseline. One test file per module, no mutant information.

The file is evaluated against the module's surviving mutants with the same suite evaluator as Pynguin.
Only file-level problems (no code, syntax, no tests, import error) trigger a repair call; single
failing tests are dropped, not repaired.
"""
from __future__ import annotations

from pathlib import Path

from mutant2edge.mutation.cosmic_ray_runner import Mutant
from mutant2edge.pipeline.kill import PROBLEMS, Subject, _call_info
from mutant2edge.pipeline.prompts import PROMPTS_DIR, load_prompt
from mutant2edge.pipeline.suite import evaluate_suite
from mutant2edge.pipeline.validate import extract_code


def run_c0(subject: Subject, mutants: list[Mutant], client, *, max_attempts: int = 3, reruns: int = 3,
           timeout_s: float = 30.0, repeat: int = 0, prompts_dir: Path = PROMPTS_DIR) -> dict:
    template, repair = load_prompt("c0_coverage", prompts_dir), load_prompt("repair", prompts_dir)
    task = template.render(module_name=subject.module_name, module_file=subject.module_file,
                           source=subject.source, existing_tests=subject.existing_tests)
    prompt, calls, res, code = task, [], None, None
    for n in range(1, max_attempts + 1):
        resp = client.complete(prompt, prompt_version=template.version, repeat=repeat)
        code = extract_code(resp.text)
        res = evaluate_suite(code, subject.dir, subject.module_file, subject.source, mutants,
                             reruns=reruns, timeout_s=timeout_s)
        calls.append({"attempt": n, **_call_info(resp, template.version), "stage": res.error or "ok",
                      "detail": res.error_detail})
        if res.error is None:
            break
        prompt, template = repair.render(task=task, previous_test=code or resp.text, problem=PROBLEMS[res.error],
                                         details=res.error_detail or "-"), repair

    return {"strategy": "C0", "module": subject.dir.joinpath(subject.module_file).as_posix(), "repeat": repeat,
            "model": getattr(client, "model", None), "n_targets": len(mutants),
            "n_killed": len(res.killed), "killed": res.killed, "alive": res.alive,
            "error": res.error, "n_tests": res.n_tests, "n_kept": res.n_kept, "dropped": res.dropped,
            "generated_code": code, "kept_code": res.kept_code, "attempts": calls,
            "llm_calls": len(calls), "input_tokens": sum(c["input_tokens"] for c in calls),
            "output_tokens": sum(c["output_tokens"] for c in calls),
            "credits_spent": round(sum(c["credits"] for c in calls), 4)}
