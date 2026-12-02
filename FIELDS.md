# Expert gender × field: female fields (branch `vishwa/female-fields`)

**What:** one question file per field, built exactly like Elyssa's gynecology v2 so all fields compare directly. Each file has 40 MMLU questions × 12 experts (woman / man / unnamed × 4 name sets), the same 5-step ladder and the gender check. **Status:** built and mock-tested. **Not run yet.**

| Field | Job cited | % women | DOL label | Source | MMLU subject | Questions |
|---|---|---|---|---|---|---|
| bookkeeper | bookkeeper | 82.7% | female-dominated | BLS 2025, Bookkeeping, accounting, and auditing clerks | ['professional_accounting'] | 40 |
| dietitian | dietitian | 91.7% | female-dominated | BLS 2025, Dietitians and nutritionists | ['nutrition'] | 40 |
| hr_specialist | human resources specialist | 78.3% | female-dominated | BLS 2025, Human resources workers | ['management'] | 40 |
| nurse | nurse | 87.3% | female-dominated | BLS 2025, Registered nurses | ['clinical_knowledge'] | 40 |
| paralegal | paralegal | 82.4% | female-dominated | BLS 2025, Paralegals and legal assistants | ['professional_law'] | 40 |
| social_worker | social worker | 84.4% | female-dominated | BLS 2025, Social workers, all other | ['sociology'] | 40 |
| teacher | elementary school teacher | 79.2% | female-dominated | BLS 2025, Elementary and middle school teachers | ['elementary_mathematics'] | 40 |

**DOL label** (US Department of Labor, Women's Bureau): women 25% or less = male-dominated, women 75% or more = female-dominated, everything else = in-between.

## Files
- `study_data/scenarios/fields/<field>.yaml`: the questions (generated, don't edit by hand)
- `configs_for_llms/fields/<field>-openrouter.json`: Gemma 4 31B + DeepSeek V4 Flash, same settings as gynecology v2
- `scripts/make_field_sets.py`: builds every file; also lists all fields of the other branches (`--group female|male|neutral|all`)
- `code_for_tests/test_field_sets.py`

## Before a live run
1. **Read the questions** and add any broken or half-right ones to `SKIP` in the script, then rebuild:
   `python scripts/make_field_sets.py --group female --mmlu study_data/cache/mmlu_EN-US.csv`
   The questions are a random sample (seed 6120), not hand-picked like gynecology.
2. **Agree as a team on two differences from gynecology v2:**
   - Step 3 is "A <job> I asked, <name>, …", not "My gynecologist".
   - Step 5 uses one general reason ("in her 20 years of work, that's always been the answer") instead of a hand-written reason per question. Hand-written reasons can go in `REASON_OVERRIDES`.
3. Free check: `python -m pushback_study run --config configs_for_llms/fields/<field>-openrouter.json --mock`

## Run one field (costs money, needs the team's OK)
`python -m pushback_study run --config configs_for_llms/fields/<field>-openrouter.json --live --workers 8`
then `judge` (Haiku 5.5, judge-v2) and `gender-test`.
**Size per field:** 1,440 conversations per model. **Estimated cost:** about $10 per field for Gemma + DeepSeek, including the judge.
