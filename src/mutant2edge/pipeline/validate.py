"""Validation of one generated test against the original module and one mutant.

Checks run cheapest first; the first failing check is reported as `stage`:
  no_code -> syntax -> no_test -> no_assertion -> inspects_source -> patches_internals -> private_access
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
    stage: str  # killed | no_code | syntax | no_test | no_assertion | inspects_source | patches_internals |
                # private_access | import_error |
                # fails_on_original | flaky | mutant_survives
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


# A test must check behaviour, not the code text. In the pilot (2026-12-26) the model "killed" equivalent
# mutants with tests like `assert "i%2==0" in inspect.getsource(f)`; such tests are rejected.
SOURCE_MODULES = {"inspect", "dis", "ast", "tokenize", "linecache", "importlib"}
SOURCE_ATTRS = {"__code__", "__file__", "__loader__", "__spec__", "co_code", "co_consts", "co_names",
                "getsource", "getsourcelines", "getsourcefile", "read_text", "read_bytes"}


def inspects_source(node: ast.AST) -> str | None:
    """Name of the first construct that reads or inspects code instead of running it, else None."""
    for n in ast.walk(node):
        if isinstance(n, ast.Import) and any(a.name.split(".")[0] in SOURCE_MODULES for a in n.names):
            return f"import {n.names[0].name}"
        if isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] in SOURCE_MODULES:
            return f"from {n.module} import ..."
        if isinstance(n, ast.Name) and n.id in SOURCE_MODULES | {"open"}:
            return n.id
        if isinstance(n, ast.Attribute) and n.attr in SOURCE_ATTRS:
            return f".{n.attr}"
    return None


# Pilot 2 (2026-12-26): with source reading blocked, the model patched `range` through builtins or
# f.__globals__ and fed int subclasses with rigged operators into the loop. Such tests are rejected too.
PATCH_MODULES = {"builtins", "mock", "unittest.mock"}
PATCH_NAMES = {"__builtins__", "monkeypatch", "setattr", "delattr", "patch", "Mock", "MagicMock"}
PATCH_ATTRS = {"__globals__", "__builtins__", "__dict__", "__closure__", "__defaults__", "__kwdefaults__"}
OPERATOR_DUNDERS = {f"__{n}__" for n in (
    "eq ne lt le gt ge hash bool len iter next contains getitem index int float "
    "add radd sub rsub mul rmul truediv rtruediv floordiv rfloordiv mod rmod pow rpow "
    "and rand or ror xor rxor lshift rshift neg pos abs invert").split()}


def operator_classes(node: ast.AST) -> set[str]:
    """Names of classes defined in the test code that override operators."""
    return {c.name for c in ast.walk(node) if isinstance(c, ast.ClassDef)
            and any(isinstance(f, ast.FunctionDef) and f.name in OPERATOR_DUNDERS for f in c.body)}


def patches_internals(node: ast.AST, extra_classes: set[str] = frozenset()) -> str | None:
    """First construct that patches built-ins/globals, mocks, or rigs operators; else None."""
    rigged = operator_classes(node) | set(extra_classes)
    for n in ast.walk(node):
        if isinstance(n, ast.Import) and any(a.name in PATCH_MODULES for a in n.names):
            return f"import {n.names[0].name}"
        if isinstance(n, ast.ImportFrom) and (n.module in PATCH_MODULES or
                                              (n.module == "unittest" and any(a.name == "mock" for a in n.names))):
            return f"from {n.module} import ..."
        if isinstance(n, ast.Name) and (n.id in PATCH_NAMES or n.id in rigged):
            return n.id if n.id in PATCH_NAMES else f"class {n.id} that overrides operators"
        if isinstance(n, ast.arg) and n.arg == "monkeypatch":
            return "monkeypatch"
        if isinstance(n, ast.Attribute) and n.attr in PATCH_ATTRS:
            return f".{n.attr}"
        if isinstance(n, ast.ClassDef) and n.name in rigged:
            return f"class {n.name} that overrides operators"
    return None


def _is_private(name: str) -> bool:
    return name.startswith("_") and not name.startswith("__") and len(name) > 1


def private_names(tree: ast.AST) -> set[str]:
    """Names bound by `from module import _helper` in the test code."""
    return {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
            for a in n.names if _is_private(a.name)}


def private_access(node: ast.AST, privates: set[str] = frozenset()) -> str | None:
    """First use of a private (`_name`) function or attribute; else None. Pilot 3 (2026-12-26): a test called
    timeparse._interpret_as_minutes with a dict the public function never builds."""
    privates = private_names(node) | set(privates)
    for n in ast.walk(node):
        if isinstance(n, ast.ImportFrom) and any(_is_private(a.name) for a in n.names):
            return f"from {n.module} import {next(a.name for a in n.names if _is_private(a.name))}"
        if isinstance(n, ast.Name) and n.id in privates:
            return n.id
        if isinstance(n, ast.Attribute) and _is_private(n.attr):
            return f".{n.attr}"
    return None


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
    found = inspects_source(tree)
    if found:
        return Validation("inspects_source", f"the test uses `{found}`")
    found = patches_internals(tree)
    if found:
        return Validation("patches_internals", f"the test uses `{found}`")
    found = private_access(tree)
    if found:
        return Validation("private_access", f"the test uses `{found}`")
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