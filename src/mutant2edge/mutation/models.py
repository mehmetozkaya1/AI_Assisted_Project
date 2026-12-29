"""Data model for a sigle mutant and its test outcome."""
from __future__ import annotations
from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class Mutant:
    mutant_id: str
    job_id: str
    module_path: str
    operator: str
    occurrence: int
    line: int
    col: int
    function: str | None
    diff: str
    status: str
    test_output: str = ""

    def to_dict(self) -> dict:
        return asdict(self)