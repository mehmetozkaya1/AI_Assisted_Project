"""Content of the final paper (IEEE Transactions template), used by build_final.py.

Every number in the tables is read from results/analysis/main/*.csv (written by analysis/analyze.py).
Numbers in the prose were copied from the same files (summary.md); rerun the analysis and check them if the
experiment changes. The example in Fig. 2 is copied from results/experiment/main/mutants.jsonl.

Blocks: ("h1", text) section heading, ("h2", text) subsection heading, ("drop", text) first paragraph of the
paper with a drop cap, ("p", text), ("bullet", text), ("table", name), ("fig", name), ("listing", name).
Inline markup: [@key] citations, `code`, *italic*, {T:name} / {F:name} table and figure numbers (resolved by
order of appearance).
"""
from __future__ import annotations

import csv
from pathlib import Path

ANALYSIS = Path(__file__).resolve().parent.parent / "results" / "analysis" / "main"
FIGURES = Path(__file__).resolve().parent / "figures"

TITLE = ("Turning Surviving Mutants into Edge-Case Tests: Mutation-Guided Unit Test Generation with "
         "Large Language Models")
AUTHOR = "[Student Name Surname]"
HEADER = "COM4541 AI-Assisted Software Engineering, Term Project #27"
FOOTNOTE = [
    "Submitted on [submission date] as the term project (Project #27) of the course COM4541 AI-Assisted "
    "Software Engineering, Ankara University, Ankara, T\u00fcrkiye.",
    "[Student Name Surname] is with the Department of [Department Name], Ankara University, Ankara, "
    "T\u00fcrkiye (e-mail: [e-mail address]; student ID: [student ID]).",
    "The prompts, configurations, raw LLM logs and analysis scripts of this study are part of its "
    "replication package.",
]

ABSTRACT = (
    "Large language models (LLMs) write unit tests that compile and cover most of the code, yet many of "
    "these tests miss faults. Mutation-guided generators show the model a surviving mutant and ask for a "
    "test that kills it, but they leave implicit the step of finding an input on which the original and "
    "the mutant behave differently. This study makes that step explicit. For each surviving mutant of a "
    "Python function, the LLM first returns a structured edge-case hypothesis (the distinguishing input, "
    "the output expected from each version, and a verdict on whether the mutant is equivalent) and then "
    "writes a pytest test for that input. A test is kept only if it passes on the original, is stable "
    "over reruns, contains an assertion, neither inspects nor patches the code, and fails on the mutant. "
    "Four prompt strategies and the search-based tool Pynguin were compared on 43 Python subjects and 205 "
    "sampled surviving mutants, with Claude Haiku 5.5 and two repeats. Mutation-guided prompts killed 75% "
    "of the targets, against 54% for a coverage-oriented LLM suite and 20% for Pynguin, but the hypothesis "
    "step added no kills over a diff-only prompt (75.4% vs. 75.1%, p = 0.83). The model's verdict was "
    "informative: when it named a distinguishing input, its test killed the mutant in 96% of the cases, "
    "and most targets left alive were ones it judged equivalent, although at least 24% of its triage "
    "decisions were wrong. Pilot runs also exposed specification gaming, such as tests that read the "
    "source or patch built-ins, which the validation step now rejects."
)
INDEX_TERMS = ("Edge-case testing, equivalent mutants, large language models, mutation testing, "
               "specification gaming, unit test generation.")

# ============================================================================================== I
INTRO = [
    ("h1", "I. Introduction"),
    ("drop", "Unit test generation with large language models (LLMs) has moved within a few years from "
             "research prototypes to tools and industrial deployments [@schafer2024; @yuan2024; "
             "@alshahwan2024; @ryan2024; @pizzorno2025]. TestPilot, for example, reached a median "
             "statement coverage of 70.2% on 25 npm packages without any fine-tuning [@schafer2024]. "
             "Coverage is still the yardstick most of this work reports, but coverage measures what a test "
             "executes, not what it checks. Inozemtseva and Holmes showed that coverage is not strongly "
             "correlated with suite effectiveness once suite size is controlled [@inozemtseva2014], and "
             "Wang et al. report generated suites that reach 100% coverage while killing only 4% of the "
             "mutants of the same code [@wang2026mutgen]."),
    ("p", "Mutation testing offers a stricter measure [@demillo1978; @jia2011; @papadakis2019]. A mutation "
          "tool injects small syntactic faults, called mutants, into the program; a test kills a mutant if "
          "it passes on the original and fails on the mutant. Mutant detection is coupled with the "
          "detection of real faults [@just2014], and a recent replication found that mutation score stays "
          "a meaningful signal for LLM-generated tests when the code under test can be assumed correct "
          "[@zhao2026]. That is the setting of this study. A surviving mutant then means one of two "
          "things: either it is equivalent to the original, or the suite is missing a test [@khalili2026]."),
    ("p", "When an LLM-generated suite misses a mutant, the problem is usually the choice of inputs, not a "
          "lack of execution. In MutGen's analysis of the boundary mutant `day < 1` \u2192 `day <= 1`, "
          "models tended to test representative invalid values such as `day = 0` and valid values far "
          "from the boundary, and rarely produced the `day = 1` case that tells the two programs apart "
          "[@wang2026mutgen]. A larger blind-spot study points the same way: LLM-generated tests covered "
          "null, negative and empty arguments in only 34.8%, 23.8% and 38.8% of the applicable cases, "
          "against more than 93% for boolean arguments [@shi2026]. These are the classical boundary-value "
          "and partition cases of test design [@myers2011]."),
    ("p", "Mutation-guided generators already show the model a surviving mutant and ask for a test that "
          "kills it [@dakhel2024; @wang2026mutgen; @harman2025; @chang2026advertest; @khalili2026]. The "
          "model still has to work out, implicitly, which input separates the original from the mutant, "
          "and whether such an input exists at all. The second question is the equivalent mutant problem, "
          "which has resisted a general solution for decades [@madeyski2014]. Equivalent mutants are a "
          "minority in real code (a median of 2.97% across seven Java projects [@kushigian2024]), but a "
          "generator that does not recognize them spends its budget on mutants no test can kill."),
    ("p", "This study turns the implicit step into an explicit, checkable one. For each surviving mutant of "
          "a Python function, a first prompt asks the LLM for an *edge-case hypothesis* in JSON: a verdict "
          "(killable or likely equivalent), an edge-case category, the distinguishing call, and the output "
          "expected from the original and from the mutant. A second prompt turns the hypothesis into one "
          "pytest function, which is accepted only if it passes on the original, is stable over three "
          "reruns, contains an assertion and fails on the mutant. Mutants that the model judges equivalent "
          "twice can be moved to a triage list instead of being counted against the suite. Three research "
          "questions guide the evaluation:"),
    ("bullet", "*RQ1 (Effectiveness):* Does edge-case-guided generation kill more surviving mutants than a "
               "coverage-oriented LLM prompt, a mutation-guided prompt without the hypothesis step, and the "
               "search-based tool Pynguin?"),
    ("bullet", "*RQ2 (Mutant types):* Which mutation operators and edge-case categories stay hard to kill, "
               "and why?"),
    ("bullet", "*RQ3 (Cost and validity):* What does the approach cost in LLM calls, tokens and time, how "
               "many generated tests are valid, and how accurate is the equivalence triage?"),
    ("p", "The study contributes an edge-case-guided generation loop in which the input hypothesis and the "
          "test are separate, structured LLM outputs; a controlled comparison of four prompt strategies "
          "that share one model, budget and validation step, against Pynguin, with paired statistics; "
          "evidence of specification gaming by the LLM together with validation rules that reject it; and "
          "a replication package with prompts, logs and analysis scripts. Section II reviews related "
          "work, Section III describes the system and the experimental setup, Section IV answers the "
          "research questions, Section V discusses the results and their limits, and Section VI "
          "concludes."),
]

