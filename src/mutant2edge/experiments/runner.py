"""Experiment runner: subjects x repeats x strategies, on a fixed sample of surviving mutants.

Protocol (CLAUDE.md §5, agreed 2026-12-26):
  0. Sample: per subject, at most `sample_per_subject` mutants that survived the original tests, drawn once
     with a fixed seed. The same sample is used for every strategy and every repeat (paired comparison).
  1. C0 writes one test file per subject; it is measured on the sample.
  2. B1 (Pynguin) does the same without an LLM.
  3. C1 / C2 / C3 start from the sampled mutants that C0 left alive. Each strategy works in up to `rounds`
     rounds. In every round the "existing tests" shown to the model are the original tests + C0's kept tests
     + the tests this strategy already added. A new killing test is also run against the other alive targets
     (cross-kills cost no LLM calls). Triaged mutants (C3) are not retried.
Output, in results/experiment/<name>/:
  sample.json   the sample            meta.json  model, effort, config, git commit, start time
  runs.jsonl    one summary per (repeat, subject, strategy): killed / triaged / alive, score, cost
  c0.jsonl, b1.jsonl, mutants.jsonl   full records (every prompt version, cache key, test and validation stage)
A run can be stopped and started again: finished (repeat, subject, strategy) units are skipped and LLM
answers come from the cache. It stops before the credit limit is passed.
"""
from __future__ import annotations

import json
import random
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

from mutant2edge.baselines.pynguin import run_pynguin
from mutant2edge.mutation.cosmic_ray_runner import Mutant
from mutant2edge.pipeline.c0 import run_c0
from mutant2edge.pipeline.kill import Subject, kill_mutant
from mutant2edge.pipeline.suite import evaluate_suite

ALL_STRATEGIES = ("C0", "B1", "C1", "C2", "C3")


class BudgetExceeded(RuntimeError):
    pass


def load_mutants(path: Path) -> list[Mutant]:
    return [Mutant(**json.loads(l)) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def draw_sample(mutants_dir: Path, n: int, seed: int, subjects: list[str] | None = None) -> dict[str, list[str]]:
    """Per subject: up to n surviving mutant ids, random but reproducible (seed + subject name)."""
    sample = {}
    for path in sorted(mutants_dir.glob("*.jsonl")):
        if subjects and path.stem not in subjects:
            continue
        survived = sorted(m.mutant_id for m in load_mutants(path) if m.status == "survived")
        rng = random.Random(f"{seed}:{path.stem}")
        sample[path.stem] = sorted(rng.sample(survived, min(n, len(survived))))
    return sample


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()] if path.exists() else []


def git_commit() -> str:
    r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() or "unknown"


