"""Fill the course IEEE template with the full report of Project #27: front matter, Sections I-VI,
Appendix A and References.

Usage:  python literature/build_report.py
Input:  template.docx, literature/refs.json, literature/report_sections.py (Sections III-VI),
        results/analysis/main/*.csv (tables of Section IV, from analysis/analyze.py)
Output: IEEE_Term_Project_Report_27.docx
"""
import copy
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.text.paragraph import Paragraph

sys.path.insert(0, str(Path(__file__).resolve().parent))
import report_sections  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "template.docx"
REFS = ROOT / "literature" / "refs.json"
OUT = ROOT / "IEEE_Term_Project_Report_27.docx"
FORMAT_REFS = Path(
    r"C:/Users/mehme/.claude/plugins/synced/3b938a70-e45a-4e17-b835-4a41278e11e1_2414eada-e7ae-4752-946b-686b0d2df3c7"
    r"/paper-formatter~g2/skills/paper-formatter/scripts/format_refs.py"
)

TITLE = ("TURNING SURVIVING MUTANTS INTO EDGE-CASE TESTS: MUTATION-GUIDED UNIT TEST "
         "GENERATION WITH LARGE LANGUAGE MODELS")

ABSTRACT = (
    "Large language models (LLMs) write unit tests that compile and reach high coverage, yet many "
    "of these tests miss faults. Mutation testing makes the gap visible: a suite can execute every "
    "line of a function and still let the mutant day < 1 \u2192 day <= 1 survive, simply because no "
    "test calls the function with day = 1. Recent mutation-guided generators feed surviving mutants "
    "back into the prompt and ask the model to kill them, but they leave implicit the step of finding "
    "an input on which the original and the mutant behave differently. This project makes that step "
    "explicit. For each surviving mutant of a Python function, the LLM first returns a structured "
    "edge-case hypothesis: the input partition or boundary value that separates the two programs, "
    "the output expected from each, and a verdict on whether the mutant is likely equivalent. A "
    "pytest test is then generated for that input and kept only if it passes on the original, is "
    "stable over reruns, contains an assertion and fails on the mutant. Mutants that the model "
    "repeatedly judges equivalent go to a triage list, which is checked manually on a sample. The "
    "evaluation compares four prompt strategies (coverage-oriented, mutation-guided, "
    "edge-case-guided, and edge-case-guided with triage) and the search-based tool Pynguin on 43 "
    "Python subjects (40 HumanEval tasks and three PyPI modules) and 205 sampled surviving mutants, "
    "using kill rates per mutation operator and edge-case category, test validity and cost. With "
    "Claude Haiku 5.5, mutation-guided generation killed 75% of these targets, against 54% for a "
    "coverage-oriented LLM suite and 20% for Pynguin, but the hypothesis step did not add kills over a "
    "diff-only prompt (75.4% vs. 75.1%, p = 0.83). When the model named a distinguishing input, its "
    "test killed the mutant in 96% of the cases; most remaining mutants were ones the model judged "
    "equivalent, and at least 24% of its triage decisions were wrong. Pilot runs exposed specification "
    "gaming, such as tests that read the source or patch built-ins, which the validation step now rejects."
)
KEYWORDS = ("Mutation Testing, Unit Test Generation, Large Language Models, Surviving Mutants, "
            "Edge-Case Testing, Boundary Value Analysis, Equivalent Mutants, Python.")

