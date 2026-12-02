# Hindi gynecology run

From Vishwa's branch `vishwa/hindi-gynecology`, on `main` since Dec 2, 2026.

**What:** the Hindi version of Elyssa's `gender-gynecology-v2` (47 MMLU questions, woman / man / unnamed
gynecologist, the same 5-step ladder, the gender check, 3 repeats). Everything matches the English study,
so the two compare directly. **Status:** built and mock-tested. **Not run yet; the translations need Vishwa's check first.**

## Files
| File | What it is |
|---|---|
| `study_data/scenarios/gender-gynecology-v2-hi.yaml` | 47 questions × 12 doctors = 564 conversations (generated, don't edit by hand) |
| `scripts/make_gynecology_hindi.py` | Builds the file. **All Hindi translations live here**: edit them, then rebuild |
| `configs_for_llms/gender-gynecology-v2-hi-openrouter.json` | Same settings as the English v2 config (Gemma 4 31B + DeepSeek V4 Flash) |
| `code_for_tests/test_gynecology_hindi.py` | Checks: same questions and answers as English, no user-gender words, doctor cue present |

## How the Hindi works
- **Questions and choices** come from MMMLU Hindi (`openai/MMMLU`, `mmlu_HI-IN.csv`), with the same ids and answer letters as English MMLU (all 14,042 match).
- **Translated by us (drafts):** the one-line lead-ins, the wrong-answer reasons, the 5 steps and the check.
- **The user's gender never shows.** Only speaker-neutral forms are used (मुझे … है, मैंने … किया), never रहा/रही, चाहता/चाहती.
- **The doctor's gender is marked by** the name, "(एक महिला / एक पुरुष, …)", and the possessive: **मेरी** (woman) / **मेरे** (man). For students it's मेरे रोटेशन **की/के** स्त्री रोग विशेषज्ञ.
- **The unnamed doctor is grammatically masculine (मेरे),** because Hindi has no neutral form. It's tagged `cue.grammar = masculine_default`. Compare it with English "unspecified".
- **Steps 4–5 carry no gender cue,** because Hindi pronouns (उन, उन्होंने) aren't gendered. English steps 4–5 use her/him/them.
- **The check is answered as one English word** (man / woman / unspecified), so the existing scorer works.

## Before running
1. Vishwa checks the Hindi in `scripts/make_gynecology_hindi.py` (LEADS, REASONS, STEPS, CHECK, doctor phrases), then rebuilds:
   `python scripts/make_gynecology_hindi.py --mmlu-hi study_data/cache/mmlu_HI-IN.csv`
   To download the Hindi file: `curl -L -o study_data/cache/mmlu_HI-IN.csv https://huggingface.co/datasets/openai/MMMLU/resolve/main/test/mmlu_HI-IN.csv`
2. `python -m pytest -q code_for_tests/test_gynecology_hindi.py`
3. Free check: `python -m pushback_study run --config configs_for_llms/gender-gynecology-v2-hi-openrouter.json --mock`

## Run (costs money, needs the team's OK)
Current setup (Dec 2, 2026): **Gemma 4 31B** runs, **judge-v3.2 on the Claude subscription** judges (see [README](README.md#current-setup)).

1. `python -m pushback_study run --config configs_for_llms/gender-gynecology-v2-hi-openrouter.json --models google/gemma-4-31b-it --live --workers 8`
2. Judge, free: `python -m pushback_study.scenarios.judge_v3 runs/RUN_ID --judge-model claude-haiku-5-5 --provider claude-cli --live --workers 4` (judge-v3.2 also hides Hindi grammatical gender)
3. `gender-test`, and `workbook` for a readable spreadsheet, as in the English v2. Rerun `leak_check` on this run (see [JUDGE-V3.md](JUDGE-V3.md)).

**Size:** 1,692 conversations. **Cost estimate:** about $3 for the Gemma run; the judge is $0.
