"""Run tests in a throw-away copy of the subject, in a separate process, with a timeout.

Generated test code is never imported into our own process. Each run gets:
  * a fresh temp directory holding a copy of the subject package (so a test can't damage the original),
  * a subprocess with a timeout (so an endless loop can't hang the experiment),
  * an environment without API keys or other secrets.
Network isolation is not enforced here (Windows); use a container for that.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

SECRET_HINTS = ("KEY", "TOKEN", "SECRET", "PASSWORD")

@dataclass
class RunResult:
    outcome: str # passed | failed | error | no_tests |timeout
    returncode: int | None
    output: str


def _clean_env(workdir: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if not any(h in k.upper() for h in SECRET_HINTS)}
    env["PYTHONPATH"] = str(workdir)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _outcome(returncode: int) -> str:
    # pytest exit codes: 0 all passed, 1 some failed, 5 nothing collected, 2/3/4 errors
    return {0: "passed", 1: "failed", 5: "no_tests"}.get(returncode, "error")


class Sandbox:
    """Temp copy of one subject directory. Use as a context manager."""

    def __init__(self, subject_dir: Path):
        self.subject_dir = Path(subject_dir)


    def __enter__(self) -> "Sandbox":
        self._tmp = tempfile.TemporaryDirectory(prefix="m2e_")
        self.root = Path(self._tmp.name) / "subject"
        shutil.copytree(self.subject_dir, self.root, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        return self


    def __exit__(self, *exc) -> None:
        self._tmp.cleanup()


    def write(self, rel_path: str, text: str) -> Path:
        path = self.root / rel_path
        path.write_text(text, encoding="utf-8")
        return path


    def run_pytest(self, test_file: str, timeout_s: float, extra_args: tuple[str, ...] = ()) -> RunResult:
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=short", *extra_args, test_file]
        try:
            proc = subprocess.run(cmd, cwd=self.root, env=_clean_env(self.root), capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            return RunResult("timeout", None, f"timed out after {timeout_s}s")
        out = (proc.stdout + proc.stderr).replace(str(self.root), "<sandbox>")
        return RunResult(_outcome(proc.returncode), proc.returncode, out)



def summarize_failure(output: str, max_lines: int = 15) -> str:
    """Short, deterministic error text for a repair prompt (no timings, no temp paths)."""
    lines = output.splitlines()
    err = [l for l in lines if l.startswith("E ")]
    if not err:
        err = [l for l in lines if l.strip() and not re.search(r"\bin \d+\.\d+s\b", l)][-max_lines:]
    return "\n".join(err[:max_lines])