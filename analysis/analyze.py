"""Tables for RQ1-RQ3 from the raw experiment logs (CLAUDE.md §6, §10).

    python analysis/analyze.py [NAME]          # default NAME = main

Reads   results/experiment/NAME/{runs,mutants,c0,b1}.jsonl, meta.json and results/mutants/*.jsonl
Writes  results/analysis/NAME/*.csv and summary.md (every number in the report comes from these files).

Definitions
  target        a sampled mutant that survived the original tests (<= 5 per subject, same for all strategies)
  score         killed targets / targets, per subject and repeat (raw: triaged mutants count as not killed)
  C1/C2/C3      always include the C0 tests (the experiment design), so "C0+C2" is written as C2
  gain          targets killed by the per-mutant rounds (incl. cross-kills) / targets that C0 left alive
  credits_est   credits from a linear credit model (per 1k input / output tokens) fitted by least squares on the
                billed (uncached) calls of this experiment's llm_calls.jsonl; used for cost because cached answers
                (pilot 3 subjects in repeat 0) bill 0 real credits but did cost tokens once
"""
from __future__ import annotations

import csv
import json
import random
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mutant2edge.metrics.stats import a12, a12_magnitude, wilcoxon_paired  # noqa: E402

STRATS = ("C0", "B1", "C1", "C2", "C3")
LLM_STRATS = ("C1", "C2", "C3")
PAIRS = [("C2", "C1"), ("C3", "C1"), ("C3", "C2"), ("C1", "C0"), ("C2", "C0"), ("C3", "C0"),
         ("C0", "B1"), ("C1", "B1"), ("C2", "B1"), ("C3", "B1")]
GAMING = ("inspects_source", "patches_internals", "private_access")
CREDIT_MODEL = {"in": 0.0, "out": 0.0, "r2": None, "n": 0}      # filled by fit_credit_model()
TRIAGE_SAMPLE, TRIAGE_SEED = 30, 2026
LABELS = ROOT / "analysis" / "triage_labels.csv"


# ----------------------------------------------------------------------------- loading
def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def last_by(records: list[dict], key) -> list[dict]:
    """Interrupted runs can leave a record twice; keep the last one per key."""
    out = {}
    for r in records:
        out[key(r)] = r
    return list(out.values())


def op_family(op: str) -> str:
    """core/ReplaceComparisonOperator_Lt_LtE -> ReplaceComparisonOperator"""
    return op.split("/", 1)[-1].split("_", 1)[0]


class Data:
    def __init__(self, name: str):
        d = ROOT / "results" / "experiment" / name
        self.meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        self.runs = last_by(read_jsonl(d / "runs.jsonl"), lambda r: (r["repeat"], r["subject"], r["strategy"]))
        self.recs = last_by(read_jsonl(d / "mutants.jsonl"),
                            lambda r: (r["repeat"], r["subject"], r["strategy"], r["round"], r["mutant_id"]))
        self.c0 = last_by(read_jsonl(d / "c0.jsonl"), lambda r: (r["repeat"], r["subject"]))
        self.b1 = last_by(read_jsonl(d / "b1.jsonl"), lambda r: (r["repeat"], r["subject"]))
        self.sample = json.loads((d / "sample.json").read_text(encoding="utf-8"))
        self.mutants = {}                                  # (subject, id) -> mutant record (operator, diff, ...)
        for s in self.sample:
            for m in read_jsonl(ROOT / "results" / "mutants" / f"{s}.jsonl"):
                self.mutants[(s, m["mutant_id"])] = m
        self.repeats = sorted({r["repeat"] for r in self.runs})
        self.subjects = sorted({r["subject"] for r in self.runs})
        self.run = {(r["repeat"], r["subject"], r["strategy"]): r for r in self.runs}
        complete = [(rep, s) for rep in self.repeats for s in self.subjects
                    if all((rep, s, st) in self.run for st in STRATS)]
        self.complete = set(complete)


# ----------------------------------------------------------------------------- helpers
def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def md_table(rows: list[dict], cols: list[str] | None = None) -> str:
    if not rows:
        return "_(no data)_\n"
    cols = cols or list(rows[0])
    fmt = lambda v: f"{v:.3f}" if isinstance(v, float) else ("" if v is None else str(v))
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(fmt(r.get(c)) for c in cols) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def pct(a: int, b: int) -> float | None:
    return round(100 * a / b, 1) if b else None


