# Benchmark subjects

Every subject is one folder with the module under test, its "original" (existing) tests and a
`cosmic-ray.toml`. Mutants for all subjects are generated with

```
python -m mutant2edge.mutation.batch benchmarks --jobs 6     # -> results/mutants/<subject>.jsonl + summary.csv
```

`toy/` (`calendar_utils.py`) is the development example only. It is not part of the experiment.

## 1. HumanEval subset (`humaneval/`, 40 tasks)

Source: [openai/human-eval](https://github.com/openai/human-eval), `data/HumanEval.jsonl.gz` (MIT licence).
Built by `python benchmarks/build_humaneval.py HumanEval.jsonl.gz --n 40 --k 2`.

* Module `he_NNN.py` = the task prompt (signature and docstring) + the canonical solution.
* Original tests `test_he_NNN.py` = the **first two plain assertions** of HumanEval's `check` function.
  This is a deliberately weak existing suite, so that mutants survive and the generation strategies have
  something to work on.
* Selection rule, fixed before any experiment was run: tasks that import only the standard library and
  whose two assertions pass on the canonical solution (160 of 164), ranked by cyclomatic complexity
  (ties broken by task number), top 40. `humaneval/selection.csv` lists every task with its complexity and
  the reason it was left out.
* Threat to validity: HumanEval is public since 2021 and very likely part of the model's training data.

## 2. Real modules (`real/`)

| Folder | Module | Source (PyPI sdist) | Licence | Original tests |
|---|---|---|---|---|
| `roman/` | `roman.py` | roman 4.2 | ZPL 2.1 | `tests.py` → `test_roman.py` |
| `toposort/` | `toposort.py` | toposort 1.10 | Apache-2.0 | `test/test_toposort.py` |
| `pytimeparse/` | `timeparse.py` | pytimeparse 1.1.8 | MIT | `tests/testtimeparse.py` → `test_timeparse.py` |

Each folder keeps the project's licence file. Modules are unchanged. Test files were changed only where
needed to run with pytest on Windows in a flat folder:

* `roman/test_roman.py`: `os.EX_OK` (POSIX only) replaced by its value `0`.
* `toposort/test_toposort.py`: the module-level `unittest.main()` call is guarded by
  `if __name__ == "__main__":` (otherwise pytest exits during collection).
* `pytimeparse/test_timeparse.py`: `from .. import timeparse` replaced by `import timeparse`.
