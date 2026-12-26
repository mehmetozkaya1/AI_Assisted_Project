"""B1: Pynguin, the search-based (no LLM) baseline.

Pynguin runs from its own virtual environment (it pins its own dependency versions), as a subprocess,
on a temp copy of the subject (it executes the code under test). Its test file is then measured with the
same suite evaluator as C0.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from mutant2edge.mutation.cosmic_ray_runner import Mutant
from mutant2edge.pipeline.kill import Subject
from mutant2edge.pipeline.suite import evaluate_suite
from mutant2edge.sandbox.runner import SECRET_HINTS


def pynguin_version(python: str) -> str:
    out = subprocess.run([python, "-c", "import importlib.metadata as m; print(m.version('pynguin'))"],
                         capture_output=True, text=True)
    return out.stdout.strip() or "unknown"


def generate_with_pynguin(subject: Subject, *, python: str, search_time_s: int, seed: int) -> tuple[str | None, str]:
    """Run Pynguin once; returns (generated test file text or None, last lines of its log)."""
    env = {k: v for k, v in os.environ.items() if not any(h in k.upper() for h in SECRET_HINTS)}
    env["PYNGUIN_DANGER_AWARE"] = "1"       # Pynguin refuses to run without it, because it executes the code
    with tempfile.TemporaryDirectory(prefix="m2e_pyn_") as tmp:
        proj, out = Path(tmp) / "project", Path(tmp) / "out"
        shutil.copytree(subject.dir, proj, ignore=shutil.ignore_patterns("__pycache__", "test_*.py"))
        cmd = [python, "-m", "pynguin", "--project-path", str(proj), "--module-name", subject.module_name,
               "--output-path", str(out), "--maximum-search-time", str(search_time_s), "--seed", str(seed)]
        try:
            proc = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True, text=True,
                                  timeout=search_time_s * 3 + 120)
            log = (proc.stdout + proc.stderr).replace(tmp, "<tmp>")
        except subprocess.TimeoutExpired:
            return None, "pynguin timed out"
        files = sorted(out.glob("test_*.py"))
        return (files[0].read_text(encoding="utf-8") if files else None), "\n".join(log.splitlines()[-20:])


def run_pynguin(subject: Subject, mutants: list[Mutant], *, python: str, search_time_s: int = 60, seed: int = 1,
                reruns: int = 3, timeout_s: float = 30.0) -> dict:
    python = str(Path(python).resolve())    # Pynguin runs in a temp dir, so a relative path would break
    start = time.perf_counter()
    code, log = generate_with_pynguin(subject, python=python, search_time_s=search_time_s, seed=seed)
    gen_time = round(time.perf_counter() - start, 1)
    res = evaluate_suite(code, subject.dir, subject.module_file, subject.source, mutants,
                         reruns=reruns, timeout_s=timeout_s)
    return {"strategy": "B1", "tool": f"pynguin {pynguin_version(python)}", "seed": seed,
            "search_time_s": search_time_s, "generation_time_s": gen_time,
            "module": subject.dir.joinpath(subject.module_file).as_posix(), "n_targets": len(mutants),
            "n_killed": len(res.killed), "killed": res.killed, "alive": res.alive, "error": res.error,
            "n_tests": res.n_tests, "n_kept": res.n_kept, "dropped": res.dropped,
            "generated_code": code, "kept_code": res.kept_code, "pynguin_log": log if code is None else ""}