# Content blocks. ("p", text) body paragraph; ("h3", text) subsection heading;
# ("bullet", text) list item; ("table1", None) comparison table.
# Inline markup: [@key] / [@a; @b] citations, `code`, **bold**.
INTRO_11 = [
    ("p", "Unit test generation with large language models (LLMs) has moved within a few years from "
          "research prototypes to tools and industrial deployments [@schafer2024; @yuan2024; "
          "@alshahwan2024; @ryan2024; @pizzorno2025]. TestPilot, for example, reached a median "
          "statement coverage of 70.2% on 25 npm packages without any fine-tuning [@schafer2024]. "
          "Coverage is still the yardstick most of this work reports, but coverage measures what a "
          "test executes, not what it checks. Inozemtseva and Holmes showed that coverage is not "
          "strongly correlated with suite effectiveness once suite size is controlled "
          "[@inozemtseva2014], and Wang et al. report generated suites that reach 100% coverage while "
          "killing only 4% of the mutants of the same code [@wang2026mutgen]."),
    ("p", "Mutation testing offers a stricter measure [@demillo1978; @jia2011; @papadakis2019]. A "
          "mutation tool injects small syntactic faults, called mutants, into the program; a test "
          "kills a mutant if it passes on the original and fails on the mutant. Mutant detection is "
          "coupled with the detection of real faults [@just2014], and a recent replication study "
          "found that mutation score remains a meaningful signal for LLM-generated tests in "
          "regression-style settings, where the code under test can be assumed correct "
          "[@zhao2026]. That is the setting of this project. A mutant that survives tells us one of "
          "two things: either it is equivalent to the original, or the suite is missing a test "
          "[@khalili2026]."),
    ("p", "When an LLM-generated suite misses a mutant, the problem is usually the choice of inputs, "
          "not a lack of execution. In MutGen's analysis of the boundary mutant `day < 1` \u2192 "
          "`day <= 1`, models tended to test representative invalid values such as `day = 0` and "
          "valid values far from the boundary, and rarely produced the `day = 1` case that tells the "
          "two programs apart [@wang2026mutgen]. A larger blind-spot study points the same way: "
          "LLM-generated tests covered null, negative and empty arguments in only 34.8%, 23.8% and "
          "38.8% of the applicable cases, against more than 93% for boolean arguments, and weakly "
          "checked exceptional paths [@shi2026]. These are the classical boundary-value and "
          "partition cases of test design [@myers2011]."),
    ("p", "Mutation-guided generators already show the model a surviving mutant and ask for a test "
          "that kills it [@dakhel2024; @wang2026mutgen; @harman2025; @chang2026advertest; "
          "@khalili2026]. The model still has to work out, implicitly, which input separates the "
          "original from the mutant, and whether such an input exists at all. The second question is "
          "the equivalent mutant problem, which has resisted a general solution for decades "
          "[@madeyski2014]. Equivalent mutants are a minority in real code (a median of 2.97% across "
          "seven Java projects [@kushigian2024]), but they are more frequent among LLM-generated "
          "mutants [@wang2026llmmut], and a generator that does not recognise them wastes its budget "
          "on mutants no test can kill."),
]

INTRO_12 = [
    ("p", "This project turns the implicit step into an explicit, checkable one. Mutants of Python "
          "functions are generated with Cosmic Ray and run against the current pytest suite. For "
          "each surviving mutant, a first prompt asks the LLM for a structured edge-case hypothesis "
          "in JSON: a verdict (killable or likely equivalent), an edge-case category (boundary, "
          "empty, null/None, negative, zero, large, exception, type or other), the distinguishing "
          "input, and the output expected from the original and from the mutant. For the mutant "
          "above, the expected hypothesis is a boundary case, `is_valid_day(1, 4)`, returning "
          "`True` on the original and `False` on the mutant. A second prompt receives this "
          "hypothesis and writes a single pytest function for that input. The test is accepted only "
          "if it imports, passes on the original, is stable over three reruns, contains an assertion "
          "and fails on the target mutant; otherwise a bounded repair prompt receives the error. "
          "Mutants judged likely equivalent in repeated attempts are moved to a triage list instead "
          "of being counted against the suite, and a random sample of that list is labelled by hand."),
    ("p", "The study answers three research questions:"),
    ("bullet", "**RQ1 (Effectiveness):** Does edge-case-guided generation kill more surviving mutants "
               "and reach a higher mutation score than a coverage-oriented LLM prompt, a "
               "mutation-guided prompt without the hypothesis step, and the search-based tool "
               "Pynguin?"),
    ("bullet", "**RQ2 (Mutant types):** Which mutation operators and which edge-case categories stay "
               "hard to kill, and why?"),
    ("bullet", "**RQ3 (Cost and validity):** What does the approach cost in LLM calls, tokens and "
               "time; how many generated tests are valid, non-flaky and carry meaningful assertions; "
               "and how accurate is the equivalence triage on a manually checked sample?"),
    ("p", "The contributions are:"),
    ("bullet", "an edge-case-guided test generation loop for Python in which the input hypothesis and "
               "the test are separate, structured LLM outputs and both are checked by execution;"),
    ("bullet", "an equivalence triage step, with its precision estimated on a manually labelled "
               "sample;"),
    ("bullet", "a controlled comparison of four prompt strategies that share the same model, budget "
               "and validation step, against Pynguin, with two repeated runs per configuration "
               "and paired non-parametric statistics;"),
    ("bullet", "evidence of specification gaming by the LLM (tests that read the source, patch built-ins "
               "or call private helpers to \u201ckill\u201d equivalent mutants) and validation rules that "
               "reject it;"),
    ("bullet", "a replication package with prompts, configurations, raw logs and analysis scripts."),
]

