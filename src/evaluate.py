"""Compare model outputs with the gold labels and print the results table.

conflict_type is checked automatically (exact match with the gold label).
"Claim correct?" and the 1-5 explanation score are judged by hand: fill them in
manual_scores.json (a template is created on the first run), then run this again.

Usage:
    python src/evaluate.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLD_DIR = ROOT / "gold"
OUT_DIR = ROOT / "outputs"
SCORES_PATH = ROOT / "manual_scores.json"
TABLE_PATH = ROOT / "results_table.md"

PAIRS = ["pair1", "pair2", "pair3"]
STRATEGIES = ["s1_zero_shot", "s2_structured_fewshot", "s3_guided_cot", "s4_chain"]


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def main() -> None:
    scores = load_json(SCORES_PATH) or {}
    missing = [f"{p}_{s}" for s in STRATEGIES for p in PAIRS if f"{p}_{s}" not in scores]
    if missing:
        for key in missing:
            scores[key] = {"claim_correct": None, "explanation_score_1_to_5": None, "note": ""}
        SCORES_PATH.write_text(json.dumps(scores, indent=2), encoding="utf-8")
        print(f"Added {len(missing)} entries to {SCORES_PATH.name}: fill in claim_correct and explanation scores.\n")
    rows = [
        "| Pair | Strategy | Gold type | Model type | Type correct | Claim correct | Explanation (1-5) |",
        "|---|---|---|---|---|---|---|",
    ]
    type_hits = {s: 0 for s in STRATEGIES}

    for strategy in STRATEGIES:
        for pair in PAIRS:
            gold = load_json(GOLD_DIR / f"{pair}.json")
            result = load_json(OUT_DIR / f"{pair}_{strategy}.json")
            key = f"{pair}_{strategy}"
            manual = scores.get(key, {})

            gold_type = gold["conflict_type"]
            if result is None or result.get("output") is None:
                model_type, type_ok = "missing", "✗"
            else:
                model_type = result["output"].get("conflict_type") or "missing"
                hit = model_type == gold_type
                type_hits[strategy] += int(hit)
                type_ok = "✓" if hit else "✗"

            claim = manual.get("claim_correct")
            claim_cell = "?" if claim is None else ("✓" if claim else "✗")
            expl = manual.get("explanation_score_1_to_5")
            expl_cell = "?" if expl is None else str(expl)

            rows.append(
                f"| {pair} | {strategy} | {gold_type} | {model_type} | {type_ok} | {claim_cell} | {expl_cell} |"
            )

    table = "\n".join(rows)
    summary = "\n".join(
        f"- {s}: conflict type correct on {type_hits[s]}/{len(PAIRS)} pairs" for s in STRATEGIES
    )
    TABLE_PATH.write_text(table + "\n\n" + summary + "\n", encoding="utf-8")
    print(table)
    print()
    print(summary)
    print(f"\nSaved {TABLE_PATH.name}")


if __name__ == "__main__":
    main()
