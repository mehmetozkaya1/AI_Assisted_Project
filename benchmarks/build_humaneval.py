"""Build the HumanEval part of the benchmark: one folder per selected task.

    python benchmarks/build_humaneval.py HumanEval.jsonl.gz [--n 40] [--k 2]

For every task:
  * module      he_NNN/he_NNN.py       = prompt (signature + docstring) + canonical solution
  * weak suite  he_NNN/test_he_NNN.py  = the first `k` plain assertions of HumanEval's own `check`
                                          function (a deliberately weak "existing" test suite)
  * config      he_NNN/cosmic-ray.toml
Selection rule (fixed before any experiment): tasks whose module uses only the standard library and
whose weak suite passes on the canonical solution, ranked by cyclomatic complexity (ties: task number);
the top `n` are kept. Everything is listed in humaneval/selection.csv.
"""
from __future__ import annotations

import argparse
import ast
import csv
import gzip
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ALLOWED_IMPORTS = {"typing", "math", "collections", "re", "hashlib", "string", "itertools", "functools"}
OUT = Path("benchmarks/humaneval")      # run from the project root
CR_TEMPLATE = """[cosmic-ray]
module-path = "{module}"
timeout = 10.0
excluded-modules = []
test-command = "python -m pytest -x -q -p no:cacheprovider {test_dir}"

[cosmic-ray.distributor]
name = "local"
"""


def cyclomatic(tree: ast.AST) -> int:
    n = 1
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.For, ast.While, ast.IfExp, ast.ExceptHandler)):
            n += 1
        elif isinstance(node, ast.comprehension):
            n += 1 + len(node.ifs)
        elif isinstance(node, ast.BoolOp):
            n += len(node.values) - 1
    return n


def imports_of(tree: ast.AST) -> set[str]:
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add((node.module or "").split(".")[0])
    return names


def weak_asserts(test_src: str, entry: str, k: int) -> list[str]:
    """First k top-level `assert ... candidate(...) ...` statements of `check`, with candidate -> entry."""
    check = next(n for n in ast.parse(test_src).body if isinstance(n, ast.FunctionDef) and n.name == "check")
    found = []
    for stmt in check.body:
        if isinstance(stmt, ast.Assert) and "candidate(" in ast.unparse(stmt) and "random" not in ast.unparse(stmt):
            found.append(ast.unparse(stmt).replace("candidate(", f"{entry}("))
        if len(found) == k:
            break
    return found


def test_file(module: str, entry: str, asserts: list[str]) -> str:
    body = "\n\n\n".join(f"def test_original_{i}():\n    {a}" for i, a in enumerate(asserts, 1))
    return f"from {module} import {entry}\n\n\n{body}\n"


def passes(module_src: str, module: str, tests: str) -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, f"{module}.py").write_text(module_src, encoding="utf-8")
        Path(tmp, f"test_{module}.py").write_text(tests, encoding="utf-8")
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", tmp],
                           cwd=tmp, capture_output=True, text=True, timeout=60)
        return r.returncode == 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", type=Path, help="HumanEval.jsonl.gz from github.com/openai/human-eval")
    ap.add_argument("--n", type=int, default=40, help="number of tasks to keep")
    ap.add_argument("--k", type=int, default=2, help="assertions in the weak original suite")
    args = ap.parse_args()

    candidates = []
    for row in map(json.loads, gzip.open(args.dataset, "rt", encoding="utf-8")):
        num = int(row["task_id"].split("/")[1])
        module = f"he_{num:03d}"
        src = row["prompt"] + row["canonical_solution"]
        tree = ast.parse(src)
        reason = ""
        if not imports_of(tree) <= ALLOWED_IMPORTS:
            reason = "non-stdlib or unsafe import"
        asserts = weak_asserts(row["test"], row["entry_point"], args.k) if not reason else []
        if not reason and len(asserts) < args.k:
            reason = f"fewer than {args.k} plain assertions"
        tests = test_file(module, row["entry_point"], asserts)
        if not reason and not passes(src, module, tests):
            reason = "weak suite fails on canonical solution"
        candidates.append({"task_id": row["task_id"], "num": num, "module": module, "entry_point": row["entry_point"],
                           "cyclomatic": cyclomatic(tree), "loc": len(src.strip().splitlines()),
                           "excluded": reason, "src": src, "tests": tests})

    ok = sorted((c for c in candidates if not c["excluded"]), key=lambda c: (-c["cyclomatic"], c["num"]))
    chosen = {c["num"] for c in ok[: args.n]}
    OUT.mkdir(parents=True, exist_ok=True)
    for c in candidates:
        if c["num"] not in chosen:
            continue
        d = OUT / c["module"]
        d.mkdir(exist_ok=True)
        (d / f"{c['module']}.py").write_text(c["src"].rstrip() + "\n", encoding="utf-8")
        (d / f"test_{c['module']}.py").write_text(c["tests"], encoding="utf-8")
        (d / "cosmic-ray.toml").write_text(CR_TEMPLATE.format(module=f"{d.as_posix()}/{c['module']}.py",
                                                              test_dir=d.as_posix()), encoding="utf-8")
    with (OUT / "selection.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["task_id", "module", "entry_point", "cyclomatic", "loc", "selected", "excluded_reason"])
        for c in sorted(candidates, key=lambda c: c["num"]):
            w.writerow([c["task_id"], c["module"], c["entry_point"], c["cyclomatic"], c["loc"],
                        int(c["num"] in chosen), c["excluded"]])
    print(f"{len(candidates)} tasks, {len(ok)} usable, {len(chosen)} selected -> {OUT}")
    print("cyclomatic of selected:", sorted((c["cyclomatic"] for c in ok[: args.n]), reverse=True))


if __name__ == "__main__":
    main()
