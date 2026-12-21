"""Prompt templates live in prompts/*.txt. Their version is a hash of the file text,
so any edit to a prompt automatically gives a new version (and a new cache key)."""
from __future__ import annotations

import hashlib
import string
from dataclasses import dataclass
from pathlib import Path

PROMPTS_DIR = Path("prompts")


@dataclass(frozen=True)
class PromptTemplate:
    name: str
    text: str

    @property
    def version(self) -> str:
        return f"{self.name}@{hashlib.sha256(self.text.encode('utf-8')).hexdigest()[:8]}"

    def render(self, **values: str) -> str:
        """Fill $placeholders; a missing value raises KeyError."""
        return string.Template(self.text).substitute(values)


def load_prompt(name: str, prompts_dir: Path = PROMPTS_DIR) -> PromptTemplate:
    return PromptTemplate(name, (Path(prompts_dir) / f"{name}.txt").read_text(encoding="utf-8"))