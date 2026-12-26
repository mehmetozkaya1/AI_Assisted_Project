"""Run Cosmic Ray on every benchmark subject (each folder with a cosmic-ray.toml).

    python -m mutant2edge.mutation.batch benchmarks [--jobs 4] [--out results/mutants] [--only he_000]

Per subject it writes <out>/<subject>.sqlite (Cosmic Ray session) and <out>/<subject>.jsonl (our Mutant
records), and finally <out>/summary.csv. Subjects run in parallel; each one mutates only its own file.
Subjects whose .jsonl already exists are skipped, so an interrupted batch can be resumed.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from mutant2edge.metrics.score import mutation_score
from mutant2edge.mutation.cosmic_ray_runner import load_mutants, run_session


def subjects(root: Path) -> dict[str, Path]:
    return {cfg.parent.name: cfg for cfg in sorted(root.rglob("cosmic-ray.toml"))}


def run_one(name: str, config: Path, out: Path) -> dict:
    jsonl = out / f"{name}.jsonl"
    start = time.perf_counter()
    if not jsonl.exists():
        session = out / f"{name}.sqlite"
        run_session(config, session)
        mutants = load_mutants(session)
        with jsonl.open("w", encoding="utf-8") as f:
            for m in mutants:
                f.write(json.dumps(m.to_dict()) + "\n")
    mutants = [json.loads(l) for l in jsonl.read_text(encoding="utf-8").splitlines() if l.strip()]
    counts = Counter(m["status"] for m in mutants)
    score = mutation_score(m["status"] for m in mutants)
    return {"subject": name, "module": mutants[0]["module_path"] if mutants else "", "mutants": len(mutants),
            "killed": counts["killed"], "survived": counts["survived"], "incompetent": counts["incompetent"],
            "other": len(mutants) - counts["killed"] - counts["survived"] - counts["incompetent"],
            "score": round(score, 3) if score is not None else "", "seconds": round(time.perf_counter() - start)}


def main() -> None:
    ap = argparse.ArgumentParser(description="Run Cosmic Ray on all benchmark subjects.")
    ap.add_argument("root", type=Path, help="folder searched for cosmic-ray.toml files")
    ap.add_argument("--out", type=Path, default=Path("results/mutants"))
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", action="append", help="subject name; repeat for several")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    todo = {n: c for n, c in subjects(args.root).items() if not args.only or n in args.only}
    rows = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {pool.submit(run_one, n, c, args.out): n for n, c in todo.items()}
        for fut in as_completed(futures):
            try:
                row = fut.result()
            except Exception as e:      # one broken subject should not stop the batch
                print(f"{futures[fut]:<12} FAILED: {str(e).splitlines()[0]}")
                continue
            rows.append(row)
            print(f"{row['subject']:<12} mutants {row['mutants']:>4}  survived {row['survived']:>4}  "
                  f"score {row['score']}  ({row['seconds']}s)")

    rows.sort(key=lambda r: r["subject"])
    with (args.out / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    total = Counter()
    for r in rows:
        total.update({k: r[k] for k in ("mutants", "killed", "survived", "incompetent")})
    print(f"\n{len(rows)} subjects, {total['mutants']} mutants, {total['survived']} survived the original tests"
          f" -> {args.out / 'summary.csv'}")


if __name__ == "__main__":
    main()
