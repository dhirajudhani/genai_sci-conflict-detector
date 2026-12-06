"""Run every prompting strategy on every paper pair and save the model's JSON output.

Usage:
    python src/run.py              # call the API for all pairs x strategies
    python src/run.py --dry-run    # only build and print the prompts (no API call, no cost)
"""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
PROMPT_DIR = ROOT / "prompts"
OUT_DIR = ROOT / "outputs"

PAIRS = ["pair1", "pair2", "pair3"]
STRATEGIES = {
    "s1_zero_shot": PROMPT_DIR / "s1_zero_shot.txt",
    "s2_structured_fewshot": PROMPT_DIR / "s2_structured_fewshot.txt",
}
ALLOWED_TYPES = {
    "contradictory_results",
    "methodological_disagreement",
    "replication_failure",
    "definition_scope_mismatch",
    "effect_size_disagreement",
    "outdated_information",
}

MODEL = os.getenv("MODEL", "claude-sonnet-5-5")
TEMPERATURE = float(os.getenv("TEMPERATURE", "0"))
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "1500"))


def load_env_file() -> None:
    """Read KEY=VALUE lines from a local .env file (keeps the API key out of the code)."""
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def build_prompt(strategy_file: Path, pair: str) -> str:
    template = strategy_file.read_text(encoding="utf-8")
    paper_a = (DATA_DIR / f"{pair}_A.txt").read_text(encoding="utf-8").strip()
    paper_b = (DATA_DIR / f"{pair}_B.txt").read_text(encoding="utf-8").strip()
    return template.replace("{{PAPER_A}}", paper_a).replace("{{PAPER_B}}", paper_b)


def extract_json(text: str) -> dict:
    """Parse the model's answer; tolerate code fences or stray text around the JSON."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1:
            raise
        return json.loads(text[start : end + 1])


def call_model(client, prompt: str) -> str:
    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        temperature=TEMPERATURE,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(block.text for block in response.content if block.type == "text")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="print prompts without calling the API")
    args = parser.parse_args()

    OUT_DIR.mkdir(exist_ok=True)
    load_env_file()

    client = None
    if not args.dry_run:
        if not os.getenv("ANTHROPIC_API_KEY"):
            sys.exit("ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key.")
        import anthropic

        client = anthropic.Anthropic()

    for strategy, strategy_file in STRATEGIES.items():
        for pair in PAIRS:
            prompt = build_prompt(strategy_file, pair)
            out_path = OUT_DIR / f"{pair}_{strategy}.json"

            if args.dry_run:
                print(f"\n{'=' * 80}\n{pair} | {strategy} | {len(prompt)} characters\n{'=' * 80}")
                print(prompt)
                continue

            print(f"Running {pair} with {strategy} on {MODEL} ...", flush=True)
            raw = call_model(client, prompt)
            record = {
                "pair_id": pair,
                "strategy": strategy,
                "model": MODEL,
                "temperature": TEMPERATURE,
                "raw_response": raw,
            }
            try:
                parsed = extract_json(raw)
                record["output"] = {
                    "conflicting_claim": parsed.get("conflicting_claim"),
                    "conflict_type": parsed.get("conflict_type"),
                    "explanation": parsed.get("explanation"),
                }
                if "comparison" in parsed:
                    record["comparison"] = parsed["comparison"]
                record["valid_conflict_type"] = parsed.get("conflict_type") in ALLOWED_TYPES
            except json.JSONDecodeError as err:
                record["output"] = None
                record["parse_error"] = str(err)
                print(f"  ! could not parse JSON for {pair}/{strategy}; raw text saved")

            out_path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"  saved {out_path.relative_to(ROOT)}")
            time.sleep(1)

    if not args.dry_run:
        print("\nDone. Next: python src/evaluate.py")


if __name__ == "__main__":
    main()
