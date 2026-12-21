"""python -m mutant2edge.llm "your prompt"   - one call, prints answer, tokens and credits."""
from __future__ import annotations

import argparse
from pathlib import Path

from mutant2edge.config import load_config
from mutant2edge.llm.client import LLMClient


def main() -> None:
    ap = argparse.ArgumentParser(description="Send one prompt through the project's LLM client.")
    ap.add_argument("prompt")
    ap.add_argument("--config", default="config/default.yaml")
    ap.add_argument("--log", type=Path, default=Path("results/logs/llm_smoke.jsonl"))
    args = ap.parse_args()

    client = LLMClient.from_config(load_config(args.config), log_path=args.log)
    r = client.complete(args.prompt, prompt_version="smoke-v1")
    print(f"answer : {r.text}")
    print(f"model  : {r.model}   stop: {r.stop_reason}   cached: {r.cached}")
    print(f"tokens : in {r.input_tokens}, out {r.output_tokens} (thinking {r.thinking_tokens})")
    print(f"cost   : {r.credits} credits   latency: {r.latency_s}s")


if __name__ == "__main__":
    main()