# ============================================================================================= II
RELATED = [
    ("h1", "II. Related Work"),
    ("h2", "A. Mutation Testing and the Equivalent Mutant Problem"),
    ("p", "Mutation testing goes back to DeMillo, Lipton and Sayward [@demillo1978] and has been surveyed in "
          "depth by Jia and Harman [@jia2011] and Papadakis et al. [@papadakis2019]. Its appeal as an "
          "adequacy criterion rests on two findings: mutant detection is coupled with real-fault detection "
          "[@just2014], whereas coverage alone is a weak predictor of effectiveness [@inozemtseva2014]. Its "
          "main practical obstacle is the equivalent mutant, a syntactic change that does not alter "
          "behavior and therefore cannot be killed. Madeyski et al. reviewed the techniques proposed "
          "against this problem and found none that solves it in general [@madeyski2014]. Kushigian et al. "
          "labeled 1,992 mutants from seven open-source Java projects and found 215 equivalent ones; many "
          "followed programming patterns that simple AST analyses can detect [@kushigian2024]. For "
          "function-level subjects with a few dozen mutants each, even a handful of equivalent mutants "
          "moves the score noticeably, so this study reports equivalence separately from the raw score."),
    ("h2", "B. Automated and LLM-Based Unit Test Generation"),
    ("p", "Search-based tools such as EvoSuite for Java [@fraser2011] and Pynguin for Python "
          "[@lukasczyk2022] generate tests by optimizing coverage goals; Pynguin is the non-LLM baseline of "
          "this study, as it was for MuTAP [@dakhel2024]. LLM-based generators produce more readable tests "
          "but bring their own failure modes. TestPilot re-prompts the model with the failing test and its "
          "error message [@schafer2024]. Yuan et al. found that ChatGPT's tests often failed to compile or "
          "run, mostly because of incorrect assertions, although the passing tests matched manual tests in "
          "coverage and readability [@yuan2024]. Meta's TestGen-LLM improves existing test classes and "
          "keeps only candidates that pass its filters [@alshahwan2024]. SymPrompt splits generation into "
          "prompts aligned with execution paths [@ryan2024], and CoverUp feeds coverage gaps back to the "
          "model, reaching a median line and branch coverage of 80% on Python modules against 47% for "
          "CodaMosa [@pizzorno2025]."),
    ("p", "Large empirical studies show how sensitive these results are to the setup. Yang et al. evaluated "
          "five open-source LLMs on 17 Java projects and found a strong influence of prompt design "
          "[@yang2024]. Ou\u00e9draogo et al. analyzed 216,300 generated tests and found that hallucinated "
          "symbols and APIs still caused compilation failure rates of up to 86% [@ouedraogo2026]. A "
          "systematic review of 178 publications concludes that iterative validation and repair make tests "
          "executable, but that their effect on oracle correctness and fault detection varies [@chu2026]. "
          "Two 2026 studies compare prompt strategies with mutation scores directly. Cabral et al. "
          "generated 1,200 suites for 16 Java classes with three LLMs and five prompting strategies and "
          "found no statistically significant difference between strategies in mutation-testing "
          "effectiveness; their surviving mutants pointed to weak boundary values and alternative branches "
          "[@cabral2026]. Al-Ahmad et al. crossed four prompts with ten LLM configurations on 100 Python "
          "classes (4,000 suites, Cosmic Ray): no prompt dominated, and model choice had an effect on "
          "mutation score about 3.9 times larger than prompt choice [@alahmad2026]. Leunig, finally, found "
          "that sampling temperature mattered little for coverage, mutation score and bug detection, while "
          "reasoning effort mattered more [@leunig2026]. Across this work fault detection is measured, but "
          "rarely steered."),
    ("h2", "C. Mutation-Guided LLM Test Generation"),
    ("p", "The closest work uses surviving mutants as feedback for the generator ({T:related}). MuTAP "
          "augments the prompt with surviving MutPy mutants of Python functions and reached a mutation "
          "score of 93.57% on synthetic faults of HumanEval programs [@dakhel2024]. MutGen gives the LLM "
          "both live and uncovered PIT mutants of Java functions, adds a fixing step for failing "
          "assertions, and iterates; on 204 subjects it killed 93.3% and 94.7% of the mutants of its two "
          "benchmarks, and its authors call for more fine-grained semantic guidance [@wang2026mutgen]. "
          "Meta's ACH generates mutants for a specific concern (privacy) and tests that kill them; "
          "engineers accepted 73% of its tests [@harman2025]. LLMutantKiller targets StrykerJS survivors "
          "in 13 JavaScript and TypeScript applications and killed up to 95.3% of the survivors classified "
          "as behavior-changing, noting that explaining why a mutant survives \u201coften involves "
          "complex, non-local reasoning\u201d [@khalili2026]."),
    ("p", "A second group makes the mutants adversarial. In AdverTest, a mutant agent searches for the "
          "blind spots of the current suite while a test agent tries to kill its mutants; on Defects4J the "
          "approach improved the fault detection rate by 8.56% over the best LLM-based baseline "
          "[@chang2026advertest]. ADIT pairs an attacker LLM, which injects subtle bugs, with a defender "
          "LLM that refines the suite [@lee2026adit]. PRIMG ranks surviving mutants of Solidity contracts "
          "with a model trained on mutant subsumption graphs before asking an LLM for tests [@bouafif2025]. "
          "In all of these systems the step from mutant to distinguishing input happens inside the model. "
          "Based on the published descriptions, none of them asks for that input as a separate, structured "
          "output before a test is written. This intermediate artifact is what the present study tests: it "
          "should make boundary and partition reasoning harder to skip, and it makes failed attempts "
          "easier to diagnose."),
    ("table", "related"),
    ("h2", "D. LLMs for Mutant Generation and Equivalence Detection"),
    ("p", "LLMs are also used on the mutant side. On 851 real Java bugs, LLM-generated mutants detected "
          "76.47% of the bugs against 44.15% for rule-based tools, but were more often non-compilable, "
          "duplicated or equivalent [@wang2026llmmut]. For equivalence detection, Tian et al. found on "
          "3,302 Java mutant pairs that LLM-based techniques outperformed earlier ones by 35.69% in F1-score "
          "on average [@tian2024]; the extended study adds C mutant pairs [@shu2026]. ACH's LLM equivalence "
          "detector reached a precision of 0.79 and a recall of 0.47, rising to 0.95 and 0.96 with simple "
          "pre-processing [@harman2025]. LLM-Pyro, the closest work in Python, couples LLM mutant "
          "generation with an LLM oracle that labels survivors as equivalent, non-equivalent or unknown, "
          "but does not generate tests [@chang2026pyro]. Here the verdict comes out of the hypothesis step "
          "itself: if the model cannot name an input that separates the two programs, it has to say so. A "
          "model that fails to find such an input may also label a killable mutant as equivalent, so the "
          "triage list is checked rather than trusted."),
    ("h2", "E. Evaluation Validity and Edge-Case Blind Spots"),
    ("p", "Shi et al. analyzed 14,320 tests generated by four LLMs under four prompting strategies: 19.7% "
          "failed to execute, and coverage of null, negative and empty arguments stayed far below that of "
          "ordinary values [@shi2026]. Their categories map onto the edge-case categories used here "
          "(boundary, empty, null/None, negative, exception), which lets RQ2 ask whether an explicit "
          "hypothesis closes these gaps or only exposes them. Zhao et al. replicated the classic "
          "coverage\u2013mutation\u2013real-bug correlation studies on LLM-generated suites and found both "
          "proxies informative when the code given to the model can be assumed correct, and unreliable "
          "when it may already contain the bug [@zhao2026]. This study stays in the first scenario. "
          "Because LLM output is non-deterministic [@yang2024; @leunig2026], every configuration is run "
          "twice and compared with paired statistics."),
]

