"""Run a whole generated test file against many mutants (used by C0 and Pynguin, and for cross-kills).

1. Static clean-up: the file must parse; test functions without an assertion, or that read/inspect
   source code, patch built-ins/globals, use mocks, rig operators or call private `_helpers`, are dropped.
2. Run on the original `reruns` times: tests that fail the first time are dropped as `fails_on_original`,
   tests that fail later as `flaky` (the usual practice for generated suites: keep only passing tests).
3. Run the remaining tests once per mutant. A mutant is killed if at least one test fails on it;
   the kill matrix records which tests killed which mutant.
Per-test outcomes come from pytest's JUnit XML report.
"""
from __future__ import annotations

import ast
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from mutant2edge.mutation.apply import mutated_source
from mutant2edge.mutation.cosmic_ray_runner import Mutant
from mutant2edge.pipeline.validate import (TEST_FILE, find_test_functions, has_assertion, inspects_source,
                                           operator_classes, patches_internals, private_access, private_names)
from mutant2edge.sandbox import Sandbox, summarize_failure

REPORT = "report.xml"


@dataclass
class SuiteResult:
    error: str | None = None            # syntax | no_test | import_error (then nothing was run on mutants)
    error_detail: str = ""
    n_tests: int = 0                    # test functions in the generated file
    dropped: dict[str, str] = field(default_factory=dict)        # test name -> reason
    kept_code: str | None = None        # the file after dropping bad tests
    killed: dict[str, list[str]] = field(default_factory=dict)   # mutant id -> tests that failed on it
    alive: list[str] = field(default_factory=list)

    @property
    def n_kept(self) -> int:
        return self.n_tests - len(self.dropped)


def drop_tests(code: str, names: set[str]) -> str:
    """Remove the named test functions (top level or inside top-level classes)."""
    tree = ast.parse(code)

    def keep(node) -> bool:
        return not (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names)

    tree.body = [n for n in tree.body if keep(n)]
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            node.body = [n for n in node.body if keep(n)] or [ast.Pass()]
    return ast.unparse(tree) + "\n"


def failed_tests(report: Path) -> tuple[int, set[str]]:
    """(number of test cases, names of test functions that did not pass) from a JUnit XML report."""
    cases = ET.parse(report).getroot().iter("testcase")
    total, failed = 0, set()
    for case in cases:
        total += 1
        if any(child.tag in ("failure", "error") for child in case):
            failed.add(case.get("name", "").split("[")[0])      # test_x[param] -> test_x
    return total, failed


def _run(box: Sandbox, timeout_s: float) -> tuple[str, int, set[str], str]:
    """One pytest run; returns (outcome, n cases, failed tests, short output)."""
    report = box.root / REPORT
    report.unlink(missing_ok=True)
    r = box.run_pytest(TEST_FILE, timeout_s, extra_args=(f"--junitxml={REPORT}",))
    if r.outcome == "timeout" or not report.exists():
        return r.outcome, 0, set(), summarize_failure(r.output)
    total, failed = failed_tests(report)
    return r.outcome, total, failed, summarize_failure(r.output)


def evaluate_suite(code: str | None, subject_dir: Path, module_file: str, source: str, mutants: list[Mutant],
                   *, reruns: int = 3, timeout_s: float = 30.0) -> SuiteResult:
    res = SuiteResult()
    if code is None:
        return SuiteResult(error="no_code", error_detail="no ```python code block", alive=[m.mutant_id for m in mutants])
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return SuiteResult(error="syntax", error_detail=f"line {e.lineno}: {e.msg}",
                           alive=[m.mutant_id for m in mutants])
    funcs = find_test_functions(tree)
    res.n_tests = len(funcs)
    if not funcs:
        return SuiteResult(error="no_test", error_detail="no test functions", alive=[m.mutant_id for m in mutants])
    res.dropped = {f.name: "no_assertion" for f in funcs if not has_assertion(f)}
    res.dropped.update({f.name: "inspects_source" for f in funcs
                        if f.name not in res.dropped and inspects_source(f)})
    rigged = operator_classes(tree)
    res.dropped.update({f.name: "patches_internals" for f in funcs
                        if f.name not in res.dropped and patches_internals(f, rigged)})
    privates = private_names(tree)
    res.dropped.update({f.name: "private_access" for f in funcs
                        if f.name not in res.dropped and private_access(f, privates)})
    code = drop_tests(code, set(res.dropped)) if res.dropped else code

    with Sandbox(subject_dir) as box:
        for i in range(reruns):
            if res.n_kept == 0:
                break
            box.write(TEST_FILE, code)
            outcome, total, failed, out = _run(box, timeout_s)
            if total == 0 or outcome in ("error", "no_tests"):   # collection error or a hanging file
                if i == 0:
                    res.error, res.error_detail = "import_error", out or outcome
                    res.alive = [m.mutant_id for m in mutants]
                    return res
                failed = {f.name for f in funcs if f.name not in res.dropped}   # unstable as a whole
            for name in failed:
                res.dropped.setdefault(name, "fails_on_original" if i == 0 else "flaky")
            if failed:
                code = drop_tests(code, failed)

        if res.n_kept == 0:
            res.alive = [m.mutant_id for m in mutants]
            return res
        res.kept_code = code
        box.write(TEST_FILE, code)
        for m in mutants:
            box.write(module_file, mutated_source(source, m.operator, m.occurrence))
            outcome, total, failed, _ = _run(box, timeout_s)
            if failed:
                res.killed[m.mutant_id] = sorted(failed)
            elif outcome != "passed":           # crash, collection error or timeout on the mutant
                res.killed[m.mutant_id] = [f"<{outcome}>"]
            else:
                res.alive.append(m.mutant_id)
        box.write(module_file, source)
    return res
