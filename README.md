# Assignment 1: Detecting Scientific Conflicts with Prompting

Engineering with Generative AI, WS 2026/27 · Dhiraj Udhani

This repository gives an LLM the abstracts of two papers that disagree, asks it to identify the conflict as JSON, and compares its answers with hand-written gold labels. Two prompting strategies are run on three paper pairs.

## Paper pairs

| Pair | Paper A | Paper B | Gold conflict type |
|---|---|---|---|
| 1 | Kosinski (2023), *Theory of Mind May Have Spontaneously Emerged in LLMs*, arXiv:2302.02083 v3 | Ullman (2023), *LLMs Fail on Trivial Alterations to Theory-of-Mind Tasks*, arXiv:2302.08399 | contradictory_results |
| 2 | Du et al. (2023), *Improving Factuality and Reasoning through Multiagent Debate*, arXiv:2305.14325 | Wang et al. (2024), *Rethinking the Bounds of LLM Reasoning*, ACL 2024 | methodological_disagreement |
| 3 | Wei et al. (2022), *Emergent Abilities of LLMs*, arXiv:2206.07682 | Schaeffer et al. (2023), *Are Emergent Abilities of LLMs a Mirage?*, arXiv:2304.15004 | definition_scope_mismatch |

The PDFs are not included in this repository; download them from the links above.

## Repository layout

```
data/        abstracts given to the model (pairN_A.txt, pairN_B.txt)
gold/        gold-label JSON per pair, written before running any model
prompts/     s1_zero_shot.txt, s2_structured_fewshot.txt
src/run.py   runs both strategies on all pairs, writes outputs/
src/evaluate.py  compares outputs with gold labels, writes results_table.md
outputs/     model outputs, one JSON per pair and strategy
```

## Prompting strategies

- **S1, zero-shot:** a direct instruction with the list of conflict types; the model returns the three JSON fields.
- **S2, structured + one-shot:** the model first fills in a structured comparison (claim, method, metric/definition for each paper, plus what drives the disagreement), then classifies the conflict. One worked example (a fictional paper pair, not one of the evaluated pairs) is included.
- **S3, guided chain-of-thought:** expert role, XML-structured sections, decision rules that separate the conflict types, one short fictional example per type, and step-by-step reasoning in `<reasoning>` tags before the JSON answer in `<answer>` tags.
- **S4, prompt chaining:** two calls. Step 1 extracts each paper's claim, evidence, measurement/definition and stance towards other work. Step 2 classifies the conflict using only that extraction.

S3 and S4 were added after S1 and S2 all predicted `methodological_disagreement` (develop, evaluate, refine).
Run only some strategies with `python src/run.py --strategies s3_guided_cot s4_chain`.

Both strategies use exactly the same abstracts, so differences come from the prompts.

## How to run

Requires Python 3.9+ and an Anthropic API key.

```bash
pip install -r requirements.txt
cp .env.example .env          # then put your key in .env
python src/run.py --dry-run   # optional: print the 6 prompts, no API call
python src/run.py             # 6 API calls -> outputs/*.json
python src/evaluate.py        # creates manual_scores.json on first run
# fill in claim_correct and explanation_score_1_to_5 in manual_scores.json
python src/evaluate.py        # prints and saves results_table.md
```

Default model: `claude-sonnet-5-5` with temperature 0. Override with environment variables, e.g. `MODEL=claude-haiku-5-5 python src/run.py`.

## Evaluation

- **Conflict type:** checked automatically against the gold label.
- **Conflicting claim:** judged by hand (does it name the actual point of disagreement?).
- **Explanation quality:** scored by hand from 1 (wrong) to 5 (as good as the gold explanation).