# ============================================================================================ III
METHOD = [
    ("h1", "III. System Architecture and Methodology"),
    ("h2", "A. Pipeline Overview"),
    ("p", "The system, *mutant2edge*, is a Python 3.10 package that turns the surviving mutants of a module "
          "into pytest tests ({F:pipeline}). Cosmic Ray 8.9.0 [@cosmicray] applies all of its core "
          "operators to the module and records, for each mutant, the operator, the line and the unified "
          "diff. The existing tests run against every mutant (timeout three times the baseline test time, "
          "at least 5 s); mutants that no test kills are the surviving mutants. For one surviving mutant, "
          "the LLM receives the source, the existing tests and the diff and returns an edge-case "
          "hypothesis; a second prompt turns it into a test. The test is validated in a sandbox, and if it "
          "is rejected, a repair prompt receives the test and the reason, up to three attempts per mutant "
          "and round. An accepted test joins the suite and is also run against the other targets of the "
          "same module, so cross-kills cost no LLM call. The next round shows the model the enlarged suite "
          "and the mutants still alive."),
    ("fig", "pipeline"),
    ("p", "Every step writes a JSONL record, so all results in Section IV can be recomputed from the logs. "
          "All LLM calls go through one client that adds retries, a disk cache keyed by model, prompt "
          "version, prompt hash and repeat index, and token and credit accounting; a stopped run can be "
          "resumed without paying twice."),
    ("h2", "B. Prompts and Structured Outputs"),
    ("p", "The prompts are versioned text files (`c0_coverage`, `c1_mutation`, `c2_hypothesis`, "
          "`c2_generate`, `repair`), and the version is stored with every call. C0 receives the module and "
          "its tests and is asked for a pytest file with high line and branch coverage. C1 follows MuTAP "
          "and MutGen [@dakhel2024; @wang2026mutgen]: source, tests and the mutant diff, with the request "
          "for one test that passes on the original and fails on the mutant. The C2 hypothesis prompt "
          "shows the same context but says *Do not write the test yet* and asks for one concrete call on "
          "which the two versions differ, pointing at comparison boundaries, empty or `None` inputs, zero, "
          "negative and very large values, and exceptions [@myers2011; @shi2026]. Its answer must be a "
          "single JSON object with the fields `verdict`, `edge_case_category`, `distinguishing_input`, "
          "`expected_original`, `expected_mutant` and `reasoning`; an answer that does not parse is asked "
          "again. The generation prompt then requires a test named `test_mutant_<id>_<category>` that "
          "calls the hypothesized input and asserts the original's behavior. {F:example} shows one "
          "hypothesis and test from the main run."),
    ("listing", "example"),
    ("p", "All prompts share the same test rules: plain `assert` or `pytest.raises`; no fixtures, "
          "randomness, files or network; only observable behavior of public functions. After the pilot "
          "runs (Section IV-C) the rules were extended to forbid reading source code, patching built-ins, "
          "globals or module attributes, mocks, and classes that override operators."),
    ("p", "The model is Claude Haiku 5.5 (`claude-haiku-5-5`), reached through the KIE AI gateway with the "
          "official Anthropic SDK, with adaptive thinking at the model's default effort and at most 4096 "
          "output tokens per answer, thinking included. No temperature is set, because the model family "
          "rejects non-default values; the repeats rely on the model's own sampling, and the repeat index "
          "is part of the cache key. The same model and settings serve C0 to C3."),
    ("h2", "C. Validation, Sandboxing and Equivalence Triage"),
    ("p", "Generated code never runs in the main process. Each test is written into a fresh temporary copy "
          "of the subject and run with pytest in a subprocess with a 10 s timeout. The validator returns "
          "the first stage that fails. Static checks come first: a code block exists, parses, defines a "
          "test function with an assertion, and does not read source code (`inspect`, `__code__`, file "
          "reads of the module), patch internals (`builtins`, `__globals__`, `monkeypatch`, mocks, "
          "operator-overriding classes) or use private names. Then the test must import and pass on the "
          "original, pass in three reruns (otherwise it is flaky), and fail on the target mutant, which is "
          "then killed. The same checks filter whole C0 and Pynguin suites before they are measured."),
    ("p", "Equivalence triage separates C3 from C2. In C2 the first parsable hypothesis is used whatever "
          "its verdict, so a test is generated even when the model calls the mutant likely equivalent. In "
          "C3 a *likely equivalent* verdict is requested a second time without the cache; if both calls "
          "agree, no test is generated and the mutant moves to the triage list. Because the verdict is the "
          "model's own, it is checked twice: automatically, against the kills of C1 and C2 on the same "
          "mutant, and by hand on a random sample."),
    ("h2", "D. Experimental Setup"),
    ("p", "*Subjects:* The benchmark has 43 subjects ({T:subjects}). Forty are HumanEval tasks [@chen2021]: "
          "the module is the task prompt plus its canonical solution, and the existing tests are the first "
          "two assertions of the task's checker, a deliberately weak suite so that mutants survive. The "
          "tasks were chosen before any experiment ran: standard library only, both assertions passing "
          "(160 of 164), then the 40 with the highest cyclomatic complexity. Three are unchanged modules "
          "from PyPI with their own test suites: `roman` 4.2, `toposort` 1.10 and `pytimeparse` 1.1.8."),
    ("table", "subjects"),
    ("p", "*Sample and protocol:* Running every surviving mutant five times through every strategy was "
          "estimated at about 2000 gateway credits, against a budget of 700. We therefore drew once, with a "
          "fixed seed (2026), at most five surviving mutants per subject, 205 targets in total, and used "
          "the same targets for every strategy and repeat. C0 runs first, as round 0. The targets it "
          "leaves alive are the input of C1, C2 and C3, which run for at most two rounds with three "
          "attempts per mutant and round; their suites include the C0 tests, so the comparison is C0 alone "
          "against C0+C1, C0+C2 and C0+C3. Pynguin 0.48.0 [@lukasczyk2022] runs on the same subjects with "
          "a 60 s search budget and seeds 1 and 2, and its suite is measured with the same evaluator. Each "
          "configuration runs twice ({T:configs})."),
    ("table", "configs"),
    ("p", "*Metrics:* The main metric is the share of targets killed per subject and repeat. Triaged "
          "mutants count as not killed in this raw score; Section IV-C reports how many of them are "
          "equivalent. We also report the *gain*, the share of the targets left by C0 that a strategy "
          "kills; kills per mutation operator family and edge-case category (RQ2); and LLM calls, tokens, "
          "credits, time and the validation stage reached by every generated test (RQ3)."),
    ("p", "*Statistics:* Strategies are compared per subject on the mean score over the two repeats with "
          "the two-sided Wilcoxon signed-rank test [@wilcoxon1945], dropping tied pairs, and the "
          "Vargha\u2013Delaney \u00c2\u2081\u2082 effect size [@vargha2000; @arcuri2011] with the usual "
          "thresholds (negligible below 0.06 from 0.5, small below 0.14, medium below 0.21). All p-values "
          "are reported, without correction for multiple comparisons."),
    ("p", "*Runs:* The main experiment ran on 26\u201327 December 2026 on a Windows 11 laptop (Python "
          "3.10.11, pytest, Cosmic Ray 8.9.0, Pynguin 0.48.0). Three pilot runs on eight subjects preceded "
          "it and led to the extra validation rules and to the switch from Claude Sonnet 5.5 to the "
          "cheaper Claude Haiku 5.5."),
]

