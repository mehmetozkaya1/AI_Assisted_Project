# Project #27: Turning Surviving Mutants into Edge-Case Tests

Course term project for **COM4541 AI-Assisted Software Engineering** (Ankara University).
Working title: *Turning Surviving Mutants into Edge-Case Tests: Mutation-Guided Unit Test Generation with Large Language Models.*

> **For Claude Code:** talk to the user (Pamuk) in **Turkish**; write code, comments, commit messages and report text in **English**. Before writing any code, read the section "Open decisions" and agree on them with the user first.

---

## 1. The idea in one paragraph

LLMs write readable unit tests that reach high coverage but often miss faults. Mutation testing is a stricter yardstick: it injects small faults (mutants) and checks whether the tests detect ("kill") them. Recent work (MuTAP, MutGen, Meta's ACH, AdverTest) feeds the **surviving mutants** back into the prompt as a code diff and asks the LLM to "kill this mutant". Our twist: before the LLM writes a test, it must state an explicit **edge-case hypothesis**, meaning the input partition or boundary value that makes the original and the mutated program behave differently. The test must then use that input, and its assertion must check the differing behaviour. Mutants the model repeatedly argues are **equivalent** (semantically identical to the original) go to a triage list instead of being counted against the suite.

Example: mutant `day < 1` → `day <= 1` survives because no test uses `day = 1`. A diff-only prompt leaves that step implicit. Our prompt asks for "the boundary value that separates the two" first.

## 2. Research questions

- **RQ1 (Effectiveness):** Does edge-case-guided generation kill more surviving mutants and reach a higher mutation score than (a) a coverage-oriented LLM prompt, (b) a mutation-guided prompt without the edge-case step, and (c) a search-based baseline?
- **RQ2 (Mutant types):** Which mutation operators and which edge-case categories stay hard to kill, and why? Categories: boundaries, empty/null inputs, negative values, exceptional paths.
- **RQ3 (Cost and validity):** What does it cost in LLM calls, tokens and time? How many generated tests are valid, non-flaky and have meaningful assertions? How often are mutants classified as equivalent, and how accurate is that classification on a manually checked sample?

## 3. Current status

| Part | Status |
|---|---|
| Topic choice (#27) | ✅ done |
| Literature review (32 verified references, 1978–2026; all DOI/arXiv/URL links checked on 2026-12-17) | ✅ done: `literature/refs.json`, `literature/verify_report.json` |
| Report: Abstract, I. Introduction, II. Related Work (2.1–2.5 + Table I), References | ✅ generated from `template.docx` by `literature/build_report.py` → `IEEE_Term_Project_Report_27.docx` (jury form removed, references have clickable links). Edit text in the script and rebuild, not in Word. |
| Report: III. Architecture & Method, IV. Results, V. Discussion, VI. Conclusion, Appendix A | ✅ first draft (2026-12-27): text in `literature/report_sections.py`, tables II–IX read from `results/analysis/main/*.csv`; abstract `[BENCHMARKS]`/`[RESULTS]` filled; 5 references added (HumanEval, Wilcoxon, Vargha–Delaney, Arcuri–Briand, Cosmic Ray; 37 total, new ones verified). Superseded by the final paper below. |
| **Final paper (IEEE Transactions template)** | ✅ 2026-12-27: `python literature/figures.py` (Figs. from `results/analysis/main`) then `python literature/build_final.py` → `IEEE_Term_Project_Report_27_final.docx` (9 pages, 8 tables, 5 figures, 39 verified references incl. Cabral 2026, Al-Ahmad 2026). Text in `literature/paper_content.py`; template `Final IEEE format_template.docx`. Run with system `python` (python-docx, matplotlib). Author block filled (Mehmet Özkaya, Dept. of Computer Engineering, Ankara University, e-mail, ORCID); no first-page footnote, header = page number only, no biography; 8 pages; PDF exported next to the docx. No placeholders left. |
| Implementation | ✅ milestones 2–6 (mutation wrapper, LLM client, C0–C3, Pynguin, sandboxed validation) |
| Benchmarks, pilots, main experiment | ✅ 43 subjects; pilots 1–3; main run (Haiku 5.5, 2 repeats) finished 2026-12-27, 227 credits: `results/experiment/main/` |
| Analysis | ✅ `python analysis/analyze.py main` → `results/analysis/main/` (summary.md + CSVs for RQ1–RQ3, `triage_sample.csv` for manual labelling) |

**Main-run findings to report (from `results/analysis/main/summary.md`):** C0+C1 ≈ C0+C2 (75.1 % vs 75.4 % of 205 targets, Wilcoxon p = 0.83, Â12 = 0.505); both ≫ C0 (≈54 %) and B1 Pynguin (≈20 %). C3 kills fewer (≈71 %) because it stops on triaged mutants; ≥ 24 % of its 62 triaged mutants were killed by C1/C2, so they are not equivalent. Many C1 attempts end at `max_tokens` (4096) with no code (thinking uses the budget): 228 of 727 C1 answers vs 99 of 1005 for C2. The Haiku credit model fitted on 1786 billed calls is 0.012 / 0.060 credits per 1k input / output tokens (R² 0.998); the 0.16 / 0.80 figures above are for Sonnet.

Placeholders still open in the report: author name, student ID, e-mail, `[BENCHMARKS]` (abstract and Table I) and `[RESULTS: ...]` (abstract). Language (Python) and tool (Cosmic Ray) are filled in. Section III–VI subsection titles are already renamed to fit our system (3.1–3.4, 4.1–4.3 per RQ, 5.1, 5.2, 6.1); their bodies are empty.

## 4. Open decisions (confirm with the user before coding)

| Decision | Options | Suggested default (to confirm) |
|---|---|---|
| Target language | Python or Java | **Python**: faster to build, simple sandboxing, `pytest` |
| Mutation tool | Python: `mutmut`, `cosmic-ray`. Java: PIT | **mutmut** (simple, active) or **cosmic-ray** (operator-level control, which helps RQ2) |
| Benchmarks | HumanEval / MBPP-style function-level tasks; HumanEval-Java and Leetcode-Java (as in MutGen); a few small real open-source modules | Function-level set (e.g. a HumanEval/MBPP subset, 50–150 functions) + 2–3 small real modules |
| LLM | API model (e.g. Claude, GPT) or local open model (e.g. Llama/Qwen via Ollama) | Whatever the user has access to; keep it behind one interface so models can be swapped |
| Search-based baseline | Pynguin (Python) / EvoSuite (Java) | **Pynguin** if Python |
| Budget | LLM calls per mutant, number of iterations | max 3 attempts per mutant, max 4 rounds per function (MutGen converged at ~4) |

Write the chosen options into `config/default.yaml` and update this file.

**Agreed (2026-12-09):** Python 3.10 + pytest, run on Windows (project `.venv`) · mutation tool **cosmic-ray** · LLM **`claude-sonnet-5-5` via KIE AI gateway** (switched to `claude-haiku-5-5` on 2026-12-26 for budget, see §5) (official `anthropic` SDK with `base_url=https://api.kie.ai/claude` and `auth_token` = key from `KIE_API_KEY`; errors come with HTTP 200 as `{"code":..,"msg":..}`, so check the body. Claude Sonnet 5.5 rejects non-default `temperature`, so no temperature is set: the 5 repeats rely on the model's own non-determinism and use the repeat index in the cache key. Adaptive thinking is on by default and its tokens are billed as output.) · baseline **Pynguin** · budget 3 attempts/mutant, 4 rounds/function. Benchmark set still to be assembled (milestone 7).

## 5. System design

```
           ┌──────────────┐
 source ──▶│ 1. Mutate    │  mutation tool → list of mutants (id, operator, location, diff)
           └──────┬───────┘
                  ▼
           ┌──────────────┐
           │ 2. Run suite │  current tests vs all mutants → killed / surviving / timeout / error
           └──────┬───────┘
                  ▼  surviving mutants
           ┌──────────────────────┐
           │ 3. Edge-case         │  LLM: "Which input makes original and mutant differ?
           │    hypothesis (LLM)  │   Which partition/boundary? Or is it equivalent?"
           └──────┬───────────────┘
        equivalent? ──yes──▶ 6. Equivalence triage list
                  │ no
                  ▼
           ┌──────────────────────┐
           │ 4. Test generation   │  LLM writes a pytest test that uses the hypothesised input
           │    (LLM)             │   and asserts the behaviour that differs
           └──────┬───────────────┘
                  ▼
           ┌──────────────────────┐
           │ 5. Validate & check  │  must (a) compile/import, (b) PASS on original,
           │                      │   (c) be stable over 3 reruns, (d) contain an assertion,
           │                      │   (e) FAIL on the target mutant → killed
           └──────┬───────────────┘
        failed? ──▶ repair prompt with error message (bounded attempts) ──▶ back to 4
                  ▼
           add test to suite → re-run all mutants → next round (until budget or no survivors)
```

### Generation configurations (for RQ1)

| ID | Name | What the LLM gets |
|---|---|---|
| C0 | `coverage_prompt` | Source code only, "write unit tests with high coverage" |
| C1 | `mutation_prompt` | Source + surviving mutant diff (MuTAP/MutGen-style), "write a test that kills it" |
| C2 | `edgecase_prompt` (**ours**) | Source + mutant diff → **edge-case hypothesis step** → test targeting that input |
| C3 | `edgecase_prompt + triage` (**ours, full**) | C2 + equivalence triage |
| B1 | `pynguin` | Search-based baseline (no LLM) |

All LLM configurations share the same model, temperature, budget and validation step. Only the prompt strategy differs.

**Experiment design (agreed 2026-12-26):** round 0 is C0 (it starts from the original tests). The mutants that survive the original tests + C0 tests are the targets of C1 / C2 / C3 (rounds 1–4), as in MuTAP and MutGen. So RQ1 compares C0 alone, C0+C1, C0+C2, C0+C3 and B1 (Pynguin) on the same subjects. Reason: on the toy module C0 alone killed 34/34 survivors, so the per-mutant strategies only matter for the hard mutants left after a normal LLM suite.

**Pynguin:** 0.48.0 runs natively on Windows from its own venv (`.venv-pynguin`, path in `config/default.yaml` → `baselines.pynguin_python`); no Docker or WSL needed. It needs `PYNGUIN_DANGER_AWARE=1`, gets a temp copy of the subject, and its output is measured with the same suite evaluator as C0 (`pipeline/suite.py`). With default settings it stops as soon as it reaches full coverage (6 s on the toy module).

**Budget decisions (agreed 2026-12-26, credit limit 700):** a full run (43 subjects × 5 repeats, all survivors) was estimated at ~2000 credits, so: (1) a fixed random **sample of at most 5 surviving mutants per subject** (205 mutants, seed 2026), the same for every strategy and repeat; (2) **3 repeats** instead of 5; (3) **2 rounds** instead of 4; (4) **`effort: low`** for every LLM call (tested on KIE: −37 % output tokens, −26 % credits on a C2 hypothesis prompt). Estimate: ~163 credits per repeat, ~490 in total; pilot (8 subjects, 1 repeat) ~43. Measured credit model: credits ≈ 0.16 × input k-tokens + 0.80 × output k-tokens (output includes thinking). Runner: `python -m mutant2edge.experiments NAME [--estimate] [--workers N]`, output in `results/experiment/NAME/`. `--workers 4` runs 4 subjects at once in threads (each with its own LLM client and usage stats; results do not depend on it). The main run did repeat 0 and 18 subjects of repeat 1 sequentially (~8 min per subject-repeat), the rest with 4 workers. Report these reductions as threats to validity.

**Pilot findings and model switch (agreed 2026-12-26):** pilot 1 (Sonnet 5.5, 103 credits) showed the model "killing" equivalent mutants with tests that read the source (`inspect.getsource`); 18 of 44 per-mutant kills. After that was blocked, pilot 2 (stopped at 153 credits) showed tests that patch `builtins.range` / `f.__globals__` or feed int subclasses with rigged operators (11 of 30 kills). Both are now rejected by validation (`inspects_source`, `patches_internals` in `pipeline/validate.py`; dropped from C0/Pynguin suites) and forbidden in the prompts. This specification gaming is a result for RQ3; keep pilot logs in `results/experiment/pilot*/`. Real cost with Sonnet was ~13–19 credits per subject per repeat, so the **model is now `claude-haiku-5-5`** (≈4× cheaper on the same hypothesis prompt: 0.11 vs 0.41 credits), effort = model default, `max_output_tokens` 4096, **43 subjects × 2 repeats**, credit limit 400 per experiment folder (~260 of the 700 total already spent on pilots 1–2).

### Structured LLM outputs (parse JSON, never free text)

Edge-case hypothesis step:
```json
{
  "mutant_id": "m_0042",
  "verdict": "killable | likely_equivalent",
  "edge_case_category": "boundary | empty | null_none | negative | zero | large | exception | type | other",
  "distinguishing_input": "is_valid_day(1)",
  "expected_original": "False",
  "expected_mutant": "True",
  "reasoning": "short explanation"
}
```
Test generation step returns only a code block with one pytest function named `test_mutant_<id>_<category>`.

Prompts live as versioned text files in `prompts/` (never inline in code). Log every prompt and response.

## 6. Metrics and experiment protocol

- **Mutation score** = killed / (total − confirmed equivalent). Also report the raw score without excluding equivalent mutants.
- Killed / surviving counts **per operator** and **per edge-case category** (RQ2).
- Line and branch coverage (secondary, via `coverage.py`).
- Test validity: % that import, % passing on the original, % flaky (unstable over 3 reruns), % without assertions.
- Cost: LLM calls, input/output tokens, wall-clock time, estimated $ for API models.
- Equivalence triage: on a random sample of `likely_equivalent` mutants, label manually (2 raters if possible) and report precision.
- **Repeats:** each configuration runs **2 times** (reduced from 5 for budget, see §5) with a different repeat index (LLM output is non-deterministic; Pynguin gets seeds 1–2). Report median and spread.
- **Statistics:** Wilcoxon signed-rank test (paired per subject function) and Vargha–Delaney Â12 effect size. Report every p-value, not only significant ones.
- Record model name, version/snapshot and run date in every result file (models change over time; this is a threat to validity).

## 7. Proposed repository layout

```
mutant2edge/
├── CLAUDE.md                 # this file
├── README.md                 # how to install and run
├── pyproject.toml
├── config/
│   └── default.yaml          # language, tool, model, budgets, seeds, paths
├── prompts/
│   ├── c0_coverage.txt
│   ├── c1_mutation.txt
│   ├── c2_hypothesis.txt
│   ├── c2_generate.txt
│   └── repair.txt
├── src/mutant2edge/
│   ├── mutation/             # wrapper around mutmut/cosmic-ray: generate, run, parse results
│   ├── llm/                  # one client interface + providers, response cache, token accounting
│   ├── pipeline/             # hypothesis → generate → validate → repair loop, configurations C0–C3
│   ├── sandbox/              # run tests in isolated subprocess/container with timeouts
│   ├── triage/               # equivalence list + sampling for manual labelling
│   ├── metrics/              # mutation score, coverage, validity, cost
│   └── experiments/          # runner for configs × subjects × repeats, writes results/
├── benchmarks/               # subject functions/modules + their original tests
├── results/                  # raw JSONL logs + aggregated CSVs (gitignored if large)
├── analysis/                 # notebooks/scripts: tables and figures for Section IV
└── tests/                    # unit tests for our own pipeline
```

## 8. Engineering rules

- **Reproducibility first:** every run writes a JSONL log (config hash, model, prompt version, seed, raw response, parsed output, test result). Results must be regenerable from logs.
- **Cache LLM responses** keyed by (model, prompt version, input hash, seed) so reruns and debugging don't cost money.
- **Sandbox generated code:** run generated tests in a subprocess (ideally a container) with a timeout, no network, and a temp working dir. Never `exec` LLM output in the main process.
- **Secrets:** API keys only via environment variables / `.env` (gitignored). Never commit them.
- **Our own code is tested:** unit tests for parsers, score calculation and the validation step.
- Small, reviewable commits. Explain each change to the user in Turkish.
- Don't invent numbers. Results, tables and figures in the report come only from `results/`.

## 9. Milestones

1. [x] Agree on open decisions (§4) → `config/default.yaml`
2. [x] Mutation wrapper: generate mutants for one example function, run existing tests, list survivors
3. [x] LLM client + cache + token accounting
4. [x] C1 (mutation prompt) end-to-end on 1 function → validation step working
5. [x] C2 hypothesis + generation; C3 triage
6. [x] C0 and Pynguin baseline
7. [x] Benchmark set assembled (subjects + original tests)
8. [x] Pilot run (small subset, 1 repeat) → fix issues, estimate cost
9. [x] Full experiment (all configs × 43 subjects × 2 repeats, sample of ≤ 5 survivors per subject)
10. [x] Analysis scripts → tables for RQ1–RQ3 (figures still to do for the report)
11. [x] Labelling of equivalence sample (30/30 equivalent; labelled by the author: code analysis + differential testing, `analysis/triage_labels.csv`, `analysis/triage_differential.py`)
12. [ ] Write report Sections III–VI into the IEEE template; fill remaining placeholders
13. [ ] Replication package (code, prompts, configs, logs) + README

## 10. Report mapping (course IEEE template)

| Template section | What goes there |
|---|---|
| III. System Architecture & Methodology | §5 pipeline + figure, prompts (§5), validation rules, configurations C0–C3/B1, benchmarks, tools and model versions, metrics and statistics (§6). Rename 3.1–3.3 subsection titles to fit. |
| IV. Experimental Results | One subsection per RQ, answer first, then tables/figures from `results/` |
| V. Discussion & Limitations | Why edge-case hypotheses helped or not; threats: internal (LLM randomness, prompt sensitivity), external (benchmarks, one language, one model), construct (mutation score as proxy, equivalent mutants), conclusion (repeats, statistics), training-data leakage. Keep 5.2 (Academic Integrity / AI-use statement) and fill in how AI tools were used. |
| VI. Conclusion | Summary, answers to RQ1–RQ3, future work |

## 11. Key related work to build on (from our literature review)

- **MutGen** (Wang et al., TSE 2026, arXiv:2506.02954): closest baseline idea. Feeds live and uncovered mutants iteratively (up to ~4 rounds) and repairs failing tests. Its failure analysis shows that boundary, return-value and void-call mutants stay alive, which is our motivation.
- **MuTAP** (Dakhel et al., IST 2024): surviving mutants added to the prompt one at a time (Python, MutPy).
- **ACH** (Harman et al., FSE 2025): Meta's industrial system. Its LLM equivalence detector is a reference point for our triage step.
- **AdverTest** (Chang et al., ISSTA 2026) and **ADIT** (Lee et al., ICLR 2026): adversarial test agent vs mutant agent.
- **Blind-spot analysis** (Shi et al., 2026 preprint): LLM tests rarely exercise null, negative and empty inputs. These define our edge-case categories.
- **Zhao et al.** (ISSTA 2026): when mutation score is a valid proxy for LLM tests. Our setting (code assumed correct, seeded faults) is the one where it is informative.
- **Tian et al.** (ISSTA 2024): LLMs for equivalent mutant detection.

Also closely related: **LLMutantKiller** (Khalili et al., ISSTA 2026, kills StrykerJS survivors) and **LLM-Pyro** (Chang et al., SAST 2026, Python LLM mutants + LLM equivalence triage; no test generation). Note: ADIT is an ICLR 2026 *workshop* poster, not a main-track paper.

Full reference list with DOIs: see `literature/refs.json` and the References section of the report.
