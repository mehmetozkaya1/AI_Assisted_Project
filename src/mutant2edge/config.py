""" Load the experiment config (config/default.yaml) """
from __future__ import annotations

from pathlib import Path

import yaml

DEFAULT_CONFIG = Path("config/default.yaml")

def load_config(path: str | Path = DEFAULT_CONFIG) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)