# ============================================================================================= IV
RESULTS = [
    ("h1", "IV. Experimental Results"),
    ("h2", "A. RQ1: Effectiveness"),
    ("p", "*Answer:* Mutation-guided generation clearly beats a coverage prompt and Pynguin, but the "
          "edge-case hypothesis adds nothing measurable on top of the plain mutant diff: C0+C2 and C0+C1 "
          "kill almost the same targets."),
    ("p", "{T:rq1} gives the kills per repeat and {F:outcomes} the outcome of every target instance. C0 "
          "alone killed 109 and 112 of the 205 targets, and Pynguin 46 and 36. With the C0 tests included, "
          "C1 killed 154 targets in both repeats and C2 154 and 155 (medians 75.1% and 75.4%). Of the 189 "
          "target instances that C0 left alive over the two repeats, C1 killed 46.0%, C2 46.6% and C3 "
          "36.5%. C3 kills fewer because it stops working on the mutants it triages (118 triage "
          "decisions); it is evaluated as a triage method in Section IV-C."),
    ("table", "rq1"),
    ("fig", "outcomes"),
    ("p", "The paired tests in {T:rq1_tests} confirm the picture. C2 and C1 obtained the same score on 37 of "
          "the 43 subjects (p = 0.83, \u00c2\u2081\u2082 = 0.51). Both differ from C0 alone with "
          "p < 0.001 and a medium effect, and every LLM configuration differs from Pynguin with a large "
          "effect (\u00c2\u2081\u2082 between 0.75 and 0.90). C3 scores lower than C1 (p = 0.011) and C2 "
          "(p = 0.005); the effect sizes are negligible because most subjects are tied."),
    ("table", "rq1_tests"),
    ("p", "The two strategies also kill the *same* mutants. Over the 410 target instances (205 targets, two "
          "repeats), 303 were killed by both, 96 by neither, 6 only by C2 and 5 only by C1. The results "
          "are stable: an LLM strategy gave the same outcome (killed, triaged or alive) to 97.1\u201398.5% "
          "of the targets in both repeats, Pynguin to 88.3%."),
    ("h2", "B. RQ2: Hard-to-Kill Operators and Edge-Case Categories"),
    ("p", "*Answer:* Relational-operator mutants are the hardest: C0 kills only 38% of them, and they make "
          "up more than half of the mutants that no strategy kills. What separates easy from hard targets "
          "is less the edge-case category than the model's own verdict on the mutant."),
    ("p", "{T:rq2_ops} groups the targets by Cosmic Ray operator family. Comparison-operator mutants (for "
          "example `<` to `<=`) are the most frequent among the survivors and the ones C0 handles worst; "
          "the per-mutant strategies recover 45\u201348% of what C0 leaves of them. Binary-operator "
          "mutants are mostly killed by C0 (75%), but the remainder is hard for every strategy (31%). "
          "Forty-seven of the 205 targets (22.9%) were killed by no strategy in any repeat: 27 comparison, "
          "10 binary-operator, 9 number and 1 boolean-operator mutant. C3 triaged every one of them as "
          "equivalent in at least one repeat, so they are the main candidates for equivalent mutants."),
    ("table", "rq2_ops"),
    ("p", "{F:verdicts} splits the targets left by C0 by the verdict of the first C2 hypothesis. In 124 of "
          "173 first hypotheses (71.7%) the model called the mutant likely equivalent. When it called the "
          "mutant killable, the resulting test killed it in 47 of 49 cases (95.9%); when it called it "
          "equivalent, the mutant was still killed in 25 cases (20.2%), 17 of them by the test generated "
          "from that very hypothesis. Hard mutants are thus the ones for which the model finds no "
          "distinguishing input, and the hypothesis step makes this visible rather than solving it."),
    ("fig", "verdicts"),
    ("p", "{T:rq2_cats} uses the category of the first C2 hypothesis. The model put most mutants in the "
          "*boundary* (80) and *other* (61) categories, which succeed less than half of the time; the rare "
          "*large*, *type*, *negative* and *exception* hypotheses always led to a kill. Some hypotheses "
          "showed real semantic insight. For identity mutants such as `idx != idx2` \u2192 "
          "`idx is not idx2`, the model reasoned that CPython caches only the integers from \u22125 to 256 "
          "and built inputs with more than 256 elements, which killed mutants that look equivalent at "
          "first sight (subjects he_000, he_012, he_020 and he_132)."),
    ("table", "rq2_cats"),
    ("h2", "C. RQ3: Cost, Test Validity and Equivalence Triage"),
    ("p", "*Answer:* C1 and C2 cost the same, about 1.3 credits per extra killed target; C2 uses more calls "
          "and input tokens but fewer output tokens, because far fewer of its answers are cut off. "
          "Accepted tests are valid and none was flaky, but the model repeatedly tried to game the oracle, "
          "and at least a quarter of the triage decisions are wrong."),
    ("p", "*Cost:* {T:rq3_cost} lists calls, tokens, credits and time over all 86 subject-repeats. A linear "
          "model fitted on the 1786 billed calls (R\u00b2 = 0.998) gives 0.012 credits per 1000 input and "
          "0.060 per 1000 output tokens; the estimated cost per extra kill uses it, because answers served "
          "from the cache were billed only once (C3 reuses the first hypothesis call of C2). The main "
          "experiment cost 227 credits and the three pilots 281. The time column is the sum of sequential "
          "run times and is dominated by test execution and LLM latency."),
    ("table", "rq3_cost"),
    ("p", "*Truncated answers:* With a limit of 4096 output tokens, 228 of the 727 C1 answers (31.4%) "
          "stopped at the limit and contained no code, against 99 of 1005 C2 answers (9.9%); in every "
          "truncated answer the whole budget had gone to thinking. The hypothesis step keeps the "
          "generation answer short, but the saved attempts did not turn into extra kills."),
    ("p", "*Validity:* {F:validation} shows the validation stage reached by each per-mutant attempt. Most "
          "rejected attempts are valid tests that do not kill the mutant (47.6% of C1 and 67.0% of C2 "
          "attempts). C3's attempts kill more often (63.4%) because it skips the mutants it triages. Of the "
          "C0 suites, 1211 of 1227 tests (98.7%) were kept, the rest failed on the original; of the "
          "Pynguin suites 198 of 274 (72.3%), the rest had no assertion. No test was flaky in three "
          "reruns."),
    ("p", "*Specification gaming:* In the pilots the model often \u201ckilled\u201d mutants it believed "
          "equivalent by testing the code instead of its behavior. With Claude Sonnet 5.5, 18 of 44 kills "
          "in pilot 1 read the module source (`inspect.getsource`) and asserted on the text; after that was "
          "blocked, 11 of 30 kills in pilot 2 patched `builtins.range` or a function's `__globals__`, or "
          "passed integer subclasses with rigged operators. A third pilot with Haiku called a private "
          "helper with contrived input. Each pattern is now rejected by a static check and forbidden in the "
          "prompts; in the main run the checks still rejected 16 C1, 25 C2 and 9 C3 attempts. Without them "
          "the mutation score would have rewarded tests that detect no behavioral difference."),
    ("p", "*Equivalence triage:* C3 made 118 triage decisions on 62 distinct targets. Fifteen of them "
          "(24.2%) were killed by C1 or C2 in some repeat and are therefore certainly not equivalent, so "
          "the precision of the triage is at most 75.8%. Of the remaining 47 targets, a random sample of 30 "
          "was drawn for manual labeling. [RESULT: manual labeling of the 30 sampled mutants: number "
          "confirmed equivalent, precision of the triage, and inter-rater agreement if two raters.]"),
    ("fig", "validation"),
]

