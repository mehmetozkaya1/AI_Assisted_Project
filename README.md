# mutant2edge

**Turning Surviving Mutants into Edge-Case Tests: Mutation-Guided Unit Test Generation with Large Language Models**

Term project #27 for COM4541 AI-Assisted Software Engineering, Ankara University.

## Idea

LLM-generated unit tests often reach high coverage but still miss faults. Mutation testing measures this more strictly: it injects small faults (*mutants*) into the code and checks whether the tests detect them. Earlier work (MuTAP, MutGen, ACH, AdverTest) shows the LLM each surviving mutant as a diff and asks it to write a test that kills it.

mutant2edge adds one step before the test is written. The LLM must first state an **edge-case hypothesis**: the input or boundary value that makes the original program and the mutant behave differently. The generated test then has to use that input, and its assertion has to check the behaviour that differs. If the model keeps arguing that a mutant is **equivalent** (no input can tell the two programs apart), the mutant goes to a triage list and is not counted against the test suite.

Example: the mutant `day < 1` → `day <= 1` survives because no test calls the function with `day = 1`. The hypothesis step asks the model to find that boundary before it writes any test code.

## Pipeline

```
source ─▶ 1. Mutate (cosmic-ray) ─▶ 2. Run suite ─▶ surviving mutants
                                                        │
          ┌─────────────────────────────────────────────┘
          ▼
   3. Edge-case hypothesis (LLM) ── equivalent? ──▶ 6. Triage list
          │ killable
          ▼
   4. Generate pytest test (LLM)
          ▼
   5. Validate: imports · passes on original · stable over 3 reruns ·
                has an assertion · fails on the target mutant
          │ fail ─▶ repair prompt (bounded) ─▶ 4
          ▼
   add test to suite ─▶ re-run mutants ─▶ next round
```

Configurations compared in the experiments:

| ID | Strategy |
|---|---|
| C0 | Coverage-oriented prompt (source only) |
| C1 | Mutation-guided prompt (source + mutant diff) |
| C2 | C1 + edge-case hypothesis step (**ours**) |
| C3 | C2 + equivalence triage (**ours, full**) |
| B1 | Pynguin (search-based, no LLM) |

## Status

| Milestone | State |
|---|---|
| 1. Design decisions, `config/default.yaml` | done |
| 2. cosmic-ray wrapper: generate mutants, run tests, list survivors | done |
| 3. LLM client with response cache and token accounting | in progress |
| 4–6. Configurations C0–C3, Pynguin baseline | planned |
| 7–11. Benchmarks, pilot run, full experiment, analysis | planned |

## Requirements

- Linux (developed on Ubuntu)
- Python 3.10 (Pynguin requires exactly 3.10)

## Installation

```bash
git clone <repo-url> mutant2edge
cd mutant2edge
python3.10 -m venv venv
source venv/bin/activate
pip install -U pip
pip install -e .
```

The LLM steps will use Claude through the KIE AI gateway, which needs an API key in the environment. Put it in a `.env` file (gitignored) and never commit it:

```bash
export KIE_API_KEY=...
```

## Usage

### Run mutation testing on the example subject

`benchmarks/example/` contains `is_valid_day(day, month)` and two weak tests that never hit the boundaries.

```bash
python -c "
from pathlib import Path
from mutant2edge.mutation.cosmic_ray import run_session, surviving
ms = run_session(Path('benchmarks/example'), 'calendar_utils.py',
                 'python -m pytest -x -q test_calendar_utils.py')
print(len(ms), 'mutants,', len(surviving(ms)), 'survived')
for m in surviving(ms)[:3]:
    print(m.mutant_id, m.operator, 'line', m.line)
"
```

Expected output: `70 mutants, 49 survived`. The two tests run every line of the function, yet the mutation score is only 30%. That gap between coverage and fault detection is the problem this project targets.

`run_session` returns a list of `Mutant` objects (`src/mutant2edge/mutation/models.py`). Each one has an id, operator, location, unified diff and status (`killed`, `survived`, `timeout`, `incompetent`, `error` or `pending`).

### Run our own tests

```bash
pytest -q
```

These tests run offline and do not call cosmic-ray or any LLM.

## Repository layout

```
config/default.yaml        tool, model, budget and experiment settings
src/mutant2edge/
  mutation/                cosmic-ray wrapper and Mutant model
  llm/                     (milestone 3) LLM client, cache, usage tracking
benchmarks/example/        small subject used for smoke tests
tests/                     unit tests for the pipeline itself
CLAUDE.md                  full project plan and design notes
```

Planned additions: `prompts/` (versioned prompt files), `pipeline/`, `sandbox/`, `triage/`, `metrics/` and `experiments/` under `src/mutant2edge/`, plus `results/` and `analysis/`.

## Configuration

Settings live in `config/default.yaml`:

- **Mutation:** cosmic-ray, all operators
- **LLM:** `claude-sonnet-5-5` via KIE, the same model for C0–C3
- **Budget:** 3 attempts per mutant, 4 rounds per function
- **Validation:** 3 reruns to detect flaky tests, 10 s timeout per test
- **Experiment:** 5 repeats per configuration

## Reproducibility

- Every LLM call will be logged as JSONL: model, prompt version, seed, raw response and parsed output.
- LLM responses will be cached by (model, prompt version, input hash, seed), so a rerun from the cache costs nothing and returns the same responses.
- Generated tests will run in a subprocess with a timeout. LLM output is never executed in the main process.
- Every number in the report will come from files in `results/`.

## AI assistance

This project was developed with help from Claude Code. Session transcripts are kept as a record of how AI tools were used, as Section 5.2 of the report requires.

## License

MIT, see [LICENSE](LICENSE).
