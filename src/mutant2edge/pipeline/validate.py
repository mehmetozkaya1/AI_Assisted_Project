"""Validation of one generated test against the original module and one mutant.

Checks run cheapest first; the first failing check is reported as `stage`:
  no_code -> syntax -> no_test -> no_assertion       (static, no execution)
  import_error -> fails_on_original -> flaky          (run on the original, `reruns` times)
  mutant_survives                                      (run on the mutant)
`killed` means every check passed and the test fails on the mutant.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

from mutant2edge.sandbox import Sandbox, summarize_failure

TEST_FILE = "test_generated.py"
CODE_BLOCK = re.compile(r"```(?:python|py)?[ \t]*\n(.*?)```", re.DOTALL)


@dataclass
class Validation:
    stage: str # killed | no_code | syntax | no_test | no_assertion | import_error | # fails_on_original | flaky | mutant_survives
    detail: str = ""

    @property
    def killed(self) -> bool:
        return self.stage == "killed"


def extract_code(text: str) -> str | None:
    """First ```python block of an LLM answer, or None."""
    m = CODE_BLOCK.search(text)
    return m.group(1).strip() + "\n" if m else None


def find_test_functions(tree: ast.AST) -> list[ast.FunctionDef]:
    return [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]


def has_assertion(func: ast.FunctionDef) -> bool:
    """`assert`, `pytest.raises(...)`/`pytest.warns(...)`, a unittest-style `self.assert*` call, or an
    `@pytest.mark.xfail` decorator (Pynguin marks tests that expect an exception this way)."""
    if any("xfail" in ast.unparse(d) for d in func.decorator_list):
        return True
    for node in ast.walk(func):
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            name = node.func.attr
            if name in ("raises", "warns") or name.startswith("assert"):
                return True
    return False


def static_check(code: str | None) -> Validation | None:
    """Problems we can see without running anything; None if the code looks fine."""
    if code is None:
        return Validation("no_code", "the answer contained no ```python code block")
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return Validation("syntax", f"line {e.lineno}: {e.msg}")
    funcs = find_test_functions(tree)
    if not funcs:
        return Validation("no_test", "no function whose name starts with test")
    if not all(has_assertion(f) for f in funcs):
        return Validation("no_assertion", "a test function has no assertion")
    return None


def validate_test(code: str | None, *, subject_dir: Path, module_file: str, mutant_source: str,
                  reruns: int = 3, timeout_s: float = 10.0) -> Validation:
    problem = static_check(code)
    if problem:
        return problem
    with Sandbox(subject_dir) as box:
        box.write(TEST_FILE, code)
        for i in range(reruns):
            r = box.run_pytest(TEST_FILE, timeout_s)
            if r.outcome == "passed":
                continue
            detail = summarize_failure(r.output)
            if i > 0:
                return Validation("flaky", f"passed, then {r.outcome} on rerun {i + 1}\n{detail}")
            if r.outcome in ("error", "no_tests"):
                return Validation("import_error", detail)
            return Validation("fails_on_original", detail)
        box.write(module_file, mutant_source)
        r = box.run_pytest(TEST_FILE, timeout_s)
        if r.outcome == "passed":
            return Validation("mutant_survives", "the test passes on the original and on the mutant")
        return Validation("killed", f"mutant run: {r.outcome}")