"""python -m mutant2edge.experiments NAME [--subjects he_080 roman ...] [--repeats 0 1 2] [--strategies C0 C1 ...] [--workers 4]
python -m mutant2edge.experiments NAME --estimate      # sample size and a cost estimate, no LLM calls

Runs (or resumes) the experiment described in mutant2edge/experiments/runner.py."""
from __future__ import annotations

import argparse
from pathlib import Path

from mutant2edge.config import load_config
from mutant2edge.experiments.runner import ALL_STRATEGIES, Experiment, draw_sample
from mutant2edge.llm import LLMClient

REAL = {"roman", "toposort", "pytimeparse"}
# Credits per unit, measured on the toy module and he_129 (default effort); see CLAUDE.md §6.
COST = {"c0": {"he": 1.1, "real": 2.0}, "mutant_round": {"he": 1.75, "real": 4.4}}
EFFORT_FACTOR = {None: 1.0, "high": 1.0, "medium": 0.85, "low": 0.75}


def estimate(cfg: dict, subjects: list[str] | None, n_repeats: int, left_after_c0: float = 0.3) -> None:
    exp = cfg["experiment"]
    sample = draw_sample(Path("results/mutants"), exp["sample_per_subject"], exp["sample_seed"], subjects)
    kind = {s: "real" if s in REAL else "he" for s in sample}
    n_targets = sum(len(v) for v in sample.values())
    c0 = sum(COST["c0"][kind[s]] for s in sample)
    rounds_factor = 1 + 0.4 * (cfg["budget"]["max_rounds_per_function"] - 1)
    gen = sum(len(v) * left_after_c0 * COST["mutant_round"][kind[s]] * rounds_factor for s, v in sample.items())
    f = EFFORT_FACTOR.get(cfg["llm"].get("effort"), 1.0)
    per_repeat = (c0 + gen) * f
    print(f"{len(sample)} subjects, {n_targets} sampled mutants (max {exp['sample_per_subject']} per subject)")
    print(f"assumes C0 leaves {left_after_c0:.0%} alive, {cfg['budget']['max_rounds_per_function']} rounds, "
          f"effort {cfg['llm'].get('effort') or 'default'}")
    print(f"estimate: {per_repeat:.0f} credits per repeat, {per_repeat * n_repeats:.0f} for {n_repeats} repeat(s)"
          f"  (limit {exp['credit_limit']})")


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the mutant2edge experiment.")
    ap.add_argument("name", help="experiment name, e.g. pilot or main; output goes to results/experiment/NAME")
    ap.add_argument("--subjects", nargs="+", help="default: all subjects in results/mutants")
    ap.add_argument("--repeats", nargs="+", type=int, help="repeat indices; default: 0 .. experiment.repeats-1")
    ap.add_argument("--strategies", nargs="+", choices=ALL_STRATEGIES, default=list(ALL_STRATEGIES))
    ap.add_argument("--config", default="config/default.yaml")
    ap.add_argument("--estimate", action="store_true", help="print sample size and cost estimate only")
    ap.add_argument("--workers", type=int, default=1, help="subjects run at the same time (threads); default 1")
    args = ap.parse_args()

    cfg = load_config(args.config)
    repeats = args.repeats if args.repeats is not None else list(range(cfg["experiment"]["repeats"]))
    if args.estimate:
        estimate(cfg, args.subjects, len(repeats))
        return
    out = Path("results/experiment") / args.name
    client = LLMClient.from_config(cfg, log_path=out / "llm_calls.jsonl")
    Experiment(args.name, cfg, client, strategies=tuple(args.strategies)).run(repeats, args.subjects, workers=args.workers)


if __name__ == "__main__":
    main()
