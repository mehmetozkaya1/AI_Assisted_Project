"""python -m mutant2edge.pipeline MUTANTS.jsonl --strategy C2 [--mutant m_0044] [--repeat 0] [--out FILE.jsonl]

Runs one strategy on surviving mutants (all of them, or the ones given with --mutant).
C1-C3 work per mutant; C0 and B1 (Pynguin) write one test file per module, measured against all its survivors."""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from mutant2edge.baselines.pynguin import run_pynguin
from mutant2edge.config import load_config
from mutant2edge.llm import LLMClient
from mutant2edge.mutation.cosmic_ray_runner import Mutant
from mutant2edge.pipeline.c0 import run_c0
from mutant2edge.pipeline.kill import STRATEGIES, Subject, kill_mutant


def write(out: Path, rec: dict) -> None:
    rec["time"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with out.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate tests that kill surviving mutants.")
    ap.add_argument("mutants", type=Path, help="JSONL written by `python -m mutant2edge.mutation --out`")
    ap.add_argument("--strategy", choices=("B1", "C0", *STRATEGIES), default="C1")
    ap.add_argument("--mutant", action="append", help="mutant id; repeat the flag for several")
    ap.add_argument("--repeat", type=int, default=0, help="experiment repeat index (0-4)")
    ap.add_argument("--config", default="config/default.yaml")
    ap.add_argument("--out", type=Path, help="default: results/runs/<strategy>.jsonl")
    args = ap.parse_args()
    out = args.out or Path(f"results/runs/{args.strategy.lower()}.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)

    cfg = load_config(args.config)
    budget, val = cfg["budget"], cfg["validation"]
    client = LLMClient.from_config(cfg, log_path=Path(cfg["paths"]["logs"]) / "llm_calls.jsonl")
    mutants = [Mutant(**json.loads(l)) for l in args.mutants.read_text(encoding="utf-8").splitlines() if l.strip()]
    todo = [m for m in mutants if m.status == "survived" and (not args.mutant or m.mutant_id in args.mutant)]

    if args.strategy in ("C0", "B1"):
        by_module = defaultdict(list)
        for m in todo:
            by_module[m.module_path].append(m)
        for module, targets in by_module.items():
            if args.strategy == "C0":
                rec = run_c0(Subject.from_module(module), targets, client,
                             max_attempts=budget["max_attempts_per_mutant"], reruns=val["reruns_for_flakiness"],
                             timeout_s=val["test_timeout_seconds"], repeat=args.repeat)
            else:
                rec = run_pynguin(Subject.from_module(module), targets, python=cfg["baselines"]["pynguin_python"],
                                  search_time_s=budget["pynguin_search_time_seconds"],
                                  seed=cfg["experiment"]["seeds"][args.repeat], reruns=val["reruns_for_flakiness"],
                                  timeout_s=val["test_timeout_seconds"])
            write(out, rec)
            print(f"{module}: killed {rec['n_killed']}/{rec['n_targets']} surviving mutants"
                  f"  (tests: {rec['n_tests']} generated, {rec['n_kept']} kept)")
            for name, reason in rec["dropped"].items():
                print(f"    dropped {name}: {reason}")
            print("    killed: " + " ".join(sorted(rec["killed"])))
            print("    alive : " + " ".join(rec["alive"]))
    else:
        for m in todo:
            rec = kill_mutant(m, Subject.from_module(m.module_path), client, strategy=args.strategy,
                              max_attempts=budget["max_attempts_per_mutant"], reruns=val["reruns_for_flakiness"],
                              timeout_s=val["test_timeout_seconds"],
                              triage_votes=cfg["equivalence"]["triage_after_votes"], repeat=args.repeat)
            write(out, rec)
            print(f"{m.mutant_id}  {rec['status'].upper():<8} line {m.line:<3} {m.operator}")
            h = rec["hypothesis"]
            if h:
                print(f"    hypothesis: {h['verdict']}, {h['edge_case_category']}: {h['distinguishing_input']}"
                      f"  (original {h['expected_original']} / mutant {h['expected_mutant']})")
            if rec["attempts"]:
                print("    attempts  : " + " -> ".join(a["stage"] for a in rec["attempts"]))
            if rec["killed"]:
                print("    " + rec["final_test"].strip().replace("\n", "\n    "))

    s = client.stats
    print(f"\nLLM: {s.calls} calls (+{s.cached_calls} cached), tokens in {s.input_tokens} / out {s.output_tokens}, "
          f"{s.credits:.2f} credits")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
