"""Differential testing of the sampled triage mutants: original vs mutant on edge-case and random inputs.

Evidence for the equivalence labels in analysis/triage_labels.csv (no difference found = supports
"equivalent"; the label itself rests on the argument in the reason column).

Run from the project root, after analysis/analyze.py:
    .venv/Scripts/python.exe analysis/triage_differential.py
Reads results/analysis/main/triage_sample.csv, writes results/analysis/main/triage_differential.json.
Subject modules are our own benchmark files; they are loaded from temporary copies.
"""
import copy
import csv
import importlib.util
import json
import random
import string
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path.cwd()
OUT = ROOT / "results" / "analysis" / "main" / "triage_differential.json"
rng = random.Random(2026)


def subject_file(subject):
    if subject.startswith("he_"):
        return ROOT / "benchmarks" / "humaneval" / subject / f"{subject}.py"
    return {"pytimeparse": ROOT / "benchmarks/real/pytimeparse/timeparse.py",
            "toposort": ROOT / "benchmarks/real/toposort/toposort.py",
            "roman": ROOT / "benchmarks/real/roman/roman.py"}[subject]


def load(src, name):
    d = Path(tempfile.mkdtemp())
    f = d / f"{name}.py"
    f.write_text(src, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def mutate(src, line, diff):
    minus = [l[1:] for l in diff.splitlines() if l.startswith("-")]
    plus = [l[1:] for l in diff.splitlines() if l.startswith("+")]
    lines = src.splitlines(keepends=True)
    i = line - 1
    assert lines[i].rstrip("\n").rstrip() == minus[0].rstrip(), (lines[i], minus[0])
    lines[i] = plus[0] + "\n"
    return "".join(lines)


def rs(alphabet, lo=0, hi=8):
    return "".join(rng.choice(alphabet) for _ in range(rng.randint(lo, hi)))


def floats(n):
    return [round(rng.uniform(-10, 10), rng.choice([0, 1, 2])) for _ in range(n)]


# inputs per subject: list of argument tuples (edge cases first, then random)
def inputs(subject):
    E = []
    if subject in ("he_000",):
        E = [([], 0.5), ([1.0], 0.5), ([1.0, 1.0], 0.1), ([1.0, 2.0], -1.0), ([float("nan"), 1.0], 1.0)]
        E += [(floats(rng.randint(0, 8)), rng.uniform(-1, 3)) for _ in range(3000)]
        E += [([float(i) * 10 for i in range(300)], 0.5)]
    elif subject == "he_020":
        E = [([1.0, 2.0], ), ([2.0, 1.0, 2.0], ), ([1.0, 1.0, 1.0], ), ([3.0, 1.0, 2.0, 1.0, 3.0],)]
        E += [(floats(rng.randint(2, 9)),) for _ in range(3000)]
        E += [([float(i) for i in range(300)],), ([5.0, 5.0] + [float(i) for i in range(260)],)]
    elif subject == "he_039":
        E = [(n,) for n in range(1, 12)]
    elif subject == "he_059":
        E = [(n,) for n in range(-3, 400)]
    elif subject == "he_082":
        E = [(rs("ab", 0, 30),) for _ in range(500)] + [("",), ("a",), ("ab",)]
    elif subject == "he_094":
        E = [([],), ([0, 1],), ([-4, -9, 1],), ([2.0, 9.0, 4.5],)]
        E += [([rng.randint(-20, 200) for _ in range(rng.randint(0, 8))],) for _ in range(3000)]
    elif subject == "he_095":
        alph = ["a", "b", "A", "B", "ab", "AB", "aB", "1", "a1", "A1", "", " ", "_", "mixed", "upper", "lower"]
        E = [({},), ({1: "x"},), ({"a": 1, 2: 3},)]
        for _ in range(4000):
            keys = [rng.choice(alph) for _ in range(rng.randint(1, 5))]
            if rng.random() < 0.2:
                keys.insert(rng.randint(0, len(keys)), rng.randint(0, 3))
            E.append(({k: 1 for k in keys},))
    elif subject == "he_096":
        E = [(n,) for n in range(-3, 300)]
    elif subject == "he_099":
        E = [(s,) for s in ["10", "15.3", "14.5", "-14.5", "0", "0.0", "-0", "1.50", "2.500", "-0.5", "0.5",
                            "100", "7.", "-3.49", "1e3", " 3", "3 ", "+2.5", "inf", "nan"]]
        E += [(f"{rng.uniform(-100, 100):.{rng.randint(0, 3)}f}",) for _ in range(3000)]
    elif subject == "he_106":
        E = [(n,) for n in range(-2, 40)]
    elif subject == "he_107":
        E = [(n,) for n in range(-2, 1200)]
    elif subject == "he_111":
        E = [("",), (" ",), ("a",), ("a  a",), ("  ",), ("a b b a",)]
        E += [(" ".join(rs("abc ", 0, 3) for _ in range(rng.randint(0, 7))),) for _ in range(3000)]
    elif subject == "he_123":
        E = [(n,) for n in range(-5, 500)]
    elif subject == "he_132":
        E = [(rs("[]", 0, 14),) for _ in range(5000)] + [("[" * 301 + "]" * 300,), ("[" * 300 + "]" * 301,)]
    elif subject == "he_141":
        parts = ["", "a", "A1", "1a", "abc", "a1234", "x.y", ".", "txt", "exe", "dll", "pdf", "TXT"]
        E = [(rng.choice(parts) + rng.choice(["", ".", ".."]) + rng.choice(parts),) for _ in range(4000)]
    elif subject == "he_142":
        E = [([rng.randint(-5, 5) for _ in range(rng.randint(0, 15))],) for _ in range(3000)]
    elif subject == "he_143":
        E = [(" ".join(rs("ab", 1, 9) for _ in range(rng.randint(0, 6))),) for _ in range(3000)]
        E += [("a",), ("ab abc abcd abcde",), ("",)]
    elif subject == "he_147":
        E = [(n,) for n in range(-1, 40)]
    elif subject == "he_153":
        alph = "aAbB1_ⓐ"
        E = [(rs("xY", 0, 4), [rs(alph, 0, 6) for _ in range(rng.randint(1, 5))]) for _ in range(4000)]
    elif subject == "pytimeparse":
        base = ["1:24", "1:24:30", "32m", "1h", "1h 2:30", "2d 1:30", "1w 1:30", "1:24.5", "0:00", "10:10:10",
                "1 day, 1:30", "2 weeks, 3:00", "1h:30", "1:30h", "5", "1.5", "12:34:56.7", "1 hour 2:30",
                "2 days 3:04", "1d2h3:04", "3w 1:00"]
        E = [(s, g) for s in base for g in ("seconds", "minutes")]
    elif subject == "toposort":
        E = [({},), ({1: set()},), ({1: {2}, 2: set()},), ({1: {1}},)]
    return E


def call(m, fname, args):
    try:
        return ("ok", repr(getattr(m, fname)(*copy.deepcopy(args))))
    except Exception as e:  # noqa: BLE001
        return ("exc", type(e).__name__)


def entry(subject):
    if subject == "pytimeparse":
        return "timeparse"
    if subject == "toposort":
        return "toposort_flatten_list"
    src = subject_file(subject).read_text(encoding="utf-8")
    return [l.split("(")[0][4:] for l in src.splitlines() if l.startswith("def ")][0]


def main():
    rows = list(csv.DictReader(open(ROOT / "results/analysis/main/triage_sample.csv", encoding="utf-8")))
    res = []
    for r in rows:
        s = r["subject"]
        src = subject_file(s).read_text(encoding="utf-8")
        orig = load(src, f"orig_{s}")
        mut = load(mutate(src, int(r["line"]), r["diff"]), f"mut_{s}_{r['mutant_id']}")
        fname = entry(s)
        if s == "toposort":
            fname = "toposort"
            def fn(m, a):
                try:
                    out = m.toposort(*copy.deepcopy(a))
                    return ("ok", repr(None if out is None else list(out)))
                except Exception as e:  # noqa: BLE001
                    return ("exc", type(e).__name__)
        else:
            fn = lambda m, a: call(m, fname, a)  # noqa: E731
        ins = inputs(s)
        diffs = []
        for a in ins:
            o, mm = fn(orig, a), fn(mut, a)
            if o != mm:
                diffs.append({"input": repr(a)[:200], "original": o, "mutant": mm})
                if len(diffs) >= 3:
                    break
        res.append({"subject": s, "mutant_id": r["mutant_id"], "operator": r["operator"], "inputs": len(ins),
                    "differences": diffs})
        print(f"{s:12} {r['mutant_id']}  inputs={len(ins):5}  diff={'YES ' + str(diffs[0]) if diffs else 'none'}")
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    sys.setrecursionlimit(10000)
    main()
