"""Run Cosmic Ray on one subject and read its results as plain Mutant records.

Cosmic Ray stores everything in a SQLite session file. We drive it through its CLI
(init -> baseline -> exec) in a subprocess and then read the session with its Python API.
"""

from __future__ import annotations

import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from cosmic_ray.work_db import WorkDB, use_db

DIFF_HEADER = "--- mutation diff ---"

@dataclass(frozen=True)
class Mutant:
    mutant_id: str # stable short id
    job_id: str # cosmic ray's own id
    module_path: str
    function: str | None
    operator: str
    line: int
    col: int
    occurrence: int
    status: str # killed |survived | incompetent | pending | worker error
    diff: str

    def to_dict(self) -> dict:
        return asdict(self)


def _cli(*args: str) -> None:
    """Call the Cosmic Ray CLI with the current interpreter; raise on failure."""
    cmd = [sys.executable, "-m", "cosmic_ray.cli", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"{' '.join(args[:1])} failed:\n{proc.stdout}\n{proc.stderr}")


def run_session(config: Path, session: Path, fresh: bool = True) -> None:
    session.parent.mkdir(parents=True, exist_ok=True)
    if fresh and session.exists():
        session.unlink()
    _cli("init", str(config), str(session))
    _cli("baseline", str(config))
    _cli("exec", str(config), str(session))


def clean_diff(diff: str | None) -> str:
    """Drop Cosmic Ray's header line and use forward slashes in file names."""
    if not diff:
        return ""
    lines = diff.splitlines()
    if lines and lines[0].strip() == DIFF_HEADER:
        lines = lines[1:]
    lines = [l.replace("\\", "/") if l.startswith(("--- ", "+++ ")) else l for l in lines]
    return "\n".join(lines).rstrip() + "\n"


def status_of(result) -> str:
    """Map a Cosmic Ray WorkResult (or None) to one status string."""
    if result is None:
        return "pending"
    if result.worker_outcome.value != "normal":
        return result.worker_outcome.value
    return result.test_outcome.value


def to_records(pairs) -> list[Mutant]:
    """Turn (WorkItem, WorkResult | None) pairs into Mutant records with stable ids."""
    rows = []
    for item, result in pairs:
        spec = item.mutations[0]
        rows.append((spec, item.job_id, result))
    rows.sort(key=lambda r: (str(r[0].module_path), r[0].start_pos, r[0].operator_name, r[0].occurrence))
    mutants = []
    for i, (spec, job_id, result) in enumerate(rows, start=1):
        mutants.append(Mutant(
            mutant_id=f"m_{i:04d}",
            job_id=job_id,
            module_path=Path(spec.module_path).as_posix(),
            function=getattr(spec, "definition_name", None),
            operator=spec.operator_name,
            line=spec.start_pos[0],
            col=spec.start_pos[1],
            occurrence=spec.occurrence,
            status=status_of(result),
            diff=clean_diff(result.diff if result is not None else None),
        ))
    return mutants


def load_mutants(session: Path) -> list[Mutant]:
    """Read all mutants (finished and pending) from a Cosmic Ray session file."""
    with use_db(str(session), WorkDB.Mode.open) as db:
        done = list(db.completed_work_items)
        pending = [(item, None) for item in db.pending_work_items]
    return to_records(done + pending)