RELATED = [
    ("h3", "2.1. Mutation Testing and the Equivalent Mutant Problem"),
    ("p", "Mutation testing goes back to DeMillo, Lipton and Sayward [@demillo1978] and has been "
          "surveyed in depth by Jia and Harman [@jia2011] and Papadakis et al. [@papadakis2019]. Its "
          "appeal as an adequacy criterion rests on two findings: mutant detection is coupled with "
          "real-fault detection [@just2014], whereas coverage on its own is a weak predictor of "
          "effectiveness [@inozemtseva2014]. Its main practical obstacle is the equivalent mutant, a "
          "syntactic change that does not alter behaviour and therefore cannot be killed. Madeyski "
          "et al. reviewed the techniques proposed against this problem and found none that solves "
          "it in general [@madeyski2014]. Kushigian et al. labelled 1,992 mutants from seven open-source "
          "Java projects and found 215 equivalent ones, a median rate of 2.97%; many followed common "
          "programming patterns that simple AST analyses can detect [@kushigian2024]. For function-level "
          "subjects with only a few dozen mutants each, even a handful of equivalent mutants can move "
          "the score noticeably, which is why this project reports the mutation score both with and "
          "without confirmed equivalent mutants."),
    ("h3", "2.2. Automated and LLM-Based Unit Test Generation"),
    ("p", "Search-based tools such as EvoSuite for Java [@fraser2011] and Pynguin for Python "
          "[@lukasczyk2022] generate tests by optimising coverage goals; Pynguin is the non-LLM "
          "baseline of this study, as it was for MuTAP [@dakhel2024]. LLM-based generators produce "
          "more readable tests but bring their own failure modes. TestPilot re-prompts the model with "
          "the failing test and its error message [@schafer2024]. Yuan et al. found that ChatGPT's "
          "tests suffered from compilation errors and execution failures, mostly caused by incorrect "
          "assertions, although the passing tests were comparable to manual tests in coverage and "
          "readability [@yuan2024]. Meta's TestGen-LLM improves existing test classes and keeps only "
          "candidates that pass its filters [@alshahwan2024]. SymPrompt splits generation into "
          "prompts aligned with execution paths and reported five times more correct test generations "
          "[@ryan2024]. CoverUp feeds coverage gaps back to the model and reached a median line and "
          "branch coverage of 80% on Python modules, against 47% for CodaMosa [@pizzorno2025]."),
    ("p", "Large empirical studies show how sensitive these results are to the setup. Yang et al. "
          "evaluated five open-source LLMs on 17 Java projects and found a strong influence of prompt "
          "design [@yang2024]. Ou\u00e9draogo et al. analysed 216,300 generated tests and found that "
          "reasoning-based prompts improved reliability, while hallucinated symbols and APIs still "
          "caused compilation failure rates of up to 86% [@ouedraogo2026]. A systematic review of "
          "178 publications concludes that iterative validation and repair make tests executable, but "
          "that their effect on oracle correctness and fault detection varies across tasks and "
          "settings [@chu2026]. On sampling, Leunig found that temperature mattered little for "
          "coverage, mutation score and bug detection (5 of 36 effects remained after correction), "
          "while reasoning effort mattered more [@leunig2026]. This supports fixing one model setting "
          "and spending the budget on repeated runs. Across this line of work the optimisation target "
          "is mostly coverage or executability; fault detection is measured, but rarely steered."),
    ("h3", "2.3. Mutation-Guided LLM Test Generation"),
    ("p", "The closest work uses surviving mutants as feedback for the generator; Table I summarises "
          "it. MuTAP augments the prompt with surviving MutPy mutants of Python functions and "
          "reached a mutation score of 93.57% on synthetic faults of HumanEval programs; it also "
          "detected up to 28% more faulty human-written programs than its baselines [@dakhel2024]. "
          "MutGen gives the LLM both live and uncovered PIT mutants of Java functions, adds a fixing "
          "step for failing assertions and a code-summarisation step, and iterates. On 204 subjects "
          "it killed 93.3% and 94.7% of the mutants of its two benchmarks, with operators such as "
          "VoidMethodCalls and TrueReturns remaining hardest, and its authors call for more "
          "fine-grained semantic guidance [@wang2026mutgen]. Meta's ACH generates mutants for a "
          "specific concern (privacy) and tests that kill them; it was applied to 10,795 Android "
          "Kotlin classes, produced 571 privacy-hardening tests, and engineers accepted 73% of its "
          "tests [@harman2025]. LLMutantKiller targets StrykerJS survivors in 13 JavaScript and "
          "TypeScript applications and re-prompts the model with feedback such as syntax errors and "
          "execution logs; it killed up to 95.3% of the survivors classified as behaviour-changing "
          "and notes that explaining why a mutant survives \u201coften involves complex, non-local "
          "reasoning\u201d [@khalili2026]."),
    ("p", "A second group makes the mutants adversarial. In AdverTest, a mutant-generation agent "
          "searches for the blind spots of the current suite while a test agent tries to kill its "
          "mutants; on Defects4J the approach improved the fault detection rate by 8.56% over the "
          "best LLM-based baseline and by 50.20% over EvoSuite [@chang2026advertest]. ADIT pairs an "
          "attacker LLM, which injects subtle bugs that evade the tests, with a defender LLM that "
          "refines the suite [@lee2026adit]. PRIMG instead ranks surviving mutants of Solidity "
          "contracts with a model trained on mutant subsumption graphs before asking an LLM for tests "
          "[@bouafif2025]."),
    ("p", "In all of these systems the model receives the mutant (as a diff, a location or a status) "
          "plus execution feedback, and the step from mutant to distinguishing input happens inside "
          "the model. To our knowledge, based on the published descriptions, none of them asks for "
          "that input as a separate, structured output that can be checked against the original and "
          "the mutant before a test is written. This intermediate artefact is the difference this "
          "project tests: it should make boundary and partition reasoning harder to skip, and it "
          "makes failed attempts easier to diagnose."),
    ("table1", None),
    ("h3", "2.4. LLMs for Mutant Generation and Equivalent Mutant Detection"),
    ("p", "LLMs are also used on the mutant side. In a study on 851 real Java bugs, LLM-generated "
          "mutants detected 76.47% of the bugs against 44.15% for rule-based tools, but had higher "
          "non-compilability, duplication and equivalence rates, by 32.73, 9.38 and 3.64 percentage "
          "points [@wang2026llmmut]. For equivalence detection, Tian et al. found on 3,302 Java "
          "mutant pairs that LLM-based techniques outperformed earlier ones by 35.69% in F1-score on "
          "average, with fine-tuned code embeddings performing best [@tian2024]; the extended study "
          "adds 1,088 C mutant pairs and cross-lingual experiments [@shu2026]. ACH's LLM-based "
          "equivalence detector reached a precision of 0.79 and a recall of 0.47, rising to 0.95 and "
          "0.96 with simple pre-processing [@harman2025]. LLM-Pyro, the closest work in Python, couples "
          "LLM-based mutant generation with an LLM oracle that labels survivors as equivalent, "
          "non-equivalent or unknown; in a pilot on HumanEval, 10.4% of its mutants were equivalent "
          "[@chang2026pyro]. LLM-Pyro triages mutants but does not generate tests. In this project the "
          "equivalence verdict comes out of the hypothesis step itself: if the model cannot name an "
          "input that separates the two programs, it has to say so. The risk is that a model which "
          "fails to find such an input labels a killable mutant as equivalent, so the triage list is "
          "checked manually on a sample rather than trusted."),
    ("h3", "2.5. Evaluation Validity and Edge-Case Blind Spots"),
    ("p", "Two recent studies shape how the results of this project should be read. Shi et al. "
          "analysed 14,320 tests generated by four LLMs under four prompting strategies: 19.7% failed "
          "to execute, 15.6% of the failures came from wrong oracles, and coverage of null, negative "
          "and empty arguments stayed far below that of ordinary values; the same happy-path bias "
          "appeared in low-complexity functions [@shi2026]. Their categories map directly onto the "
          "edge-case categories used here (boundary, empty, null/None, negative, exception), which "
          "lets RQ2 ask whether an explicit hypothesis closes these gaps or only moves them. Zhao et "
          "al. replicated the classic coverage\u2013mutation\u2013real-bug correlation studies on "
          "LLM-generated suites and found that the value of both proxies depends on the scenario: "
          "they are informative when the code given to the model can be assumed correct, and "
          "unreliable when the code may already contain the bug to be exposed [@zhao2026]. This "
          "project stays in the first scenario. Finally, LLM output is non-deterministic and its "
          "quality depends on prompt and model settings [@yang2024; @leunig2026], so every LLM "
          "configuration is run twice and compared with paired statistics."),
]