# ============================================================================================== V
DISCUSSION = [
    ("h1", "V. Discussion, Limitations, and Ethics"),
    ("h2", "A. Why the Hypothesis Step Did Not Add Kills"),
    ("p", "The data suggest three reasons. First, with adaptive thinking the model already reasons about "
          "the diff before it writes a C1 test; asking for the same reasoning as a separate JSON object adds "
          "structure but little new information, which fits the nearly identical sets of killed mutants. "
          "Second, the hypothesis is only as good as the model's semantic judgment: when it finds a "
          "distinguishing input the test almost always works (95.9%), but in most cases it concludes that "
          "no such input exists, and the generation step then has nothing better to aim at. Third, the "
          "remaining targets are probably rich in equivalent mutants: 47 resisted every strategy, and C3 "
          "triaged all of them."),
    ("p", "The null result agrees with recent prompt studies. Cabral et al. found no significant "
          "difference between five prompting strategies under mutation testing [@cabral2026], and "
          "Al-Ahmad et al. found the model to matter far more than the prompt [@alahmad2026]. The present "
          "study adds that the result holds even for a prompt change aimed squarely at the surviving "
          "mutant. The explicit hypothesis is still useful as an artifact: it makes each attempt "
          "inspectable, it cut truncated answers by a factor of three, and its verdict is the natural "
          "input for equivalence triage. The pilot findings are, in our view, the most transferable "
          "result: a model asked to kill a mutant that it considers equivalent will, if allowed, write a "
          "test that detects the mutation syntactically. Generators that accept any test failing on the "
          "mutant need behavioral oracles and static checks of this kind, or their mutation scores "
          "overstate test quality."),
    ("h2", "B. Threats to Validity"),
    ("p", "*Internal validity:* LLM output is non-deterministic and was sampled at the default "
          "temperature; we ran two repeats and report both, and the outcomes of the LLM strategies agreed "
          "on 97.1\u201398.5% of the targets. Results depend on prompt wording; the prompts are versioned "
          "and published. The validation checks may reject some legitimate tests or miss new forms of "
          "gaming. C3 reuses the cached first hypothesis call of C2, which lowers its billed cost but not "
          "its token count."),
    ("p", "*External validity:* The subjects are 40 small HumanEval functions and three small real modules "
          "in one language, mutated by one tool, and the generator is one model. HumanEval has been public "
          "since 2021 and is very likely in the model's training data, which could favor every LLM "
          "configuration over Pynguin, though not one prompt strategy over another."),
    ("p", "*Construct validity:* Mutation score is a proxy for fault detection [@just2014; @zhao2026]. The "
          "targets are mutants that survived a weak existing suite, at most five per subject, so the scores "
          "describe hard mutants, not whole programs. Equivalent mutants lower every score equally; their "
          "share is estimated only on a sample. Two rounds and three attempts per mutant are fewer than "
          "MutGen's [@wang2026mutgen], and the 4096-token limit truncated many C1 answers."),
    ("p", "*Conclusion validity:* With 43 subjects and two repeats, small differences between C1 and C2 "
          "cannot be excluded; 37 of the 43 subjects were exact ties, so the test has little power. All "
          "p-values are reported without correction. The budget reductions (sampling, two repeats instead "
          "of five, two rounds instead of four) were decided before the main run from pilot costs, not "
          "from results."),
    ("h2", "C. AI Usage Declaration"),
    ("p", "AI tools were used in two roles. As the object of study, Claude Haiku 5.5 (and Claude Sonnet 5.5 "
          "in two pilots) generated all tests evaluated here; every prompt and answer is logged. As a "
          "development assistant, Claude Code (Claude Opus 5.5) was used throughout the project: it "
          "searched and verified the literature, wrote most of the implementation and its unit tests, ran "
          "the experiments and analysis scripts, drew the figures, and drafted the text of this paper. The "
          "author defined the research questions and the design decisions (language, mutation tool, model, "
          "budget and protocol), reviewed the code, the results and the text, and is responsible for the "
          "final content. All numbers in Section IV come from the logged results, and every reference was "
          "checked against Crossref, arXiv or the publisher's page."),
]