def fit_credit_model(log: Path) -> None:
    """credits ~ a * input k-tokens + b * output k-tokens (no intercept), on billed calls only."""
    import numpy as np

    X, y = [], []
    with log.open(encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if not r["cached"] and r["credits"] > 0:
                X.append([r["input_tokens"] / 1000, r["output_tokens"] / 1000])
                y.append(r["credits"])
    if len(y) < 10:
        return
    X, y = np.array(X), np.array(y)
    coef = np.linalg.lstsq(X, y, rcond=None)[0]
    pred = X @ coef
    CREDIT_MODEL.update(**{"in": float(coef[0]), "out": float(coef[1]), "n": len(y),
                           "r2": float(1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum())})


def credits_est(inp: int, out: int) -> float:
    return CREDIT_MODEL["in"] * inp / 1000 + CREDIT_MODEL["out"] * out / 1000


def outcome(d: Data, rep: int, subject: str, strategy: str, mid: str) -> str:
    r = d.run[(rep, subject, strategy)]
    if mid in r["killed"]:
        return "killed"
    return "triaged" if mid in r.get("triaged", []) else "alive"


# ----------------------------------------------------------------------------- RQ1
def rq1(d: Data, out: Path) -> str:
    scores = []                                             # one row per (repeat, subject, strategy)
    for (rep, s) in sorted(d.complete):
        c0_killed = d.run[(rep, s, "C0")]["n_killed"]
        for st in STRATS:
            r = d.run[(rep, s, st)]
            n, k, t = r["n_targets"], r["n_killed"], len(r.get("triaged", []))
            row = {"repeat": rep, "subject": s, "strategy": st, "targets": n, "killed": k, "triaged": t,
                   "score": k / n}
            if st in LLM_STRATS:
                left = n - c0_killed
                row["c0_left"] = left
                row["gain"] = (k - c0_killed) / left if left else None
                row["score_excl_triaged"] = k / (n - t) if n - t else None
            scores.append(row)
    write_csv(out / "rq1_scores.csv", scores)

    summary = []
    for st in STRATS:
        rows = [r for r in scores if r["strategy"] == st]
        per_rep = {rep: [r for r in rows if r["repeat"] == rep] for rep in d.repeats}
        tot = {rep: sum(r["killed"] for r in v) for rep, v in per_rep.items()}
        n_t = {rep: sum(r["targets"] for r in v) for rep, v in per_rep.items()}
        row = {"strategy": "C0+" + st if st in LLM_STRATS else st}
        for rep in d.repeats:
            row[f"killed_r{rep}"] = f"{tot[rep]}/{n_t[rep]}"
        pooled = [tot[rep] / n_t[rep] for rep in d.repeats]
        row["score_median"] = statistics.median(pooled)
        row["score_min"], row["score_max"] = min(pooled), max(pooled)
        row["subject_mean_score"] = statistics.mean(r["score"] for r in rows)
        if st in LLM_STRATS:
            left = sum(r["c0_left"] for r in rows)
            row["gain_on_c0_survivors"] = sum(r["killed"] - (r["targets"] - r["c0_left"]) for r in rows) / left
            row["triaged"] = sum(r["triaged"] for r in rows)
        summary.append(row)
    write_csv(out / "rq1_summary.csv", summary)

    # paired per subject on the mean score over repeats
    mean = defaultdict(dict)
    for st in STRATS:
        for s in d.subjects:
            v = [r["score"] for r in scores if r["strategy"] == st and r["subject"] == s]
            if len(v) == len(d.repeats):
                mean[st][s] = statistics.mean(v)
    tests = []
    for a, b in PAIRS:
        subs = sorted(set(mean[a]) & set(mean[b]))
        x, y = [mean[a][s] for s in subs], [mean[b][s] for s in subs]
        w = wilcoxon_paired(x, y)
        e = a12(x, y)
        tests.append({"comparison": f"{a} vs {b}", "n_subjects": w["n_pairs"], "ties": w["n_pairs"] - w["n_nonzero"],
                      f"{a}_better": w["x_better"], f"{b}_better": w["y_better"],
                      "mean_diff": statistics.mean(x) - statistics.mean(y), "W": w["statistic"],
                      "p_value": w["p_value"], "A12": e, "effect": a12_magnitude(e)})
    write_csv(out / "rq1_tests.csv", tests)
    test_cols = ["comparison", "n_subjects", "ties", "mean_diff", "W", "p_value", "A12", "effect"]

    # agreement between repeats: same outcome for the same (subject, mutant)
    agree = []
    if len(d.repeats) >= 2:
        r0, r1 = d.repeats[:2]
        for st in STRATS:
            same = total = 0
            for s in d.subjects:
                if (r0, s) in d.complete and (r1, s) in d.complete:
                    for mid in d.sample[s]:
                        total += 1
                        same += outcome(d, r0, s, st, mid) == outcome(d, r1, s, st, mid)
            agree.append({"strategy": st, "mutants": total, "same_outcome_pct": pct(same, total)})
        write_csv(out / "rq1_repeat_agreement.csv", agree)

    return ("## RQ1: effectiveness\n\n"
            f"{len(d.subjects)} subjects, repeats {d.repeats}, {sum(len(v) for v in d.sample.values())} targets "
            "per repeat. C1/C2/C3 include the C0 tests.\n\n" + md_table(summary) +
            "\nPaired Wilcoxon signed-rank tests on the per-subject score (mean over repeats), two-sided; "
            "A12 = Vargha-Delaney effect size (first vs second).\n\n" + md_table(tests, test_cols) +
            ("\nSame outcome in both repeats (killed / triaged / alive), per mutant:\n\n" + md_table(agree)
             if agree else ""))


# ----------------------------------------------------------------------------- RQ2
def first_hypothesis(rec: dict) -> dict | None:
    if rec.get("hypothesis"):
        return rec["hypothesis"]
    calls = rec.get("hypothesis_calls") or []
    return calls[0].get("hypothesis") if calls else None


def rq2(d: Data, out: Path) -> str:
    # per operator family: all targets x repeats; C0 kill rate; per strategy kill rate on C0 survivors
    fam = defaultdict(lambda: Counter())
    for (rep, s) in d.complete:
        c0 = d.run[(rep, s, "C0")]
        for mid in d.sample[s]:
            f = op_family(d.mutants[(s, mid)]["operator"])
            fam[f]["targets"] += 1
            fam[f]["C0_killed"] += mid in c0["killed"]
            fam[f]["B1_killed"] += mid in d.run[(rep, s, "B1")]["killed"]
            if mid not in c0["killed"]:
                fam[f]["c0_left"] += 1
                for st in LLM_STRATS:
                    fam[f][f"{st}_killed"] += outcome(d, rep, s, st, mid) == "killed"
                    fam[f][f"{st}_triaged"] += outcome(d, rep, s, st, mid) == "triaged"
    ops = []
    for f, c in sorted(fam.items(), key=lambda kv: -kv[1]["targets"]):
        row = {"operator": f, "targets": c["targets"], "C0_%": pct(c["C0_killed"], c["targets"]),
               "B1_%": pct(c["B1_killed"], c["targets"]), "c0_left": c["c0_left"]}
        for st in LLM_STRATS:
            row[f"{st}_%_of_left"] = pct(c[f"{st}_killed"], c["c0_left"])
        row["C3_triaged_%_of_left"] = pct(c["C3_triaged"], c["c0_left"])
        ops.append(row)
    write_csv(out / "rq2_operators.csv", ops)

    # per edge-case category (C2, C3): category of the first hypothesis for the mutant
    cats = []
    for st in ("C2", "C3"):
        cnt = defaultdict(Counter)
        for rec in d.recs:
            if rec["strategy"] != st or rec["round"] != 1 or (rec["repeat"], rec["subject"]) not in d.complete:
                continue
            h = first_hypothesis(rec) or {}
            c = h.get("edge_case_category", "none")
            res = outcome(d, rec["repeat"], rec["subject"], st, rec["mutant_id"])
            cnt[c]["n"] += 1
            cnt[c][res] += 1
            cnt[c]["said_equivalent"] += h.get("verdict") == "likely_equivalent"
        for c, k in sorted(cnt.items(), key=lambda kv: -kv[1]["n"]):
            cats.append({"strategy": st, "category": c, "mutants": k["n"], "killed_%": pct(k["killed"], k["n"]),
                         "triaged_%": pct(k["triaged"], k["n"]), "alive_%": pct(k["alive"], k["n"]),
                         "first_verdict_equivalent_%": pct(k["said_equivalent"], k["n"])})
    write_csv(out / "rq2_categories.csv", cats)

    # C2: outcome by the verdict of the first hypothesis (round 1); killed_direct = by the test from that hypothesis
    ver = defaultdict(Counter)
    for rec in d.recs:
        if rec["strategy"] != "C2" or rec["round"] != 1 or (rec["repeat"], rec["subject"]) not in d.complete:
            continue
        v = (first_hypothesis(rec) or {}).get("verdict", "none")
        ver[v]["n"] += 1
        ver[v]["killed_direct"] += rec["status"] == "killed"
        ver[v]["killed_final"] += outcome(d, rec["repeat"], rec["subject"], "C2", rec["mutant_id"]) == "killed"
    verdicts = [{"verdict": v, "targets": c["n"], "killed_by_its_test": c["killed_direct"],
                 "killed_finally": c["killed_final"], "killed_finally_%": pct(c["killed_final"], c["n"])}
                for v, c in sorted(ver.items(), key=lambda kv: -kv[1]["n"])]
    write_csv(out / "rq2_verdicts.csv", verdicts)

    # C1 vs C2 on the same target instance
    both = Counter()
    for (rep, s) in d.complete:
        for mid in d.sample[s]:
            both[(outcome(d, rep, s, "C1", mid) == "killed", outcome(d, rep, s, "C2", mid) == "killed")] += 1
    overlap = [{"killed_by_both": both[(True, True)], "only_C1": both[(True, False)],
                "only_C2": both[(False, True)], "neither": both[(False, False)]}]
    write_csv(out / "rq1_c1_c2_overlap.csv", overlap)

    # mutants no strategy killed in any repeat
    hard = []
    for s in d.subjects:
        for mid in d.sample[s]:
            reps = [rep for rep in d.repeats if (rep, s) in d.complete]
            if not reps:
                continue
            res = {st: [outcome(d, rep, s, st, mid) for rep in reps] for st in STRATS}
            if any("killed" in v for v in res.values()):
                continue
            m = d.mutants[(s, mid)]
            hard.append({"subject": s, "mutant_id": mid, "operator": m["operator"].split("/", 1)[-1],
                         "line": m["line"], "C3_triaged_in": sum(v == "triaged" for v in res["C3"]),
                         "diff": "\n".join(l for l in m["diff"].splitlines()
                                           if l[:1] in "+-" and not l.startswith(("+++", "---")))})
    write_csv(out / "rq2_hard_mutants.csv", hard)
    hard_fam = Counter(op_family("x/" + h["operator"]) for h in hard)

    return ("## RQ2: mutant types\n\nPer operator family (targets pooled over repeats; LLM strategies measured "
            "on the targets C0 left alive):\n\n" + md_table(ops) +
            "\nPer edge-case category of the first hypothesis (round 1):\n\n" + md_table(cats) +
            "\nC2 outcome by the verdict of the first hypothesis:\n\n" + md_table(verdicts) +
            "\nC1 vs C2 on the same target instances:\n\n" + md_table(overlap) +
            f"\n{len(hard)} targets were killed by no strategy in any repeat; by operator family: "
            + ", ".join(f"{f} {n}" for f, n in hard_fam.most_common()) + " (list: rq2_hard_mutants.csv)\n")


# ----------------------------------------------------------------------------- RQ3
def rq3(d: Data, out: Path) -> str:
    cost, validity = [], []
    stages_all = Counter()
    for st in STRATS:
        runs = [d.run[(rep, s, st)] for (rep, s) in d.complete]
        row = {"strategy": st, "units": len(runs), "credits_real": sum(r["credits_spent"] for r in runs),
               "seconds": sum(r["seconds"] for r in runs)}
        stages, stops = Counter(), Counter()
        if st == "C0":
            recs = [r for r in d.c0 if (r["repeat"], r["subject"]) in d.complete]
            row.update(llm_calls=sum(r["llm_calls"] for r in recs), input_tokens=sum(r["input_tokens"] for r in recs),
                       output_tokens=sum(r["output_tokens"] for r in recs))
            tests, kept = sum(r["n_tests"] for r in recs), sum(r["n_kept"] for r in recs)
            dropped = Counter(v for r in recs for v in r["dropped"].values())
            for r in recs:
                for a in r.get("attempts", []):
                    stops[a.get("stop_reason")] += 1
        elif st == "B1":
            recs = [r for r in d.b1 if (r["repeat"], r["subject"]) in d.complete]
            row.update(llm_calls=0, input_tokens=0, output_tokens=0)
            tests, kept = sum(r["n_tests"] for r in recs), sum(r["n_kept"] for r in recs)
            dropped = Counter(v for r in recs for v in r["dropped"].values())
        else:
            recs = [r for r in d.recs if r["strategy"] == st and (r["repeat"], r["subject"]) in d.complete]
            row.update(llm_calls=sum(r["llm_calls"] for r in recs), input_tokens=sum(r["input_tokens"] for r in recs),
                       output_tokens=sum(r["output_tokens"] for r in recs))
            for r in recs:
                for a in r["attempts"]:
                    stages[a["stage"]] += 1
                    stops[a.get("stop_reason")] += 1
                for h in r.get("hypothesis_calls") or []:
                    stops[h.get("stop_reason")] += 1
            stages_all.update({(st, k): v for k, v in stages.items()})
            tests = kept = None
            dropped = Counter()
        row["credits_est"] = credits_est(row["input_tokens"], row["output_tokens"])
        killed = sum(r["n_killed"] for r in runs)
        c0_killed = sum(d.run[(rep, s, "C0")]["n_killed"] for (rep, s) in d.complete)
        if st in LLM_STRATS:
            extra = killed - c0_killed
            row["extra_kills"] = extra
            row["credits_est_per_extra_kill"] = row["credits_est"] / extra if extra else None
        row["max_tokens_stops"] = stops.get("max_tokens", 0)
        row["llm_answers"] = sum(stops.values())
        cost.append(row)

        v = {"strategy": st}
        if tests is not None:                                # whole-suite strategies: tests kept / dropped
            v.update(tests=tests, kept=kept, kept_pct=pct(kept, tests))
            for reason, n in dropped.most_common():
                v[f"dropped_{reason}"] = n
        else:                                                # per-mutant strategies: validation stage per attempt
            n = sum(stages.values())
            v.update(attempts=n)
            for stage, k in stages.most_common():
                v[f"{stage}_%"] = pct(k, n)
            v["gaming_rejected"] = sum(stages[g] for g in GAMING)
        validity.append(v)
    write_csv(out / "rq3_cost.csv", cost)
    write_csv(out / "rq3_validity.csv", validity)

    # triage: C3 triaged mutants; a mutant that C1 or C2 killed in some repeat is provably not equivalent
    killed_by_other = {(s, mid) for (rep, s) in d.complete for st in ("C1", "C2")
                       for mid in d.run[(rep, s, st)]["killed"]}
    triaged = defaultdict(list)
    for (rep, s) in sorted(d.complete):
        for mid in d.run[(rep, s, "C3")].get("triaged", []):
            triaged[(s, mid)].append(rep)
    reasoning = {}
    for rec in d.recs:
        if rec["strategy"] == "C3" and rec["status"] == "triaged":
            h = first_hypothesis(rec) or {}
            reasoning[(rec["subject"], rec["mutant_id"])] = h.get("reasoning", "")
    rows = []
    for (s, mid), reps in sorted(triaged.items()):
        m = d.mutants[(s, mid)]
        rows.append({"subject": s, "mutant_id": mid, "operator": m["operator"].split("/", 1)[-1], "line": m["line"],
                     "triaged_in_repeats": " ".join(map(str, reps)),
                     "killed_by_C1_or_C2": (s, mid) in killed_by_other,
                     "diff": "\n".join(l for l in m["diff"].splitlines()
                                       if l[:1] in "+-" and not l.startswith(("+++", "---"))),
                     "llm_reasoning": reasoning.get((s, mid), "")})
    unproven = [r for r in rows if not r["killed_by_C1_or_C2"]]
    rng = random.Random(TRIAGE_SEED)
    sample = rng.sample(unproven, min(TRIAGE_SAMPLE, len(unproven)))
    for r in sorted(sample, key=lambda r: (r["subject"], r["mutant_id"])):
        r["sampled"] = True
    labels = {}                                                  # analysis/triage_labels.csv (tracked in git)
    if LABELS.exists():
        with LABELS.open(encoding="utf-8") as f:
            labels = {(r["subject"], r["mutant_id"]): r for r in csv.DictReader(f)}
    for r in rows:
        r.setdefault("sampled", False)
        lab = labels.get((r["subject"], r["mutant_id"]), {})
        r.update(label_rater1=lab.get("label", ""), label_rater2="", note=lab.get("reason", ""))
    write_csv(out / "triage_all.csv", rows)
    write_csv(out / "triage_sample.csv", [r for r in rows if r["sampled"]])
    events = sum(len(v) for v in triaged.values())
    proven = sum(r["killed_by_C1_or_C2"] for r in rows)
    labelled = [r for r in rows if r["label_rater1"]]
    equivalent = {(r["subject"], r["mutant_id"]) for r in labelled if r["label_rater1"] == "equivalent"}
    tri = [{"triage_events": events, "unique_mutants": len(rows), "killed_by_C1_or_C2": proven,
            "wrong_triage_lower_bound_%": pct(proven, len(rows)), "to_label_manually": len(unproven),
            "sampled_for_labelling": len(sample), "labelled": len(labelled),
            "labelled_equivalent": len(equivalent),
            "labelled_killable": len(labelled) - len(equivalent)}]
    write_csv(out / "rq3_triage.csv", tri)
    # mutation score without the confirmed equivalent mutants (pooled over subjects, per repeat)
    adjusted = []
    for st in STRATS:
        row = {"strategy": "C0+" + st if st in LLM_STRATS else st}
        for rep in d.repeats:
            units = [(r, s) for (r, s) in d.complete if r == rep]
            n = sum(d.run[(r, s, st)]["n_targets"] for (r, s) in units)
            k = sum(d.run[(r, s, st)]["n_killed"] for (r, s) in units)
            eq = sum((s, mid) in equivalent for (r, s) in units for mid in d.sample[s])
            assert not any((s, mid) in equivalent for (r, s) in units for mid in d.run[(r, s, st)]["killed"])
            row[f"score_excl_equivalent_r{rep}"] = round(k / (n - eq), 4) if n - eq else None
            row[f"confirmed_equivalent_r{rep}"] = eq
        adjusted.append(row)
    write_csv(out / "rq3_score_excl_equivalent.csv", adjusted)

    cost_cols = ["strategy", "units", "llm_calls", "input_tokens", "output_tokens", "credits_real", "credits_est",
                 "extra_kills", "credits_est_per_extra_kill", "max_tokens_stops", "llm_answers", "seconds"]
    m = CREDIT_MODEL
    return ("## RQ3: cost and validity\n\nCost over all subject-repeats. credits_real = as billed (cached answers "
            f"bill 0); credits_est = {m['in']:.4f} x input k-tokens + {m['out']:.4f} x output k-tokens, fitted on "
            f"{m['n']} billed calls (R2 = {m['r2'] or 0:.4f}):\n\n" + md_table(cost, cost_cols) +
            "\nValidity: suite strategies list tests kept / dropped; per-mutant strategies list the validation stage "
            "reached by each attempt (gaming = inspects_source + patches_internals + private_access):\n\n"
            + "\n".join(md_table([v]) for v in validity) +
            "\nEquivalence triage (C3). A triaged mutant that C1 or C2 killed is certainly not equivalent, which "
            "gives a lower bound for wrong triage; a sample of the rest is labelled (analysis/triage_labels.csv):\n\n"
            + md_table(tri) + "\nScore without the confirmed equivalent mutants:\n\n" + md_table(adjusted))


# ----------------------------------------------------------------------------- main
def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else "main"
    d = Data(name)
    fit_credit_model(ROOT / "results" / "experiment" / name / "llm_calls.jsonl")
    out = ROOT / "results" / "analysis" / name
    out.mkdir(parents=True, exist_ok=True)
    missing = len(d.repeats) * len(d.subjects) - len(d.complete)
    head = (f"# Analysis of experiment `{name}`\n\nModel {d.meta.get('model')}, effort "
            f"{d.meta.get('effort') or 'default'}, git {d.meta.get('git_commit')}, started {d.meta.get('started')}. "
            f"Complete subject-repeats: {len(d.complete)}" + (f" ({missing} incomplete, left out)" if missing else "")
            + ".\nGenerated by analysis/analyze.py from results/experiment/" + name + "/.\n\n")
    text = head + rq1(d, out) + "\n" + rq2(d, out) + "\n" + rq3(d, out)
    (out / "summary.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