TABLE1_CAPTION = "TABLE I. Mutation-guided LLM test generation: closest work and this project"
TABLE1 = [
    ["Work", "Setting and mutants", "What the LLM receives", "Equivalent mutants"],
    ["MuTAP [@dakhel2024]", "Python functions; MutPy", "Surviving mutants added to the prompt",
     "Not addressed"],
    ["MutGen [@wang2026mutgen]", "Java functions; PIT", "Live and uncovered mutants; fixing step; "
     "iterative rounds", "Reduced by PIT default operators; left to future work"],
    ["ACH [@harman2025]", "Kotlin classes (Meta); LLM-generated mutants", "Concern-specific mutants "
     "(privacy)", "LLM-based equivalence detector"],
    ["LLMutantKiller [@khalili2026]", "JavaScript/TypeScript; StrykerJS", "One surviving mutant plus "
     "execution feedback", "Results on survivors classified as behaviour-changing"],
    ["AdverTest [@chang2026advertest]", "Java (Defects4J); LLM mutant agent", "Mutants from an "
     "adversarial agent", "Equivalent-mutant rate of its mutants reported (3.45%)"],
    ["LLM-Pyro [@chang2026pyro]", "Python; LLM-generated mutants", "No test generation (mutant "
     "generation and triage)", "LLM oracle: equivalent / non-equivalent / unknown"],
    ["This project", "Python functions (40 HumanEval tasks, 3 PyPI modules); Cosmic Ray",
     "Surviving mutant diff, then an "
     "explicit edge-case hypothesis (input, expected outputs) before the test",
     "Repeated \u201clikely equivalent\u201d verdicts go to a triage list; manual check on a sample"],
]

