import ast
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("build_humaneval", Path("benchmarks/build_humaneval.py"))
bh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bh)

CHECK = """
def check(candidate):
    import random
    assert candidate(1) == 2
    for x in range(3):
        assert candidate(x) > 0
    assert candidate(random.randint(0, 9)) > 0
    assert candidate(5) == 6
    assert candidate(7) == 8
"""


def test_weak_asserts_takes_first_plain_assertions():
    assert bh.weak_asserts(CHECK, "inc", 2) == ["assert inc(1) == 2", "assert inc(5) == 6"]


def test_cyclomatic_counts_branches():
    src = "def f(x):\n    if x and x > 1:\n        return [y for y in x if y]\n    return 0\n"
    assert bh.cyclomatic(ast.parse(src)) == 1 + 1 + 1 + 2      # if, `and`, comprehension + its if


def test_every_subject_has_module_tests_and_config():
    dirs = [p.parent for p in Path("benchmarks").rglob("cosmic-ray.toml")]
    assert len(dirs) == 43
    for d in dirs:
        assert list(d.glob("test_*.py")), d
        module = d / Path(next(l for l in (d / "cosmic-ray.toml").read_text().splitlines()
                               if l.startswith("module-path")).split('"')[1]).name
        assert module.exists(), module
