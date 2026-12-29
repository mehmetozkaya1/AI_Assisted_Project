"""Thin wrapper around cosmic-ray: run a session and parse its results."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .models import Mutant

_DIFF_HEADER = "--- mutation diff ---\n"

_CONFIG_TEMPLATE = """\
[cosmic-ray]
module-path = "{module_path}"
timeout = {timeout}
excluded-modules = []
test-command = "{test_command}"

[cosmic-ray.distributor]
name = "local"
"""

def _status(result: dict | None) -> str:
    if result is None:
        return "pending"
    worker = result.get("worker_outcome")
    if worker == "timeout":
        return "timeout"
    if worker != "normal":
        return "error"
    outcome = result.get("test_outcome")
    if outcome in ("killed", "survived", "incompetent"):
        return outcome
    return "error"

def parse_dump_line(line: str) -> Mutant:
    """Parse one line of `cosmic-ray dump` output into a Mutant."""
    work_item, result = json.loads(line)
    if len(work_item["mutations"]) != 1:
        raise ValueError(f"expected first-order mutant, got {work_item['mutations']}")
    mutation = work_item["mutations"][0]
    diff = (result or {}).get("diff") or ""
    if diff.startswith(_DIFF_HEADER):
        diff = diff[len(_DIFF_HEADER):]
    job_id = work_item["job_id"]
    return Mutant(
        mutant_id=f"m_{job_id[:8]}",
        job_id=job_id,
        module_path=mutation["module_path"],
        operator=mutation["operator_name"],
        occurrence=mutation["occurrence"],
        line=mutation["start_pos"][0],
        col=mutation["start_pos"][1],
        function=mutation.get("definition_name"),
        diff=diff,
        status=_status(result),
        test_output=(result or {}).get("output") or "",
    )

def parse_dump(text: str) -> list[Mutant]:
    return [parse_dump_line(line) for line in text.splitlines() if line.strip()]

def _run(args: list[str], cwd: Path) -> str:
    proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"{' '.join(args)} failed ({proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
        )
    return proc.stdout

def run_session(
    workdir: Path,
    module_path: str,
    test_command: str,
    timeout: float = 10.0,
    session_name: str = "session.sqlite",
) -> list[Mutant]:
    """Generate all mutants of `module_path`, run `test_command` against each, return results.

    `module_path` and `test_command` are relative to `workdir`. An existing session is replaced.
    """
    workdir = Path(workdir)
    config = workdir / "cr.toml"
    session = workdir / session_name
    config.write_text(_CONFIG_TEMPLATE.format(
        module_path=module_path, timeout=timeout, test_command=test_command))
    session.unlink(missing_ok=True)

    _run(["cosmic-ray", "init", config.name, session.name], workdir)
    _run(["cosmic-ray", "baseline", config.name], workdir)  # fails if tests fail on original
    _run(["cosmic-ray", "exec", config.name, session.name], workdir)
    return parse_dump(_run(["cosmic-ray", "dump", session.name], workdir))


def surviving(mutants: list[Mutant]) -> list[Mutant]:
    return [m for m in mutants if m.status == "survived"]