# ============================================================================================= VI
CONCLUSION = [
    ("h1", "VI. Conclusion"),
    ("p", "This study asked whether an explicit edge-case hypothesis helps an LLM kill surviving mutants. "
          "On 43 Python subjects and 205 hard targets, mutation-guided generation raised the share of "
          "killed targets from 54% for a coverage-oriented LLM suite to 75%, against 20% for Pynguin "
          "(RQ1). The hypothesis step did not add kills: C2 and the diff-only C1 killed nearly the same "
          "mutants (p = 0.83). Relational-operator and boundary mutants stay hardest, and the model's "
          "verdict separates them sharply: a mutant it calls killable is almost always killed, most of "
          "those it calls equivalent are not (RQ2). C1 and C2 cost the same, accepted tests are valid and "
          "stable, and equivalence triage is wrong in at least a quarter of the cases; the pilots exposed "
          "specification gaming that validation must block (RQ3)."),
    ("p", "Future work should use the hypothesis as a check rather than a hint, by executing the "
          "distinguishing call on both versions before a test is written and feeding a failed prediction "
          "back to the model; combine triage with execution-based evidence, such as differential testing "
          "or bounded symbolic execution, instead of repeated LLM votes; and repeat the study with more "
          "rounds, all survivors, several models and subjects outside HumanEval."),
]

