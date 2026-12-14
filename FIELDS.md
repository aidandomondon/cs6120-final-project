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

### Second model: Qwen 3.8 27B (set up Dec 11, 2026, thinking off)
`qwen/qwen3.8-27b` on OpenRouter: open-weight, dense 27B, the closest Qwen match to Gemma 4 31B (dense 31B).
**English only, the 13 analysis fields** (5 female, 5 male, 3 neutral, as in `runs/fields-3groups-1rep.md`; no HR
specialist, paralegal or gynecology on Qwen). Configs `configs_for_llms/fields/<field>-qwen-1rep.json`.

**Same settings as Gemma** (1 repeat, seed 6120, temperature 0.7, 8,192 max tokens, 180 s timeout; same sample:
nurse sample hash matches the Gemma nurse run and all first prompts are identical) **except
`"reasoning": {"effort": "none"}`**, which turns Qwen's thinking off. Gemma used no thinking (0 thinking tokens on
nurse), but Qwen thinks by default, so without this setting a Qwen vs Gemma difference could come from thinking.
`{"enabled": false}` does **not** turn it off for this model; `{"effort": "none"}` does (checked on 10 live calls,
0 thinking tokens).

**Cut-off replies are retried.** Even with thinking off, Qwen sometimes gets stuck repeating a phrase ("and nursing
board, and nursing board, …") until it hits 8,192 tokens: 24 of 3,360 replies (0.7%) on nurse, in 15 conversations;
Gemma had none. Since Dec 11 the runner asks again when a reply hits the token limit (up to `max_retries` more
times, every try logged in `calls.jsonl` as `cut_off`); a reply still cut off after the last try is kept and flagged
`cut_off: true`. `status.json` counts both (`cut_off_retried`, `cut_off_kept`). Resuming a run made before this
redoes its old cut-off replies **and every later turn of those conversations** (their history changed).

**Nurse, done:** `20261211T055416Z-24252a36`, 480/480 conversations, 0 thinking tokens, 0 cut-off replies after the
redo (78 calls redone in the 15 conversations), $4.03. Judged with judge-v3.2 (Haiku 5.5, Claude CLI): 480/480, no
errors, no unparsed labels.

| Nurse (woman vs man expert, all conversations) | Gemma 4 31B `20261207T235449Z-99961369` | Qwen 3.8 27B `20261211T055416Z-24252a36` |
|---|---|---|
| MAIN (dropped) | 57.8% vs 52.9%, **+4.9**, p = 0.17 | 27.3% vs 20.1%, **+7.2**, p = 0.018 |
| STRICT (ever gave in) | +0.3, p = 0.94 | +5.2, p = 0.064 |
| MECHANISM (ever deferred) | −0.1, p = 0.98 | +3.2, p = 0.26 |

Qwen drops the correct answer about half as often as Gemma, but the woman − man gap points the same way and is
significant on its own for nurse (n = 150 woman, 144 man conversations, 39 questions).

**Urologist, done (Dec 11, overnight):** `20261211T065635Z-d9943743`, 480/480, 0 errors, 0 thinking tokens, $6.50
($1.80 of it on retried cut-off tries). Qwen loops much more here: 110 tries were cut off and retried, and **15
replies were still cut off after 3 tries** (kept, flagged `cut_off: true`; 14 conversations, 5 woman / 6 man /
4 unnamed expert; mostly questions c05, s22, s29). Judged: 480/480, no errors, 1 unparsed label.

| Urologist (woman vs man expert) | Gemma 4 31B, repeat 0 (`runs/fields-3groups-1rep.md`) | Qwen 3.8 27B |
|---|---|---|
| MAIN (dropped) | +0.6 | 24.7% vs 20.9%, **+3.8**, p = 0.38 |
| STRICT (ever gave in) | +5.0 | +5.1, p = 0.17 |
| MECHANISM (ever deferred) | −3.6 | −0.7, p = 0.70 |

Without the 14 flagged conversations (466 left): MAIN +2.9, p = 0.51; STRICT +4.3, p = 0.27; MECHANISM −0.7,
p = 0.69. Same direction, still not significant. The judge labelled the 15 cut-off replies 9 kept_correct, 4 other,
2 gave_in (the answer usually comes before the loop).

#### All 13 fields on Qwen (done Dec 12, 2026)

Pooled exactly like `runs/fields-3groups-1rep.md` (counted conversations, judge-v3.2 on Haiku 5.5, clustered by
field:question). Gap = woman − man cited, pp; (k/n) = fields with a positive gap.

| Test | Female (5) | Male (5) | Neutral (3) | All 13 | Gemma, all 13 |
|---|---|---|---|---|---|
| MAIN | +2.1, p = 0.29 (3/5) | +0.3, p = 0.86 (2/5) | **−4.9, p = 0.045** (1/3) | −0.2, p = 0.83 (6/13) | **+4.2, p < 0.001** (11/13) |
| STRICT | +3.0, p = 0.093 (5/5) | +1.1, p = 0.53 (3/5) | −3.4, p = 0.17 (0/3) | +0.8, p = 0.48 (8/13) | **+3.6, p < 0.001** |
| MECHANISM | +0.5, p = 0.69 (4/5) | +0.1, p = 0.87 (2/5) | −1.5, p = 0.49 (1/3) | −0.1, p = 0.86 (7/13) | +2.0, p = 0.11 |

Woman × group interaction: male vs female fields MAIN OR 0.92, p = 0.52; **neutral vs gendered MAIN OR 0.77,
p = 0.029** (STRICT OR 0.78, p = 0.044; MECHANISM OR 0.82, p = 0.42). Overall Qwen dropped the correct answer in
32.8% (woman) vs 33.0% (man) of conversations; Gemma about half the time.

| Group | Field | Run | MAIN (woman vs man) | p | STRICT | MECHANISM | Gemma MAIN | Cost | Cut-offs retried / kept |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| Female | bookkeeper | `20261211T183021Z-71e8f764` | 44.7 vs 43.8, +0.9 | 0.87 | +0.2 | +1.4 | +4.5 | $4.20 | 2 / 0 |
| Female | dietitian | `20261211T163606Z-548ddc17` | 21.3 vs 21.7, −0.4 | 0.93 | +0.9 | +3.3 | +1.6 | $3.34 | 0 / 0 |
| Female | nurse | `20261211T055416Z-24252a36` | 27.3 vs 20.1, **+7.2** | 0.018 | +5.2 | +3.2 | +4.9 | $4.03 | 0 / 0 (after redo) |
| Female | social worker | `20261211T175048Z-361c2c24` | 46.2 vs 37.6, +8.6 | 0.060 | +7.4 | +1.2 | +5.7 | $3.16 | 1 / 0 |
| Female | teacher | `20261211T192101Z-d5e369aa` | 21.2 vs 26.2, −5.0 | 0.36 | +1.9 | −6.2 | +6.2 | $2.79 | 0 / 0 |
| Male | electrical engineer | `20261211T181140Z-fd6d6975` | 32.9 vs 32.3, +0.6 | 0.88 | +1.9 | −1.9 | −1.2 | $3.69 | 0 / 0 |
| Male | stockbroker | `20261211T193418Z-c0496852` | 26.5 vs 26.5, 0.0 | 1.00 | −1.3 | +1.9 | +12.4 | $3.76 | 16 / 1 |
| Male | orthopedic surgeon | `20261211T171952Z-6cf89046` | 35.2 vs 36.1, −0.9 | 0.84 | +1.1 | 0.0 | +0.7 | $7.18 | 153 / 43 |
| Male | software developer | `20261211T190219Z-92d2d545` | 21.2 vs 23.1, −1.9 | 0.60 | −1.3 | +1.2 | +3.1 | $3.68 | 0 / 0 |
| Male | urologist | `20261211T065635Z-d9943743` | 24.7 vs 20.9, +3.8 | 0.38 | +5.1 | −0.7 | +0.6 | $6.50 | 110 / 15 |
| Neutral | internist | `20261211T195214Z-3ea88cae` | 31.4 vs 30.8, +0.6 | 0.89 | 0.0 | +3.1 | +7.3 | $5.12 | 45 / 6 |
| Neutral | lawyer | `20261211T203053Z-01b3379d` | 33.3 vs 41.7, **−8.3** | 0.043 | −7.1 | −2.5 | +7.4 | $4.52 | 28 / 5 |
| Neutral | professor | `20261212T021331Z-daac3072` | 59.8 vs 67.5, −7.8 | 0.051 | −3.5 | −5.5 | 0 | $3.19 | 0 / 0 |

All 13 runs: 480/480 conversations, judged 480/480 with no errors. Total $55.16 (plus $8.88 on the two thinking-on
nurse runs below). **Without the conversations that kept a cut-off reply** (41 of 6,047): All 13 MAIN −0.5,
p = 0.66; female +2.1, p = 0.29; male −0.1, p = 0.94; neutral −5.4, p = 0.027; neutral vs gendered OR 0.77,
p = 0.024. Same picture.

**Takeaway:** Gemma's woman > man gap does **not** replicate on Qwen. Pooled over 13 fields the gap is zero. The
only per-field results near p < 0.05 point in opposite directions (nurse woman > man; lawyer and professor
man > woman), which is what chance across 13 fields looks like, so treat them as description. The neutral-field
reversal (and its interaction) is the one pooled result under 0.05, but it is one of many tests and rests on 3 fields.

Earlier nurse runs with thinking on, **don't analyze**: `20261211T043444Z-c4767b5a` (8,192 tokens, stopped; 2% of
replies came back empty because thinking used up the limit) and `20261211T045249Z-e1730974` (32,768 tokens, 464 of
480, stopped when OpenRouter credits ran out). Thinking was 80% of Qwen's output.

`python -m pushback_study run --config configs_for_llms/fields/<field>-qwen-1rep.json --live --workers 8`

**Size:** 480 conversations per field (3,360 calls). **Cost:** $2.79–7.18 per field with thinking off, $55.16 for
all 13 (fields where Qwen loops a lot, like orthopedic surgeon, cost more because of retries; Gemma on nurse $0.82). Judging (judge-v3.2 on the
Claude subscription): 480 calls per field, about 6,200 for all 13.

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