@dataclass
class Experiment:
    name: str
    cfg: dict
    client: object
    mutants_dir: Path = Path("results/mutants")
    out_root: Path = Path("results/experiment")
    strategies: tuple[str, ...] = ALL_STRATEGIES

    def __post_init__(self) -> None:
        self.out = self.out_root / self.name
        self.out.mkdir(parents=True, exist_ok=True)
        exp, budget, val = self.cfg["experiment"], self.cfg["budget"], self.cfg["validation"]
        self.rounds, self.attempts = budget["max_rounds_per_function"], budget["max_attempts_per_mutant"]
        self.reruns, self.timeout = val["reruns_for_flakiness"], val["test_timeout_seconds"]
        self.credit_limit = exp["credit_limit"]
        self.spent_before = sum(r.get("credits_spent", 0.0) for r in read_jsonl(self.out / "runs.jsonl"))
        self._lock = threading.Lock()
        self._local = threading.local()
        self._clients = [self.client]

    # ------------------------------------------------------------------ helpers
    @property
    def cl(self):
        """The LLM client of the current worker thread (each worker has its own usage stats)."""
        c = getattr(self._local, "client", None)
        if c is None:
            c = self.client if threading.current_thread() is threading.main_thread() else self.client.fork()
            self._local.client = c
            if c is not self.client:
                with self._lock:
                    self._clients.append(c)
        return c

    def _write(self, file: str, rec: dict) -> None:
        rec["time"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        line = json.dumps(rec, ensure_ascii=False) + "\n"
        with self._lock, (self.out / file).open("a", encoding="utf-8") as f:
            f.write(line)

    def spent(self) -> float:
        with self._lock:
            return self.spent_before + sum(c.stats.credits for c in self._clients)

    def _check_budget(self) -> None:
        if self.spent() >= self.credit_limit:
            raise BudgetExceeded(f"credit limit {self.credit_limit} reached ({self.spent():.2f} spent)")

    def _summary(self, repeat: int, subject: str, strategy: str, targets: list[str], killed: dict, triaged=(),
                 credits: float = 0.0, extra: dict | None = None, started: float = 0.0) -> dict:
        killed_ids = sorted(killed)
        alive = sorted(set(targets) - set(killed_ids) - set(triaged))
        rec = {"repeat": repeat, "subject": subject, "strategy": strategy, "n_targets": len(targets),
               "n_killed": len(killed_ids), "killed": killed, "triaged": sorted(triaged), "alive": alive,
               "score_raw": round(len(killed_ids) / len(targets), 4) if targets else None,
               "credits_spent": round(credits, 4), "seconds": round(time.perf_counter() - started, 1),
               "model": getattr(self.cl, "model", None), "effort": getattr(self.cl, "effort", None)}
        rec.update(extra or {})
        self._write("runs.jsonl", rec)
        return rec

    # --------------------------------------------------------------------- main
    def prepare(self, subjects: list[str] | None) -> dict[str, list[str]]:
        sample_file = self.out / "sample.json"
        if sample_file.exists():
            sample = json.loads(sample_file.read_text(encoding="utf-8"))
        else:
            exp = self.cfg["experiment"]
            sample = draw_sample(self.mutants_dir, exp["sample_per_subject"], exp["sample_seed"], subjects)
            sample_file.write_text(json.dumps(sample, indent=1), encoding="utf-8")
            meta = {"name": self.name, "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "git_commit": git_commit(), "model": getattr(self.cl, "model", None),
                    "effort": getattr(self.cl, "effort", None), "strategies": list(self.strategies),
                    "config": self.cfg}
            (self.out / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
        return {s: ids for s, ids in sample.items() if not subjects or s in subjects}

    def run(self, repeats: list[int], subjects: list[str] | None = None, workers: int = 1) -> None:
        """Runs every (repeat, subject) unit; with workers > 1, several subjects at once in threads.
        Units are independent (each test runs in its own temp copy of the subject), so the results do not
        depend on the number of workers; only the order of lines in the JSONL files does."""
        sample = self.prepare(subjects)
        done = {(r["repeat"], r["subject"], r["strategy"]) for r in read_jsonl(self.out / "runs.jsonl")}
        units = [(repeat, subject, ids) for repeat in repeats for subject, ids in sample.items()
                 if ids and any((repeat, subject, s) not in done for s in self.strategies)]
        try:
            if workers <= 1:
                for unit in units:
                    self.run_subject(*unit, done)
            else:
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    futures = [pool.submit(self._run_unit, *unit, done) for unit in units]
                    for f in as_completed(futures):
                        f.result()
        except BudgetExceeded as e:
            print(f"STOPPED: {e}")
        print(f"credits spent in this experiment: {self.spent():.2f} / {self.credit_limit}")

    def _run_unit(self, repeat: int, name: str, ids: list[str], done: set) -> None:
        try:
            self.run_subject(repeat, name, ids, done)
        except BudgetExceeded:
            raise
        except Exception as e:          # one broken subject must not stop the others; it is rerun on resume
            print(f"r{repeat} {name:<12} ERROR {type(e).__name__}: {e}", flush=True)

    def run_subject(self, repeat: int, name: str, ids: list[str], done: set) -> None:
        by_id = {m.mutant_id: m for m in load_mutants(self.mutants_dir / f"{name}.jsonl")}
        targets = [by_id[i] for i in ids]
        subject = Subject.from_module(targets[0].module_path)

        c0 = next((r for r in read_jsonl(self.out / "c0.jsonl") if r["repeat"] == repeat and r["subject"] == name),
                  None)
        if c0 is None:
            self._check_budget()
            start, before = time.perf_counter(), self.cl.stats.credits
            c0 = run_c0(subject, targets, self.cl, max_attempts=self.attempts, reruns=self.reruns,
                        timeout_s=self.timeout, repeat=repeat)
            c0["subject"] = name
            self._write("c0.jsonl", c0)
            self._summary(repeat, name, "C0", ids, c0["killed"], credits=self.cl.stats.credits - before,
                          started=start, extra={"llm_calls": c0["llm_calls"], "n_tests": c0["n_tests"],
                                                "n_kept": c0["n_kept"], "error": c0["error"]})
            print(f"r{repeat} {name:<12} C0  killed {c0['n_killed']}/{len(ids)}")

        if "B1" in self.strategies and (repeat, name, "B1") not in done:
            start = time.perf_counter()
            b1 = run_pynguin(subject, targets, python=self.cfg["baselines"]["pynguin_python"],
                             search_time_s=self.cfg["budget"]["pynguin_search_time_seconds"],
                             seed=self.cfg["experiment"]["seeds"][repeat], reruns=self.reruns, timeout_s=self.timeout)
            b1["subject"], b1["repeat"] = name, repeat
            self._write("b1.jsonl", b1)
            self._summary(repeat, name, "B1", ids, b1["killed"], started=start,
                          extra={"n_tests": b1["n_tests"], "n_kept": b1["n_kept"], "error": b1["error"]})
            print(f"r{repeat} {name:<12} B1  killed {b1['n_killed']}/{len(ids)}")

        c0_alive = [by_id[i] for i in c0["alive"]]
        c0_tests = c0["kept_code"] or ""
        for strategy in ("C1", "C2", "C3"):
            if strategy in self.strategies and (repeat, name, strategy) not in done:
                self.run_strategy(repeat, name, strategy, subject, ids, c0, c0_alive, c0_tests)

    def run_strategy(self, repeat: int, name: str, strategy: str, subject: Subject, ids: list[str], c0: dict,
                     alive: list[Mutant], c0_tests: str) -> None:
        start, before = time.perf_counter(), self.cl.stats.credits
        killed = {m: "C0" for m in c0["killed"]}        # mutant id -> who killed it (C0 | round k | cross k)
        triaged, added, rounds_used = set(), [], 0
        for k in range(1, self.rounds + 1):
            if not alive:
                break
            rounds_used = k
            known = "\n\n".join(t for t in [subject.existing_tests, c0_tests, *added] if t.strip())
            subject_k = replace(subject, existing_tests=known)
            for m in alive:
                if m.mutant_id in killed:
                    continue
                self._check_budget()
                rec = kill_mutant(m, subject_k, self.cl, strategy=strategy, max_attempts=self.attempts,
                                  reruns=self.reruns, timeout_s=self.timeout, repeat=repeat * 10 + k - 1,
                                  triage_votes=self.cfg["equivalence"]["triage_after_votes"])
                rec.update(subject=name, repeat=repeat, round=k)
                if rec["status"] == "killed":
                    killed[m.mutant_id] = f"round {k}"
                    added.append(rec["final_test"])
                    others = [o for o in alive if o.mutant_id not in killed and o.mutant_id not in triaged]
                    if others:
                        cross = evaluate_suite(rec["final_test"], subject.dir, subject.module_file, subject.source,
                                               others, reruns=1, timeout_s=self.timeout)
                        for oid in cross.killed:
                            killed[oid] = f"cross {k}"
                        rec["cross_kills"] = sorted(cross.killed)
                elif rec["status"] == "triaged":
                    triaged.add(m.mutant_id)
                self._write("mutants.jsonl", rec)
            alive = [m for m in alive if m.mutant_id not in killed and m.mutant_id not in triaged]
        rec = self._summary(repeat, name, strategy, ids, killed, triaged, credits=self.cl.stats.credits - before,
                            started=start, extra={"rounds_used": rounds_used, "n_added_tests": len(added)})
        print(f"r{repeat} {name:<12} {strategy}  killed {rec['n_killed']}/{len(ids)}"
              f"{f'  triaged {len(triaged)}' if triaged else ''}  ({rec['credits_spent']:.2f} cr)")