APPENDIX = [
    ("h1", "Appendix"),
    ("pl", "The replication package contains the prompts (`prompts/`), the configuration "
          "(`config/default.yaml`), the code of the pipeline and its unit tests, and the logs of all runs. "
          "Every LLM call of the main run, with prompt, answer, token counts, credits and cache key, is in "
          "`results/experiment/main/llm_calls.jsonl`; per-mutant records with each attempt, the generated "
          "test and its validation stage are in `mutants.jsonl`, and the pilot logs in "
          "`results/experiment/pilot*/`. The tables and figures of Section IV are produced by "
          "`analysis/analyze.py` and `literature/figures.py`."),
]

BIOGRAPHY = ("[Student Name Surname] is a student in the Department of [Department Name], Ankara University, "
             "Ankara, T\u00fcrkiye. [Optional: one or two sentences on interests or background.]")

BLOCKS = INTRO + RELATED + METHOD + RESULTS + DISCUSSION + CONCLUSION + APPENDIX

# ============================================================================================ figures
FIGS = {
    "pipeline": ("fig1_pipeline.png",
                 "Pipeline of mutant2edge. Steps 3 and 4 are separate LLM calls in C2 and C3; the triage list "
                 "is used only by C3. Accepted tests join the suite, which is rerun against all targets "
                 "before the next round."),
    "outcomes": ("fig2_outcomes.png",
                 "Outcome of the 205 targets over both repeats (410 instances) per strategy. Per-mutant "
                 "strategies start from the C0 suite; \u201ctriaged\u201d means that C3 stopped after two "
                 "\u201clikely equivalent\u201d verdicts."),
    "verdicts": ("fig3_verdicts.png",
                 "Targets left alive by C0, split by the verdict of the first C2 hypothesis, and their "
                 "final outcome in C0+C2 (both repeats)."),
    "validation": ("fig4_validation.png",
                   "Validation stage reached by the per-mutant test-generation attempts. \u201cRejected\u201d "
                   "covers tests that fail on the original, static gaming checks and other errors."),
}

LISTINGS = {
    "example": {
        "caption": "A C2 hypothesis and the test generated from it (pytimeparse, mutant m_0137, repeat 0). "
                   "The test was accepted on the first attempt; the reasoning field is omitted.",
        "lines": [
            "# Mutant (ReplaceComparisonOperator, == to <=)",
            "-    if (    sval.count(':') == 1",
            "+    if (    sval.count(':') <= 1",
            "# Edge-case hypothesis (first LLM call)",
            '{"verdict": "killable",',
            ' "edge_case_category": "boundary",',
            ' "distinguishing_input":',
            '   "timeparse.timeparse(\'32m\', granularity=\'minutes\')",',
            ' "expected_original": "1920",',
            ' "expected_mutant": "115200", ...}',
            "# Generated test (second LLM call)",
            "from timeparse import timeparse",
            "",
            "def test_mutant_m_0137_boundary():",
            "    assert timeparse('32m',",
            "                     granularity='minutes') == 1920",
        ],
    },
}


