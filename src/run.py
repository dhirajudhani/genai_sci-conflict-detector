"""Run prompting strategies on every paper pair and save the model's JSON output.

Strategies
    s1_zero_shot           direct instruction, no examples
    s2_structured_fewshot  structured comparison + one worked example
    s3_guided_cot          role + XML structure + decision rules + one example per type + chain-of-thought
    s4_chain               prompt chaining: call 1 extracts claims/evidence/measurement, call 2 classifies

Usage:
    python src/run.py                                   # all strategies
    python src/run.py --strategies s3_guided_cot s4_chain   # only some strategies
    python src/run.py --dry-run                         # print prompts, no API call, no cost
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
ALL_STRATEGIES = ["s1_zero_shot", "s2_structured_fewshot", "s3_guided_cot", "s4_chain"]
ALLOWED_TYPES = {
    "contradictory_results",
    "methodological_disagreement",
    "replication_failure",
    "definition_scope_mismatch",
    "effect_size_disagreement",
    "outdated_information",
}

MODEL = os.getenv("MODEL", "claude-sonnet-5-5")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "8000"))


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


def read_prompt(name: str) -> str:
    return (PROMPT_DIR / name).read_text(encoding="utf-8")


def read_papers(pair: str) -> tuple[str, str]:
    paper_a = (DATA_DIR / f"{pair}_A.txt").read_text(encoding="utf-8").strip()
    paper_b = (DATA_DIR / f"{pair}_B.txt").read_text(encoding="utf-8").strip()
    return paper_a, paper_b


def fill(template: str, **values: str) -> str:
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", value)
    return template


def extract_json(text: str) -> dict:
    """Parse the model's answer. Prefers an <answer>...</answer> block; tolerates code fences."""
    match = re.search(r"<answer>(.*?)</answer>", text, flags=re.DOTALL)
    if match:
        text = match.group(1)
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1:
            raise
        return json.loads(text[start : end + 1])


def call_model(client, prompt: str) -> str:
    # Note: the current Anthropic SDK does not accept a `temperature` argument,
    # so the model's default sampling is used. Outputs are saved to outputs/ so
    # the exact results reported are reproducible from the repository.
    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        messages=[{"role": "user", "content": prompt}],
    )
    text = "".join(block.text for block in response.content if block.type == "text")
    if not text.strip():
        # Make an empty answer visible instead of failing silently.
        block_types = [block.type for block in response.content]
        print(f"  ! empty text: stop_reason={response.stop_reason}, blocks={block_types}")
        return f"[EMPTY RESPONSE] stop_reason={response.stop_reason}, blocks={block_types}"
    return text


# ---------------------------------------------------------------- strategies
# Each strategy returns (list of (step_name, prompt, raw_response), final_raw_text).
# In dry-run mode `client` is None and the prompts are only printed.

SINGLE_PROMPT_FILES = {
    "s1_zero_shot": "s1_zero_shot.txt",
    "s2_structured_fewshot": "s2_structured_fewshot.txt",
    "s3_guided_cot": "s3_guided_cot.txt",
}


def run_single(strategy: str, pair: str, client):
    paper_a, paper_b = read_papers(pair)
    prompt = fill(read_prompt(SINGLE_PROMPT_FILES[strategy]), PAPER_A=paper_a, PAPER_B=paper_b)
    raw = call_model(client, prompt) if client else ""
    return [("main", prompt, raw)], raw


def run_chain(pair: str, client):
    paper_a, paper_b = read_papers(pair)
    prompt1 = fill(read_prompt("s4_chain_step1_extract.txt"), PAPER_A=paper_a, PAPER_B=paper_b)
    raw1 = call_model(client, prompt1) if client else ""
    extraction = raw1 if client else "<output of step 1>"
    if client:
        try:
            extraction = json.dumps(extract_json(raw1), indent=2, ensure_ascii=False)
        except json.JSONDecodeError:
            extraction = raw1  # pass the raw text on if it is not valid JSON
    prompt2 = fill(read_prompt("s4_chain_step2_classify.txt"), EXTRACTION=extraction)
    raw2 = call_model(client, prompt2) if client else ""
    return [("step1_extract", prompt1, raw1), ("step2_classify", prompt2, raw2)], raw2


def run_strategy(strategy: str, pair: str, client):
    if strategy == "s4_chain":
        return run_chain(pair, client)
    return run_single(strategy, pair, client)


# ---------------------------------------------------------------- main

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="print prompts without calling the API")
    parser.add_argument("--strategies", nargs="+", choices=ALL_STRATEGIES, default=ALL_STRATEGIES)
    args = parser.parse_args()

    OUT_DIR.mkdir(exist_ok=True)
    load_env_file()

    client = None
    if not args.dry_run:
        if not os.getenv("ANTHROPIC_API_KEY"):
            sys.exit("ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key.")
        import anthropic

        client = anthropic.Anthropic()

    for strategy in args.strategies:
        for pair in PAIRS:
            if args.dry_run:
                steps, _ = run_strategy(strategy, pair, None)
                for step_name, prompt, _ in steps:
                    print(f"\n{'=' * 80}\n{pair} | {strategy} | {step_name} | {len(prompt)} chars\n{'=' * 80}")
                    print(prompt)
                continue

            print(f"Running {pair} with {strategy} on {MODEL} ...", flush=True)
            steps, final_raw = run_strategy(strategy, pair, client)
            record = {
                "pair_id": pair,
                "strategy": strategy,
                "model": MODEL,
                "steps": [{"step": s, "raw_response": r} for s, _, r in steps],
            }
            try:
                parsed = extract_json(final_raw)
                record["output"] = {
                    "conflicting_claim": parsed.get("conflicting_claim"),
                    "conflict_type": parsed.get("conflict_type"),
                    "explanation": parsed.get("explanation"),
                }
                for extra in ("comparison", "analysis"):
                    if extra in parsed:
                        record[extra] = parsed[extra]
                record["valid_conflict_type"] = parsed.get("conflict_type") in ALLOWED_TYPES
            except json.JSONDecodeError as err:
                record["output"] = None
                record["parse_error"] = str(err)
                print(f"  ! could not parse JSON for {pair}/{strategy}; raw text saved")

            out_path = OUT_DIR / f"{pair}_{strategy}.json"
            out_path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"  saved {out_path.relative_to(ROOT)}")
            time.sleep(1)

    if not args.dry_run:
        print("\nDone. Next: python src/evaluate.py")


if __name__ == "__main__":
    main()