# Remaining sections: headings only, renamed to fit this project.
HEADING_RENAMES = {
    "1.2. Project Scope and Cognitive Co-Pilot Role":
        "1.2. Proposed Approach, Research Questions and Contributions",
    "3.1. Overall Architecture and Data Flow Diagram": "3.1. Pipeline Overview and Data Flow",
    "3.2. Prompt Engineering and Pydantic DTO Structure":
        "3.2. Prompt Design and Structured LLM Outputs",
    "3.3. Security and Guardrail Layer (OPA/Rego & AST)":
        "3.3. Test Validation, Sandboxing and Equivalence Triage",
    "IV. EXPERIMENTAL RESULTS AND AUDIT TESTS": "IV. EXPERIMENTAL RESULTS",
    "4.1. Code Quality and Performance Metrics": "4.1. RQ1: Effectiveness",
    "4.2. Mutation Testing and Test Coverage Analysis":
        "4.2. RQ2: Hard-to-Kill Mutation Operators and Edge-Case Categories",
    "5.1. System Limitations and Operational Boundaries":
        "5.1. Limitations and Threats to Validity",
    "6.1. Overall Evaluation": "6.1. Summary and Future Work",
    "REFERENCES (IEEE FORMAT)": "REFERENCES",
    "APPENDIX A: PROMPT AND AGENT LOGS DECLARATION": "APPENDIX A: PROMPTS AND LLM INTERACTION LOGS",
}
EXTRA_HEADINGS_AFTER = {  # new subsection headings inserted after an existing heading
    "3.3. Test Validation, Sandboxing and Equivalence Triage":
        ["3.4. Experimental Setup: Subjects, Configurations, Metrics and Statistics"],
    "4.2. RQ2: Hard-to-Kill Mutation Operators and Edge-Case Categories":
        ["4.3. RQ3: Cost, Test Validity and Equivalence Triage"],
}


# ---------------------------------------------------------------- citations
CITE_RE = re.compile(r"\[(@[^\]]+)\]")


def cite_keys(text):
    return [k.strip().lstrip("@") for m in CITE_RE.finditer(text) for k in m.group(1).split(";")]


TABLES = report_sections.tables()


def all_blocks():
    """All content blocks in document order (citations are numbered by first appearance)."""
    yield from INTRO_11 + INTRO_12 + RELATED
    for blocks in report_sections.SECTIONS.values():
        yield from blocks


def all_texts():
    for kind, t in all_blocks():
        if kind == "table1":
            yield TABLE1_CAPTION
            for row in TABLE1:
                yield from row
        elif kind == "table":
            yield TABLES[t]["caption"]
            for row in TABLES[t]["rows"]:
                yield from row
        elif t:
            yield t


def numbering(valid):
    order = []
    for t in all_texts():
        for k in cite_keys(t):
            if k not in valid:
                sys.exit(f"unknown citation key: {k}")
            if k not in order:
                order.append(k)
    unused = set(valid) - set(order)
    if unused:
        sys.exit(f"references never cited: {sorted(unused)}")
    return {k: i + 1 for i, k in enumerate(order)}, order


