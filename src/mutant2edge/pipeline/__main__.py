"""python -m mutant2edge.pipeline MUTANTS.jsonl --strategy C2 [--mutant m_0044] [--repeat 0] [--out FILE.jsonl]

Runs one strategy (C1, C2 or C3) on surviving mutants (all of them, or the ones given with --mutant)."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from mutant2edge.config import load_config
from mutant2edge.llm import LLMClient
from mutant2edge.mutation.cosmic_ray_runner import Mutant
from mutant2edge.pipeline.kill import STRATEGIES, Subject, kill_mutant


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate tests that kill surviving mutants.")
    ap.add_argument("mutants", type=Path, help="JSONL written by `python -m mutant2edge.mutation --out`")
    ap.add_argument("--strategy", choices=STRATEGIES, default="C1")
    ap.add_argument("--mutant", action="append", help="mutant id; repeat the flag for several")
    ap.add_argument("--repeat", type=int, default=0, help="experiment repeat index (0-4)")
    ap.add_argument("--config", default="config/default.yaml")
    ap.add_argument("--out", type=Path, help="default: results/runs/<strategy>.jsonl")
    args = ap.parse_args()
    out = args.out or Path(f"results/runs/{args.strategy.lower()}.jsonl")

    cfg = load_config(args.config)
    client = LLMClient.from_config(cfg, log_path=Path(cfg["paths"]["logs"]) / "llm_calls.jsonl")
    mutants = [Mutant(**json.loads(l)) for l in args.mutants.read_text(encoding="utf-8").splitlines() if l.strip()]
    todo = [m for m in mutants if m.status == "survived" and (not args.mutant or m.mutant_id in args.mutant)]

    out.parent.mkdir(parents=True, exist_ok=True)
    for m in todo:
        rec = kill_mutant(m, Subject.from_module(m.module_path), client, strategy=args.strategy, max_attempts=cfg["budget"]["max_attempts_per_mutant"], reruns=cfg["validation"]["reruns_for_flakiness"], timeout_s=cfg["validation"]["test_timeout_seconds"], triage_votes=cfg["equivalence"]["triage_after_votes"], repeat=args.repeat)
        rec["time"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with out.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

        print(f"{m.mutant_id}  {rec['status'].upper():<8} line {m.line:<3} {m.operator}")
        h = rec["hypothesis"]
        if h:
            print(f"    hypothesis: {h['verdict']}, {h['edge_case_category']}: {h['distinguishing_input']}" f"  (original {h['expected_original']} / mutant {h['expected_mutant']})")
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