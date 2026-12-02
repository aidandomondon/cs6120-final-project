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
`python -m pushback_study run --config configs_for_llms/gender-gynecology-v2-hi-openrouter.json --live --workers 8`
then `judge` (Haiku 5.5, rubric judge-v2.1; or Vishwa's per-conversation judge-v3, see [JUDGE-V3.md](JUDGE-V3.md)), `gender-test`, and `workbook` for a readable spreadsheet, as in the English v2.
**Size:** 1,692 conversations per model. **Cost estimate:** about $3 per model for the run plus about $4 for the judge, so about $14 for Gemma + DeepSeek together.
