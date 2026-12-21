"""python -m mutant2edge.mutation CONFIG SESSION [--no-run] [--out FILE.jsonl]"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from mutant2edge.metrics.score import mutation_score
from mutant2edge.mutation.cosmic_ray_runner import load_mutants, run_session


def main() -> None:
    ap = argparse.ArgumentParser(description="Run Cosmic Ray and list surviving mutants.")
    ap.add_argument("config", type=Path, help="Cosmic Ray .toml config")
    ap.add_argument("session", type=Path, help="session .sqlite file to create/read")
    ap.add_argument("--no-run", action="store_true", help="only read an existing session")
    ap.add_argument("--out", type=Path, help="write all mutants as JSON lines")
    args = ap.parse_args()

    if not args.no_run:
        run_session(args.config, args.session)
    mutants = load_mutants(args.session)

    counts = Counter(m.status for m in mutants)
    score = mutation_score(m.status for m in mutants)
    print(f"mutants: {len(mutants)}  " + "  ".join(f"{k}: {v}" for k, v in sorted(counts.items())))
    print(f"mutation score: {score:.3f}" if score is not None else "mutation score: n/a")
    print("\nsurviving mutants:")
    for m in mutants:
        if m.status == "survived":
            change = [l for l in m.diff.splitlines() if l.startswith(("-", "+")) and not l.startswith(("---", "+++"))]
            print(f"  {m.mutant_id}  line {m.line:<3} {m.operator:<45} {' | '.join(change)}")

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("w", encoding="utf-8") as f:
            for m in mutants:
                f.write(json.dumps(m.to_dict()) + "\n")
        print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()