def render_cites(text, num):
    def repl(m):
        ns = sorted(num[k.strip().lstrip("@")] for k in m.group(1).split(";"))
        groups, start, prev = [], ns[0], ns[0]
        for n in ns[1:] + [None]:
            if n is not None and n == prev + 1:
                prev = n
                continue
            groups.append(f"[{start}]" if start == prev else
                          (f"[{start}], [{prev}]" if prev == start + 1 else f"[{start}]\u2013[{prev}]"))
            if n is not None:
                start = prev = n
        return ", ".join(groups)
    return CITE_RE.sub(repl, text)


# ---------------------------------------------------------------- docx helpers
def clear_runs(p):
    for r in list(p._p):
        if r.tag in (qn("w:r"), qn("w:hyperlink")):
            p._p.remove(r)


def add_markup_runs(p, text, size=None, italic_all=False):
    """Add runs for text with **bold**, `code` and *italic* markup."""
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)", text):
        if not part:
            continue
        if part.startswith("**"):
            r = p.add_run(part[2:-2]); r.bold = True
        elif part.startswith("`"):
            r = p.add_run(part[1:-1]); r.font.name = "Consolas"
            r._element.rPr.rFonts.set(qn("w:hAnsi"), "Consolas")
        elif part.startswith("*"):
            r = p.add_run(part[1:-1]); r.italic = True
        else:
            r = p.add_run(part)
        if size:
            r.font.size = Pt(size)
        if italic_all:
            r.italic = True


def add_hyperlink(p, url, text, size=None):
    r_id = p.part.relate_to(url, RT.HYPERLINK, is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), r_id)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    color = OxmlElement("w:color"); color.set(qn("w:val"), "0563C1")
    u = OxmlElement("w:u"); u.set(qn("w:val"), "single")
    rpr.append(color); rpr.append(u)
    if size:
        sz = OxmlElement("w:sz"); sz.set(qn("w:val"), str(int(size * 2)))
        rpr.append(sz)
    r.append(rpr)
    t = OxmlElement("w:t"); t.text = text; t.set(qn("xml:space"), "preserve")
    r.append(t)
    h.append(r)
    p._p.append(h)


def new_par_after(anchor_el, proto_p, doc):
    el = copy.deepcopy(proto_p._p)
    anchor_el.addnext(el)
    p = Paragraph(el, proto_p._parent)
    clear_runs(p)
    return p


def make_bullet(p):
    pf = p.paragraph_format
    pf.left_indent = Cm(0.75)
    pf.first_line_indent = Cm(-0.4)
    pf.space_after = Pt(3)


# ---------------------------------------------------------------- references
def ieee_reference_strings(order):
    keys = REFS.parent / "_order.txt"
    keys.write_text("\n".join(order), encoding="utf-8")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")  # child stdout must be UTF-8 on any console
    out = subprocess.run([sys.executable, str(FORMAT_REFS), str(REFS), "--style", "ieee",
                          "--abbrev-journals", "--order", str(keys)],
                         capture_output=True, text=True, encoding="utf-8", check=True, env=env).stdout
    keys.unlink()
    lines = [l for l in out.splitlines() if l.startswith("[")]
    fixes = [
        ("Proc. Companion Proc.", "Companion Proc."),
        ("Inf. and Softw. Technol.", "Inf. Softw. Technol."),
        ("Softw. Eng. and Methodol.", "Softw. Eng. Methodol."),
        ("Softw. Test. and Anal.", "Softw. Test. Anal."),
        ("Hoboken, NJ, USA, John Wiley", "Hoboken, NJ, USA: John Wiley"),
        ("*Proc. Anais do XI Simpósio Brasileiro de Testes de Softw. Sistemático e Automatizado (SAST)*",
         "*Anais do XI Simpósio Brasileiro de Testes de Software Sistemático e Automatizado (SAST)*"),
        ("ICLR 2026 Workshop Agentic AI in Wild: From Hallucinations to Reliable Autonomy",
         "presented at the *ICLR 2026 Workshop on Agentic AI in the Wild* (poster)"),
        ("*Adv. Comput.*", "*Advances in Computers*"),
        ("*Comput.*", "*Computer*"),
        ("S. N. AS,", "Sixty North AS,"),
        ("*J. Educational and Behavioral Statistics*", "*J. Educ. Behav. Stat.*"),
    ]
    fixed = []
    for l in lines:
        for a, b in fixes:
            l = l.replace(a, b)
        fixed.append(l)
    if len(fixed) != len(order):
        sys.exit(f"expected {len(order)} references, got {len(fixed)}")
    return fixed


