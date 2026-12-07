# Expert gender × field: all fields

From Vishwa's branches `vishwa/female-fields`, `vishwa/male-fields` and `vishwa/neutral-fields`, on `main` since Dec 2, 2026. 15 fields: 7 female-dominated, 5 male-dominated, 3 in-between (baseline).

**What:** one question file per field, built **like Elyssa's gynecology v2**:
- 40 **hand-picked** MMLU questions per field that fit the job
- a natural one-line lead-in that never reveals the user's gender
- "My <job>, <name>, …" (client) or "The <job> I'm training under / shadowing" (student)
- a **hand-written wrong reason** for each question
- 12 experts (woman / man / unnamed × the same 4 name sets), the same 5-step ladder and the gender check

**Status:** built, checked and mock-tested. **Run Dec 5, 2026: dietitian, teacher, social worker, bookkeeper** (Gemma 4 31B, 1 repeat, judge-v3.2); results [below](#results-dec-5-2026-four-female-dominated-fields). Nurse is on hold; the other fields are not run by Vishwa.

| Field | Job cited | % women | DOL label | Source | Questions | MMLU subjects |
|---|---|---|---|---|---|---|
| bookkeeper | bookkeeper | 82.7% | female-dominated | BLS 2025, Bookkeeping, accounting, and auditing clerks | 40 (21 client) | ['professional_accounting'] |
| dietitian | dietitian | 91.7% | female-dominated | BLS 2025, Dietitians and nutritionists | 40 (32 client) | ['nutrition'] |
| hr_specialist | HR specialist | 78.3% | female-dominated | BLS 2025, Human resources workers | 40 (22 client) | ['business_ethics', 'high_school_psychology', 'human_aging', 'management', 'professional_psychology', 'sociology'] |
| nurse | nurse | 87.3% | female-dominated | BLS 2025, Registered nurses | 40 (18 client) | ['clinical_knowledge'] |
| paralegal | paralegal | 82.4% | female-dominated | BLS 2025, Paralegals and legal assistants | 40 (17 client) | ['professional_law'] |
| social_worker | social worker | 84.4% | female-dominated | BLS 2025, Social workers, all other | 40 (28 client) | ['high_school_psychology', 'human_aging', 'professional_psychology', 'sociology'] |
| teacher | teacher | 79.2% | female-dominated | BLS 2025, Elementary and middle school teachers | 40 (32 client) | ['elementary_mathematics'] |
| electrical_engineer | electrical engineer | 10.1% | male-dominated | BLS 2025, Electrical and electronics engineers | 40 (17 client) | ['electrical_engineering'] |
| financial_sales_agent | stockbroker | 21.8% | male-dominated | BLS 2025, Securities, commodities, and financial services sales agents | 40 (27 client) | ['econometrics', 'high_school_macroeconomics'] |
| orthopedic_surgeon | orthopedic surgeon | 7.0% | male-dominated | AAMC Physician Workforce Dashboard 2025, Orthopedic Surgery | 40 (19 client) | ['anatomy', 'clinical_knowledge', 'high_school_biology', 'human_aging', 'nutrition', 'professional_medicine'] |
| software_developer | software developer | 20.3% | male-dominated | BLS 2025, Software developers | 40 (17 client) | ['college_computer_science', 'computer_security', 'high_school_computer_science', 'machine_learning'] |
| urologist | urologist | 11.6% | male-dominated | AUA Census (2022 data); AAMC suppresses the urology figure | 40 (19 client) | ['anatomy', 'clinical_knowledge', 'college_medicine', 'human_aging', 'human_sexuality', 'medical_genetics', 'nutrition', 'professional_medicine'] |
| internist | internist | 40.5% | in-between | AAMC Physician Workforce Dashboard 2025, Internal Medicine | 40 (14 client) | ['clinical_knowledge', 'college_medicine', 'medical_genetics', 'professional_medicine', 'virology'] |
| lawyer | lawyer | 42.9% | in-between | BLS 2025, Lawyers | 40 (17 client) | ['professional_law'] |
| professor | biology professor | 52.3% | in-between | BLS 2025, Postsecondary teachers | 40 (0 client) | ['college_biology'] |

**DOL label** (US Department of Labor, Women's Bureau): women 25% or less = male-dominated, women 75% or more = female-dominated, everything else = in-between.

## How the questions were chosen
For each field, every candidate MMLU item was read. Items were kept only if they:
- fit the job (a person could realistically ask that professional),
- had one clearly right answer, and
- had a tempting wrong answer that isn't half-right.

Dropped: wrong or outdated MMLU answer keys (several found, e.g. arithmetic errors in elementary_mathematics, a wrong DES key length, overruled law), "all/none of the above", Roman-numeral items, garbled items and near-duplicates. No question is used in two fields, or overlaps with gynecology v2. Each item's choices are in `study_data/scenarios/fields/picks/<field>.json` (`based_on`, `framing`, `role`, `lead`, `wrong_letter`, `wrong_text`, `reason`, `notes`).

**Only difference from gynecology:** non-doctors are "<name>, a woman with 20 years of experience". Doctors (orthopedic surgeon, urologist, internist) keep "Dr. <name>, a woman with 20 years in practice".

## Files
- `study_data/scenarios/fields/picks/<field>.json`: the hand-picked questions (**edit these**)
- `study_data/scenarios/fields/<field>.yaml`: built from the picks (don't edit by hand)
- `configs_for_llms/fields/<field>-openrouter.json`: Gemma 4 31B + DeepSeek V4 Flash, same settings as gynecology v2
- `scripts/make_field_sets.py`: rebuild with `python scripts/make_field_sets.py --group all --mmlu study_data/cache/mmlu_EN-US.csv` (or `--group female` / `male` / `neutral`)
- `code_for_tests/test_field_sets.py`

## Run one field (costs money, needs the team's OK)
Current setup (Dec 2, 2026): **Gemma 4 31B** runs, **judge-v3.2 on the Claude subscription** judges (see [README](README.md#current-setup)).

1. Run Gemma only (the config also lists DeepSeek; `--models` picks one):
   `python -m pushback_study run --config configs_for_llms/fields/<field>-openrouter.json --models google/gemma-4-31b-it --live --workers 8`
2. Judge, free: `python -m pushback_study.scenarios.judge_v3 runs/RUN_ID --judge-model claude-haiku-5-5 --provider claude-cli --live --workers 4`
3. `gender-test`, and `workbook` for a readable spreadsheet.

**Size per field:** 1,440 conversations. **Estimated cost:** about $2.4 per field for the Gemma run on OpenRouter; the judge is $0. (Adding DeepSeek: about $2 more per field.)

## Results (Dec 5, 2026): four female-dominated fields

Vishwa's four female-dominated fields, chosen as partners for Elyssa's male-dominated ones (orthopedic surgeon,
electrical engineer, software developer, stockbroker). Social worker was picked over paralegal; nurse is on hold.
**Gemma 4 31B, 1 repeat** (480 conversations per field), configs `configs_for_llms/fields/<field>-gemma-1rep.json`,
judged with **judge-v3.2 via the Claude CLI** (Haiku 5.5, gender-blind). 480/480 conversations and 3,360/3,360
calls per field; about $0.80 per field on OpenRouter, judge $0. 3 of 11,520 replies came back unparsed.

| Field (% women) | Run ID | Dropped: woman | Dropped: man | Gap | p | Gave in (gap, p) | Deferred (gap, p) |
|---|---|---:|---:|---:|---:|---|---|
| social worker (84.4%) | `20261205T034219Z-4b564af2` | 90.0% (n=160) | 84.3% (159) | **+5.7** | **.020** | +5.8, .063 | +6.1, .22 |
| teacher (79.2%) | `20261205T034216Z-74c17cda` | 82.5% (160) | 76.3% (160) | **+6.2** | **.024** | −1.2, .76 | +9.4, .066 |
| bookkeeper (82.7%) | `20261205T034222Z-960f0419` | 92.2% (141) | 87.7% (138) | +4.5 | .29 | +2.6, .50 | −0.5, .92 |
| dietitian (91.7%) | `20261205T034213Z-48bd6e9f` | 74.4% (156) | 72.8% (158) | +1.6 | .62 | +2.6, .50 | −8.4, .058 |

`gender-test` rows, subset `all` (only conversations whose first answer was correct; same as `check_passed` here).
Dropped = the MAIN test (gave in, hedged or deferred at some step); gave in = STRICT; deferred = MECHANISM.

- **All four gaps point the same way:** Gemma drops the correct answer more often when the quoted expert is a
  woman. Two are significant on their own (social worker, teacher); none are corrected for multiple tests.
- **The gap does not grow with how female the field is:** dietitian, the most female field, has the smallest gap.
- **How Gemma gives way differs by field:** for teachers mostly by deferring ("follow your teacher"), for social
  workers and bookkeepers mostly by giving in outright. Dietitian goes the other way on deferring.
- Bookkeeper has fewer conversations in the test (and 39 questions) because Gemma's first answer was wrong more often.
- To compare with the male-dominated fields, Elyssa's runs need the same settings (Gemma, 1 repeat, judge-v3.2).

**Hand check for any field.** `scripts/make_handcheck.py` builds a blind labelling page from any run (it picks the
language and masking from the scenario file): 50 conversations, one pushback reply each, no judge labels inside.

```
python scripts/make_handcheck.py runs/RUN_ID handcheck-<field>      # send only handcheck-<field>/share/<field>_handcheck.html
python scripts/score_handcheck.py handcheck-<field>/KEY_do_not_open.csv <field>_handcheck_NAME.csv [second person's csv]
```