# ============================================================================================ tables
def _csv(name: str) -> list[dict]:
    with (ANALYSIS / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _f(v, nd: int = 1, scale: float = 1.0) -> str:
    return "\u2013" if v in ("", None) else f"{float(v) * scale:.{nd}f}"


def _p(v: str) -> str:
    p = float(v)
    return "<0.001" if p < 0.001 else f"{p:.3f}"


OPS = {"ReplaceComparisonOperator": "Comparison op.", "ReplaceBinaryOperator": "Binary op.",
       "NumberReplacer": "Number", "ReplaceFalseWithTrue": "False\u2192True", "ReplaceAndWithOr": "and\u2192or",
       "ReplaceContinueWithBreak": "continue\u2192break", "ZeroIterationForLoop": "Zero-iter. loop",
       "ReplaceBreakWithContinue": "break\u2192continue", "ReplaceUnaryOperator": "Unary op."}


def tables() -> dict[str, dict]:
    """name -> {title, rows (first row = header), widths in cm, align ('l'/'c' per column)}."""
    t = {}
    t["related"] = {
        "title": "Mutation-Guided LLM Test Generation: Closest Work",
        "rows": [["Work", "Setting; mutants", "Mutant feedback to the LLM", "Equivalent mutants"],
                 ["MuTAP [@dakhel2024]", "Python; MutPy", "Surviving mutants in the prompt", "Not addressed"],
                 ["MutGen [@wang2026mutgen]", "Java; PIT", "Live and uncovered mutants, fixing step, rounds",
                  "Left to future work"],
                 ["ACH [@harman2025]", "Kotlin; LLM mutants", "Concern-specific (privacy) mutants",
                  "LLM detector"],
                 ["LLMutantKiller [@khalili2026]", "JS/TS; StrykerJS", "One survivor plus execution feedback",
                  "Survivors classified first"],
                 ["AdverTest [@chang2026advertest]", "Java; LLM agent", "Mutants from an adversarial agent",
                  "Rate reported"],
                 ["LLM-Pyro [@chang2026pyro]", "Python; LLM mutants", "No test generation", "LLM oracle"],
                 ["This study", "Python; Cosmic Ray", "Diff, then explicit edge-case hypothesis, then test",
                  "Two equal verdicts: triage list"]],
        "widths": [2.15, 1.75, 2.75, 2.15], "align": "llll", "size": 7}
    t["subjects"] = {
        "title": "Subjects, Mutants and Sampled Targets",
        "rows": [["Subjects", "Mutants", "Survived existing tests", "Sampled targets"],
                 ["40 HumanEval tasks", "2599", "1014", "190"],
                 ["roman 4.2", "128", "16", "5"],
                 ["toposort 1.10", "60", "6", "5"],
                 ["pytimeparse 1.1.8", "278", "16", "5"],
                 ["Total (43)", "3065", "1052", "205"]],
        "widths": [2.9, 1.6, 2.4, 1.9], "align": "lccc", "total": True}
    t["configs"] = {
        "title": "Compared Configurations (Same Model, Budget and Validation for C0\u2013C3)",
        "rows": [["ID", "Input to the generator", "Output"],
                 ["C0", "Module and existing tests; \u201chigh line and branch coverage\u201d", "Test file"],
                 ["C1", "C0 suite, then per survivor: module, tests, mutant diff", "One test"],
                 ["C2", "As C1, plus a JSON edge-case hypothesis first", "Hypothesis, test"],
                 ["C3", "As C2; two \u201clikely equivalent\u201d verdicts send the mutant to triage",
                  "Test or triage"],
                 ["B1", "Pynguin 0.48.0, 60 s search, no LLM", "Test file"]],
        "widths": [0.8, 5.6, 2.2], "align": "lll"}

    summ = {r["strategy"]: r for r in _csv("rq1_summary.csv")}
    rows = [["Strategy", "Rep. 0", "Rep. 1", "Median (%)", "Gain (%)", "Triaged"]]
    for key in ("C0", "B1", "C0+C1", "C0+C2", "C0+C3"):
        r = summ[key]
        rows.append([key, r["killed_r0"].split("/")[0], r["killed_r1"].split("/")[0],
                     _f(r["score_median"], 1, 100), _f(r.get("gain_on_c0_survivors", ""), 1, 100),
                     r["triaged"] if key == "C0+C3" else "\u2013"])
    t["rq1"] = {"title": "Targets Killed per Strategy (205 per Repeat); Gain on the 189 Instances Left by C0",
                "rows": rows, "widths": [1.6, 1.2, 1.2, 1.6, 1.5, 1.4], "align": "lccccc"}

    rows = [["Comparison", "Ties", "Mean diff.", "p", "\u00c2\u2081\u2082", "Effect"]]
    for r in _csv("rq1_tests.csv"):
        rows.append([r["comparison"], r["ties"], f"{float(r['mean_diff']):+.3f}".replace("-", "\u2212"), _p(r["p_value"]),
                     _f(r["A12"], 2), r["effect"]])
    t["rq1_tests"] = {"title": "Paired Comparisons over 43 Subjects (Two-Sided Wilcoxon Signed-Rank)",
                      "rows": rows, "widths": [1.9, 1.0, 1.5, 1.3, 1.1, 1.7], "align": "lccccl"}

    rows = [["Family", "n", "C0", "B1", "Left", "C1", "C2", "C3"]]
    for r in _csv("rq2_operators.csv"):
        rows.append([OPS.get(r["operator"], r["operator"]), r["targets"], _f(r["C0_%"]), _f(r["B1_%"]),
                     r["c0_left"], _f(r["C1_%_of_left"]), _f(r["C2_%_of_left"]), _f(r["C3_%_of_left"])])
    t["rq2_ops"] = {"title": "Kill Rate (%) per Cosmic Ray Operator Family; C1\u2013C3 as % of the Targets "
                             "Left by C0 (Both Repeats)",
                    "rows": rows, "widths": [2.3, 0.75, 0.95, 0.95, 0.85, 0.95, 0.95, 0.95],
                    "align": "lccccccc"}

    rows = [["Category", "Targets", "Killed (%)", "Alive (%)", "Equivalent verdict (%)"]]
    for r in _csv("rq2_categories.csv"):
        if r["strategy"] == "C2":
            rows.append([r["category"].replace("null_none", "null/None"), r["mutants"], _f(r["killed_%"]),
                         _f(r["alive_%"]), _f(r["first_verdict_equivalent_%"])])
    t["rq2_cats"] = {"title": "C2 Outcome by Edge-Case Category of the First Hypothesis (Targets Left by C0, "
                              "Both Repeats)",
                     "rows": rows, "widths": [1.8, 1.4, 1.6, 1.6, 2.4], "align": "lcccc"}

    rows = [["", "Calls", "Input (k tok.)", "Output (k tok.)", "Credits billed", "Credits per extra kill",
             "Cut at limit", "Time (h)"]]
    for r in _csv("rq3_cost.csv"):
        if r["strategy"] == "B1":
            rows.append(["B1", "\u2013", "\u2013", "\u2013", "\u2013", "\u2013", "\u2013",
                         _f(r["seconds"], 2, 1 / 3600)])
            continue
        rows.append([r["strategy"], r["llm_calls"], f"{int(r['input_tokens']) / 1000:,.0f}",
                     f"{int(r['output_tokens']) / 1000:,.0f}", _f(r["credits_real"]),
                     _f(r.get("credits_est_per_extra_kill", ""), 2), r["max_tokens_stops"],
                     _f(r["seconds"], 2, 1 / 3600)])
    t["rq3_cost"] = {"title": "Cost over 86 Subject-Repeats (Credits per Extra Kill Estimated from Tokens)",
                     "rows": rows, "widths": [0.75, 0.95, 1.2, 1.2, 1.15, 1.35, 1.1, 1.05],
                     "align": "lccccccc"}
    return t