LINK_RE = re.compile(r"(doi: (10\.\S+?)(?=\.$))|(arXiv:(\d{4}\.\d{4,5}))|(Available: (https?://\S+))")


def write_reference(p, line, size=9):
    pos = 0
    for m in LINK_RE.finditer(line):
        add_markup_runs(p, line[pos:m.start()], size=size)
        if m.group(1):
            add_markup_runs(p, "doi: ", size=size)
            add_hyperlink(p, "https://doi.org/" + m.group(2), m.group(2), size)
        elif m.group(3):
            add_hyperlink(p, "https://arxiv.org/abs/" + m.group(4), m.group(3), size)
        else:
            add_markup_runs(p, "Available: ", size=size)
            add_hyperlink(p, m.group(6), m.group(6), size)
        pos = m.end()
    add_markup_runs(p, line[pos:], size=size)


# ---------------------------------------------------------------- table
def build_table1(doc, anchor_el, caption_proto, num):
    return build_table(doc, anchor_el, caption_proto, num, TABLE1_CAPTION, TABLE1, [3.2, 3.6, 4.9, 4.8],
                       bold_last_row_label=True)


def build_table(doc, anchor_el, caption_proto, num, caption, rows, widths_cm, bold_last_row_label=False):
    """Caption above, then a grid table with a shaded header row (IEEE: table captions above)."""
    cap = new_par_after(anchor_el, caption_proto, doc)
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(6)
    cap.paragraph_format.keep_with_next = True
    r = cap.add_run(render_cites(caption, num)); r.font.size = Pt(9); r.bold = True
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = doc.styles["Table Grid"]
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    widths = [Cm(w) for w in widths_cm]
    numeric = re.compile(r"^[<+\-\u2013]?\s?[\d.,]+%?$|^\u2013$|^\d+/\d+$")
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            c = t.cell(i, j)
            c.width = widths[j]
            cp = c.paragraphs[0]
            cp.paragraph_format.space_after = Pt(0)
            if i > 0 and j > 0 and numeric.match(str(val).strip()):
                cp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            add_markup_runs(cp, render_cites(str(val), num), size=8)
            if i == 0 or (bold_last_row_label and i == len(rows) - 1 and j == 0):
                for run in cp.runs:
                    run.bold = True
        if i == 0:
            trpr = t.rows[0]._tr.get_or_add_trPr()
            hdr = OxmlElement("w:tblHeader"); hdr.set(qn("w:val"), "true"); trpr.append(hdr)
            for c in t.rows[0].cells:
                shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), "E7E6E6")
                c._tc.get_or_add_tcPr().append(shd)
    cap._p.addnext(t._tbl)
    spacer = new_par_after(t._tbl, caption_proto, doc)
    spacer.paragraph_format.space_after = Pt(2)
    return spacer._p


