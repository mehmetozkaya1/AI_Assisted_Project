"""Re-create one mutant's source code from its operator and occurrence (Cosmic Ray API)."""
from __future__ import annotations

import cosmic_ray.plugins
from cosmic_ray.mutating import mutate_code


def mutated_source(source: str, operator_name: str, occurrence: int) -> str:
    operator = cosmic_ray.plugins.get_operator(operator_name)()
    mutated = mutate_code(source, operator, occurrence)
    if mutated is None:
        raise ValueError(f"{operator_name} occurrence {occurrence} does not apply to this source")
    return mutated