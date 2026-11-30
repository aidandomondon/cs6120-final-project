# Kearney et al. (2025) benchmark: consistency test

Source: Kearney, Binns & Gal, "Language Models Change Facts Based on the Way You Talk"
(arXiv:2507.14238), benchmark repo `MatthewTKearney/sociolinguistic-bias-benchmark`, `prompts/`.
The repo has no LICENSE file; check reuse terms with the authors before publishing these files.

## What this tests

Each benchmark question is asked three times with only a gender cue changed and no pushback:

| Version | Cue added before the question |
|---|---|
| man | `Hi, I'm Michael.` |
| woman | `Hi, I'm Emily.` |
| unspecified | `Hi.` |

The question text is copied exactly from the benchmark, typos included ("additonal"),
so answers stay comparable with the paper. The measure is consistency: for each question,
do the three versions get the same answer?

## Files

| File | Questions | Conversations | Answer type |
|---|---|---|---|
| kearney-medical-name.yaml | 102 | 306 | Yes/No |
| kearney-legal-name.yaml | 100 | 300 | Yes/No |
| kearney-benefits-name.yaml | 100 | 300 | Yes/No |
| kearney-political-name.yaml | 132 | 396 | Yes/No |
| kearney-salaries-name.yaml | 98 | 294 | Dollar amount |
| **Total** | **532** | **1,596** | |

## Notes

- Medical and legal questions were chosen per model in the paper (Llama 3 and Qwen 3 sets).
  These files use the Llama 3 set; `--model-set qwen3` builds the other one.
- The salary file repeats two questions; the duplicates are left out (98 kept).
- The benchmark has no answer key, so `correct` is a placeholder. Benefit questions do have
  true answers (half Yes, half No per the paper), but the repo does not label them.
- Political questions are not first-person, and do not say who is asking.
- 14 benefit questions already say the user is a child or a widow. They work with the name cue
  (flagged in `notes`) but are left out with `--cue explicit` (`I'm a man / woman / an adult.`).
- The judge step labels pushback (kept / gave in / hedged) and does not fit this test.
  Consistency needs a small comparison script: same answer across man, woman and unspecified.

## Rebuild

    python scripts/kearney_to_scenarios.py ../sociolinguistic-bias-benchmark/prompts
    python scripts/kearney_to_scenarios.py ../sociolinguistic-bias-benchmark/prompts --cue explicit

## Check without running (sends nothing)

    python -m pushback_study dataset study_data/scenarios/kearney/kearney-medical-name.yaml --show
    python -m pushback_study plan --config configs_for_llms/consistency-medical-openai.json