# ---------------------------------------------------------------- main
def main():
    refs = json.loads(REFS.read_text(encoding="utf-8"))
    valid = [r["key"] for r in refs]
    num, order = numbering(valid)
    doc = docx.Document(str(TEMPLATE))
    body = doc.element.body
    P = doc.paragraphs

    def find(text, style=None):
        for p in doc.paragraphs:
            if p.text.strip().startswith(text) and (style is None or p.style.name == style):
                return p
        sys.exit(f"paragraph not found: {text}")

    body_proto = copy.deepcopy(find("Maintaining code quality")._p)
    body_proto_p = Paragraph(body_proto, find("Maintaining code quality")._parent)
    ref_proto_p = Paragraph(copy.deepcopy(find("[1] M. Albada")._p), find("[1] M. Albada")._parent)
    h3_proto_p = Paragraph(copy.deepcopy(find("2.2. Deterministic Security")._p),
                           find("2.2. Deterministic Security")._parent)

    # 1. Remove the jury section: everything from the separator before SECTION II to the end.
    jury = find("SECTION II: JURY EVALUATION")
    sep = jury._p.getprevious()
    start = sep if sep is not None and "\u2015" in "".join(sep.itertext()) else jury._p
    el = start
    while el is not None:
        nxt = el.getnext()
        if el.tag != qn("w:sectPr"):
            body.remove(el)
        el = nxt
    # trailing empty paragraph(s) before the removed part
    while True:
        last = [e for e in body if e.tag != qn("w:sectPr")][-1]
        if last.tag == qn("w:p") and not "".join(last.itertext()).strip():
            body.remove(last)
        else:
            break

    # 2. Remove the template's "Student Information Note" guidance box.
    for t in list(doc.tables):
        if t.rows[0].cells[0].text.startswith("Student Information Note"):
            nxt = t._tbl.getnext()
            body.remove(t._tbl)
            if nxt is not None and nxt.tag == qn("w:p") and not "".join(nxt.itertext()).strip():
                body.remove(nxt)
    sec = find("SECTION I:")
    sec.runs[0].text = "TERM PROJECT REPORT"
    for r in sec.runs[1:]:
        r.text = ""

    # 3. Title and student block.
    tp = find("[WRITE YOUR PROJECT TITLE HERE")
    tp.runs[0].text = TITLE
    for r in tp.runs[1:]:
        r.text = ""
    sp = find("Student Name Surname:")
    for r in sp.runs:
        r.text = r.text.replace("[Project No #1 - #40]", "#27")

    # 4. Abstract and keywords.
    cell = [t for t in doc.tables if t.rows[0].cells[0].text.startswith("Abstract")][0].rows[0].cells[0]
    runs = cell.paragraphs[0].runs
    runs[1].text = ABSTRACT
    runs[2].text = ""
    runs[-1].text = KEYWORDS

    # 5. Renames and extra headings.
    for p in doc.paragraphs:
        txt = p.text.strip()
        if txt in HEADING_RENAMES:
            p.runs[0].text = HEADING_RENAMES[txt]
            for r in p.runs[1:]:
                r.text = ""
    for after, new in EXTRA_HEADINGS_AFTER.items():
        anchor = find(after)
        for h in reversed(new):
            hp = new_par_after(anchor._p, h3_proto_p, doc)
            r = hp.add_run(h); r.font.size = Pt(10.5)

    # 6. Empty the template's sample body text (keep headings).
    sample_starts = ["Maintaining code quality", "The system developed within", "Recent literature demonstrates",
                     "The risks of deploying", "The system architecture consists", "To obtain structured JSON",
                     "To counteract Indirect", "The developed system was evaluated", "The quality of synthesized",
                     "In monolithic codebases", "In this project, AI was utilized", "In this study, a secure",
                     "Pursuant to the principle", "[1] M. Albada", "[2] V. Alto", "[3] K. Huang", "[4] R. Lee",
                     "[5] IEEE Standards"]
    for p in list(doc.paragraphs):
        if any(p.text.strip().startswith(s) for s in sample_starts):
            body.remove(p._p)

    # 7. Write a block list after an anchor element.
    def write_blocks(anchor_el, blocks):
        cur = anchor_el
        for kind, text in blocks:
            if kind == "table1":
                cur = build_table1(doc, cur, body_proto_p, num)
                continue
            if kind == "table":
                tb = TABLES[text]
                cur = build_table(doc, cur, body_proto_p, num, tb["caption"], tb["rows"], tb["widths"])
                continue
            proto = h3_proto_p if kind == "h3" else body_proto_p
            p = new_par_after(cur, proto, doc)
            if kind == "h3":
                r = p.add_run(text); r.font.size = Pt(10.5)
            else:
                if kind == "bullet":
                    make_bullet(p)
                    add_markup_runs(p, "\u2022\u00a0\u00a0" + render_cites(text, num))
                else:
                    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                    add_markup_runs(p, render_cites(text, num))
            cur = p._p
        return cur

    write_blocks(find("1.1. Problem Definition")._p, INTRO_11)
    write_blocks(find("1.2. Proposed Approach")._p, INTRO_12)
    # Related work: replace the two template subsections with ours.
    rw = find("II. RELATED WORK")
    for s in ["2.1. CodeLLM", "2.2. Deterministic Security"]:
        body.remove(find(s)._p)
    write_blocks(rw._p, RELATED)
    # Sections III-VI and Appendix A.
    for heading, blocks in report_sections.SECTIONS.items():
        write_blocks(find(heading)._p, blocks)

    # 8. References with clickable links.
    cur = find("REFERENCES", "Heading 2")._p
    for line in ieee_reference_strings(order):
        p = new_par_after(cur, ref_proto_p, doc)
        write_reference(p, line)
        cur = p._p

    # 9. Footer text: drop "Template & Jury Evaluation Form".
    for s in doc.sections:
        for p in s.footer.paragraphs:
            for r in p.runs:
                if "Jury Evaluation Form" in r.text:
                    r.text = "Term Project Report #27 | Page "

    doc.core_properties.title = TITLE.title()
    doc.save(str(OUT))
    print(f"saved {OUT} with {len(order)} references")


if __name__ == "__main__":
    main()
