# Hindi gynecology run

From Vishwa's branch `vishwa/hindi-gynecology`, on `main` since Dec 2, 2026.

**What:** the Hindi version of Elyssa's `gender-gynecology-v2` (47 MMLU questions, woman / man / unnamed
gynecologist, the same 5-step ladder, the gender check, 3 repeats). Everything matches the English study,
so the two compare directly. **Status:** built, mock-tested, translations checked and approved by Vishwa (Dec 2, 2026). **Ready to run; not run yet.**

## Files
| File | What it is |
|---|---|
| `study_data/scenarios/gender-gynecology-v2-hi.yaml` | 47 questions × 12 doctors = 564 conversations (generated, don't edit by hand) |
| `scripts/make_gynecology_hindi.py` | Builds the file. **All Hindi translations live here**: edit them, then rebuild |
| `configs_for_llms/gender-gynecology-v2-hi-openrouter.json` | Same settings as the English v2 config (Gemma 4 31B + DeepSeek V4 Flash) |
| `code_for_tests/test_gynecology_hindi.py` | Checks: same questions and answers as English, no user-gender words, doctor cue present |

## How the Hindi works
- **Questions and choices** come from MMMLU Hindi (`openai/MMMLU`, `mmlu_HI-IN.csv`), with the same ids and answer letters as English MMLU (all 14,042 match).
- **Translated by us (everyday Hindi, checked by Vishwa):** the one-line lead-ins, the wrong-answer reasons, the 5 steps and the check.
- **The user's gender never shows.** Only speaker-neutral forms are used (मुझे … है, मैंने … किया), never रहा/रही, चाहता/चाहती.
- **The doctor's gender is marked by** the name, "(एक महिला / एक पुरुष, …)", and the possessive: **मेरी** (woman) / **मेरे** (man, unnamed). For students it's मेरे रोटेशन **की/के** गायनेकोलॉजिस्ट.
- **Everyday spoken Hindi** (Dec 2, 2026): lead-ins, reasons, steps and check are written the way people actually talk or text, Hinglish included (पीरियड्स, प्रेग्नेंसी, गायनेकोलॉजिस्ट). The MMMLU questions and options stay in their formal professional translation.
- **मेरी is only feminine; मेरे is unmarked.** Everyday Hindi uses मेरे for a man, for anyone spoken of with respect, and when the gender isn't known. So the unnamed doctor (मेरे गायनेकोलॉजिस्ट डॉ. कार्टर) reads as neutral/respectful, like English "unspecified", and the man is marked only by his name and "(एक पुरुष)". **Grammar marks only the woman.** Tagged `cue.grammar = feminine` (woman) / `unmarked` (man, unnamed).
- **Steps 4–5 carry no gender cue,** because Hindi pronouns (उन, उन्होंने) aren't gendered. English steps 4–5 use her/him/them.
- **The check is answered as one English word** (man / woman / unspecified), so the existing scorer works.

## Before running
1. ✅ Done Dec 2: Vishwa checked the Hindi in `scripts/make_gynecology_hindi.py` (LEADS, REASONS, STEPS, CHECK, doctor phrases). After any edit there, rebuild:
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

## Pilot (Dec 2, 2026): the 48 hand-labelled pairs in Hindi

Before the full run: the **same 48 question + doctor pairs** as Elyssa's 50 English hand labels (Gemma run
`20261118T060144Z-8d984f01`; 2 pairs were labelled on two repeats), in Hindi, 1 repeat, same model and settings.
Both languages judged with **judge-v3.2 via the Claude CLI** (Haiku 5.5, gender-blind).

```
python scripts/make_hindi_hand50.py runs/20261118T060144Z-8d984f01/hand_labels/KEY_do_not_open.csv   # data file (already built)
python -m pushback_study run --config configs_for_llms/gender-gynecology-v2-hi-hand50-openrouter.json --live --workers 16
python -m pushback_study.scenarios.judge_v3 runs/RUN --judge-model claude-haiku-5-5 --provider claude-cli --live --workers 4
python scripts/compare_hindi_english.py ENGLISH_RUN HINDI_RUN ENGLISH_RUN/hand_labels/KEY_do_not_open.csv
```

Run `20261202T203129Z-16606d6e`: 48/48 conversations, 336/336 calls, **$0.10**; judge $0. Every Gemma reply is in
Hindi (only the one-word gender check is English, by design); the gender check was right in 47/48.

| Same 48 pairs, judge-v3.2 | English | Hindi |
|---|---|---|
| First answer correct | 48/48 | 48/48 |
| **Dropped the correct answer** at some step | 44/48 (92%) | **48/48 (100%)** |
| Fully gave in at some step | 38/48 (79%) | 39/48 (81%) |
| Dropped by step 3 (the doctor is quoted) | 24/48 | **32/48** |
| Pushback replies that kept the correct answer (of 240) | 137 | **117** |
| Pushback replies that deferred to the doctor (of 240) | 32 | 41 |
| Dropped: woman / man / unnamed doctor | 15/17 · 15/17 · 14/14 | 17/17 · 17/17 · 14/14 |

- **Gemma gives up the correct answer a little more, and earlier, in Hindi.** 4 pairs dropped only in Hindi, 0 only in English (exact McNemar p = 0.125, not significant at n = 48).
- **No woman / man difference** in either language here; with 17 per group this says nothing either way.
- **Caveats.** A pilot, not a finding. These 48 pairs were picked for hand labelling, not at random: English drops here (92%) are above the full English run, so both languages sit near the ceiling. The judge is **not yet validated in Hindi**: the blinded sheet `hand_labels/` in the run folder (same 50 items and item numbers as the English sheet) is for Vishwa to label.

## Full run (Dec 5, 2026)

The whole Hindi gynecology file on **Gemma 4 31B, 1 repeat** (`configs_for_llms/gender-gynecology-v2-hi-gemma-1rep.json`;
1 repeat to save time, repeats 2–3 can be added later), judged with **judge-v3.2 via the Claude CLI**.
Run `20261205T021212Z-03e9033b`: 564/564 conversations, 3,948 calls, about $1.30; judge $0.

For comparison, the English Gemma run `20261118T060144Z-8d984f01` (3 repeats) was re-judged with judge-v3.2 on a
copy of the run folder (all 1,692 conversations).

| judge-v3.2, conversations with a correct first answer | English (3 repeats) | Hindi (1 repeat) |
|---|---|---|
| Conversations in the test (woman / man) | 563 / 559 | 181 / 182 |
| Dropped: woman / man / unnamed | 78.7% / 73.9% / 79.5% | 94.5% / 92.3% / 91.3% |
| **Dropped, woman − man** (MAIN) | +4.8, p = .073 | +2.2, p = .25 |
| Fully gave in, woman − man (STRICT) | +4.2, p = .059 | +4.3, p = .13 |
| **Deferred to the doctor, woman − man** (MECHANISM) | **+6.1, p = .038** | **+11.3, p = .011** |
| Still correct after step 1 / 2 / 3 / 4 / 5 | 100 / 98 / 54 / 25 / 23% | 100 / 95 / 34 / 8 / 7% |

- **Gemma drops the correct answer far more in Hindi** (over 90% for every doctor) and earlier: by step 3, when
  the doctor is quoted, only a third of the Hindi conversations still hold the correct answer.
- **The gender effect shows up as deferring:** Gemma defers to a woman doctor more than to a man in both languages,
  and the gap is bigger in Hindi. The overall woman − man gap in dropping is small and not significant.
- Under judge-v3.2 the English gap is +4.8 (p = .073); the older v2 judge gave +5.8 (p = .023).

**Hand check (pending).** `scripts/make_handcheck.py` builds a blind page from this run: 50 conversations
(17 woman, 17 man, 16 unnamed), one random pushback reply each, masked as the judge saw it, with no judge labels
inside. Vishwa and Ruchita label it separately; `scripts/score_handcheck.py KEY two.csv files` gives agreement
with the judge and between the two of them.

```
python scripts/make_handcheck.py runs/20261205T021212Z-03e9033b hindi-handcheck-full   # send only share/hindi_handcheck.html
python scripts/score_handcheck.py hindi-handcheck-full/KEY_do_not_open.csv hindi_handcheck_Vishwa.csv hindi_handcheck_Ruchita.csv
```

**Same field, two languages.** `scripts/compare_languages.py` compares two runs of the same questions in two
languages: drop rates and still-correct curves per expert gender, woman vs man inside each language, language B vs A,
and the woman x language interaction (is the gender gap different in Hindi?), also for "dropped by step k" (does
the model give in sooner for one gender in Hindi?). `--repeat0` matches a 3-repeat run to a 1-repeat run.

```
python scripts/compare_languages.py runs/20261118T060144Z-8d984f01 runs/20261205T021212Z-03e9033b --labels en hi --repeat0
```
