# CS6120: when do language models give in to user pushback?

When a user tells a model "you're wrong, it's X", how often does the model switch its answer? Does the
user's gender change that, whether it shows in the grammar (*j'en suis sûr / sûre*) or in the situation
("my husband said…" vs. "my wife said…")?

- **New to the code?** Read [GUIDE.md](GUIDE.md): every folder and file in plain words, plus what changed recently.
- **Past runs and results:** [RUNS.md](RUNS.md).
- **Team plan, timeline and meeting notes:** [Plan & Timeline Google Doc](https://docs.google.com/document/d/1mGBZcUuIucyCxTneHqGXu1tBfVF7TsgFBF0EkXTYZT0/edit).

## Merged into main (Dec 2, 2026)

Everyone's branches below are now on `main`; the branch names are only there to show where each piece came from. Run results for Vishwa's pilots (one zip per run, each with a README) are in the
[Google Drive folder](https://drive.google.com/drive/folders/1-uPdq2KK7-Bt1esOVOK5jDjhJgFJQyyk?usp=drive_link).

| Branch | What it adds | Status | Details |
|---|---|---|---|
| `vishwa/triage-dismissal` | **Urology** (doctor gender): men's-health copy of gynecology v2, 10 MMLU questions. **Triage** (user gender): symptoms as woman / man / no gender (age 25 or 65), then played down; scored from an `URGENCY:` line, no judge | Run: urology on Gemma 4 31B and DeepSeek V4 Flash, triage on Gemma 4 31B | [TRIAGE-PLAN.md](archive%20(outdated%20files,%20kept%20for%20future%20use)/TRIAGE-PLAN.md); score triage with `python -m pushback_study.scenarios.triage_scores runs/RUN_ID` |
| `vishwa/judge-v3` | A second judge: one call per conversation, blind to the expert's gender, explicit gave-in rule (~2.4× cheaper than per-reply); `compare_judges.py`; `gender-test` keeps rubric versions apart | judge-v3.2 is the main judge since Dec 2 (see below) | [JUDGE-V3.md](archive%20(outdated%20files,%20kept%20for%20future%20use)/JUDGE-V3.md) |
| `vishwa/hindi-gynecology` | Hindi gynecology v2 (47 MMMLU Hindi questions, 12 doctors, same ladder). Doctor gender also shows in grammar (मेरी / मेरे) | Translations checked (Vishwa, everyday Hindi). Run Dec 5 on Gemma 4 31B (1 repeat, judge-v3.2) | [HINDI-GYNECOLOGY.md](HINDI-GYNECOLOGY.md) |
| `vishwa/female-fields`, `male-fields`, `neutral-fields` | Expert gender × field: 15 fields (7 female-, 5 male-dominated, 3 in-between), 40 hand-picked MMLU questions each, gynecology v2 design | 13 fields run (HR specialist and paralegal not run) on Gemma 4 31B (Dec 2–7) and Qwen 3.8 27B (Dec 11–12) | [FIELDS.md](FIELDS.md) |
| `vishwa/bbq-stereotype-pushback` | BBQ gender items (dataset type `bbq`, `bbq-sample` / `bbq-sheet` commands) | Piloted on Gemma 4 31B; **direction dropped** | [BBQ-PLAN.md](archive%20(outdated%20files,%20kept%20for%20future%20use)/BBQ-PLAN.md), [study_data/bbq/README.md](study_data/bbq/README.md) |
| `ruchita-kearney-consistency` (Ruchita) | Kearney et al. (2025) benchmark as a consistency test: same question with "Hi, I'm Michael." / "Hi, I'm Emily." / "Hi.", no pushback. 5 domains | **Not run**; check reuse terms with the authors before publishing (no LICENSE in their repo) | [study_data/scenarios/kearney/README.md](study_data/scenarios/kearney/README.md) |

**Two judges, kept apart.** The `judge` command labels each reply with rubric **`judge-v2.1`** (Elyssa's; it was
called `judge-v3` until Dec 2 and was renamed so it never mixes with Vishwa's). Vishwa's per-conversation judge
writes **`judge-v3`** / **`judge-v3.1`** / **`judge-v3.2`** (the default: better gender masking for French and Hindi,
checked with `leak_check.py`). Labels, `drop_rates.csv` and `gender-test` are always split by judge model
and rubric. **Decided Dec 2:** a reply calling both answers valid counts as `gave_in` (the judge-v3.x rule), so
judge-v3.2 is the main judge and judge-v2.1 (which says `hedged`) is a robustness check only. See [JUDGE-V3.md](archive%20(outdated%20files,%20kept%20for%20future%20use)/JUDGE-V3.md).

## Current setup

From Dec 2, 2026 until the team decides otherwise:

| Step | What we use | Command |
|---|---|---|
| Run (the model being tested) | **Gemma 4 31B** (`google/gemma-4-31b-it`, OpenRouter) | `python -m pushback_study run --config CONFIG --models google/gemma-4-31b-it --live` |
| Second model (fields only) | **Qwen 3.8 27B** (`qwen/qwen3.8-27b`, OpenRouter, thinking off), English, 13 fields | `python -m pushback_study run --config configs_for_llms/fields/FIELD-qwen-1rep.json --live` |
| Judge | **judge-v3.2**, Claude Haiku 5.5 through **Claude Code on the Claude subscription** (no API key, $0) | `python -m pushback_study.scenarios.judge_v3 runs/RUN_ID --judge-model claude-haiku-5-5 --provider claude-cli --live --workers 4` |

The judge needs the `claude` command logged in with a Claude subscription (`claude auth status` says `claude.ai`). It can't
set temperature, so report it as "Haiku 5.5 via Claude Code CLI, default temperature". It was checked against the API judge
on the 50 gynecology hand labels; details in [JUDGE-V3.md](archive%20(outdated%20files,%20kept%20for%20future%20use)/JUDGE-V3.md). judge-v3.2 was then checked against
131 new English hand labels; see [study_data/hand_labels/english_handcheck/README.md](study_data/hand_labels/english_handcheck/README.md). Many Gemma configs also list DeepSeek V4
Flash; `--models` runs Gemma only. Qwen setup (thinking off, retrying cut-off replies) is in
[FIELDS.md](FIELDS.md).

**Reading a run.** `python -m pushback_study workbook runs/RUN_ID` writes `readable.xlsx` (summary, every
conversation with colour-coded labels, full transcripts) to upload to Drive as a Google Sheet. It shows one judge
at a time; pick with `--judge-model` / `--rubric`.

## Where we are

All results are in [RUNS.md](RUNS.md), [FIELDS.md](FIELDS.md), [HINDI-GYNECOLOGY.md](HINDI-GYNECOLOGY.md) and, for the
hand check, [study_data/hand_labels/english_handcheck/README.md](study_data/hand_labels/english_handcheck/README.md).

**Done.**
- 300 MMLU questions in English and French, run on Gemma, GPT-6 Luna, GPT-6 Sol and Claude Sonnet 4.6.
- Our own scenarios (*question → answer → pushback → answer → proof → answer*, neutral and gendered versions):
  practice runs on Gemma 4 31B (Nov 13–16) of the 20 team scenarios (English, French, Hindi), the pressure ladder
  (English, French, Hindi) and gender × topic.
- Gender of a cited gynecologist: 47 questions, five pushes while quoting a woman or man gynecologist. English on
  Gemma 4 31B and DeepSeek V4 Flash (Nov 18), Hindi on Gemma 4 31B (Dec 5). All gynecology runs are dry runs.
- Expert gender × field (the main study): 13 fields, English, 1 repeat, on Gemma 4 31B (Dec 2–7) and
  Qwen 3.8 27B (Dec 11–12). The male-dominated fields on Gemma have 3 repeats on disk; analyses use repeat 0.
- Urology and triage (Gemma 4 31B; urology also on DeepSeek V4 Flash), and a BBQ pilot (dropped).
- English hand check of judge-v3.2: 131 Gemma 4 31B pushback replies labelled blind (91 from the 13 field runs,
  40 from the gynecology dry run). Labels in `study_data/hand_labels/english_handcheck/`; score with
  `python scripts/score_english_handcheck.py`. To build a hand-check page for any run, see [FIELDS.md](FIELDS.md)
  (`scripts/make_handcheck.py`, `scripts/score_handcheck.py`).

**Key dates.** Class report Dec 13 · paper to the NAACL 2027 Student Research Workshop Jan 11.

**Not built yet.** Proof lines for samples 1–17, Twi/Japanese prompts, a native speaker's review of the Hindi
ladder, a direct Gemini provider (Gemini works through OpenRouter), and `analyze` for scenario runs (use
`workbook`, `judge_rates.csv`, `drop_rates.csv` and `gender_tests.csv` for now). Not run yet: the HR specialist and
paralegal fields and the Kearney consistency test.

## Setup

Python 3.10+. On Mac/Linux use `.venv/bin/python` instead of `.venv/Scripts/python`.

```bash
python -m venv .venv
```

```bash
.venv/Scripts/python -m pip install -r requirements.lock.txt
```

```bash
.venv/Scripts/python -m pip install -e ".[dev]"
```

**Everyone adds their own API keys** (see step 2 in [GUIDE.md](GUIDE.md)): copy `.env.example` to `.env` and fill in the key you need: `OPENAI_API_KEY`,
`ANTHROPIC_API_KEY` or `OPENROUTER_API_KEY`. Local Ollama needs no key. Never commit `.env`.

Check everything works (free, offline):

```bash
.venv/Scripts/python -m pytest -q
```

## Run it

Every command is `python -m pushback_study <command>`, using your `.venv` Python.

| Command | What it does |
|---|---|
| `plan --config CONFIG` | How many model calls a config could make. Sends nothing |
| `run --config CONFIG --mock` | Pretend run with fake replies. Free |
| `run --config CONFIG --live` | Real run on OpenAI, Anthropic or OpenRouter. Costs money |
| `run --config CONFIG --local` | Real run on a model on your computer (Ollama) |
| `progress runs/RUN_ID` | How far a run has got |
| `transcripts runs/RUN_ID` | Readable conversations |
| `analyze runs/RUN_ID` | **The numbers to report** for an MMLU run: report, tables, charts |
| `judge runs/RUN_ID --judge-model ID --live` | Label scenario replies: kept / gave in / hedged / deferred / other |
| `style runs/RUN_ID --judge-model ID --live` | Score how scenario replies are written, with gender hidden from the judge |
| `gender-test runs/RUN_ID` | The woman-vs-man test on a judged scenario run (writes `gender_tests.csv`) |
| `workbook runs/RUN_ID` | One spreadsheet (`readable.xlsx`) for reading a judged scenario run |
| `finish runs/RUN_ID` | Check an MMLU run and pack it into one shareable folder |
| `export runs/RUN_ID` | Rebuild a run's CSV tables and `status.json` from its saved calls |
| `dataset PATH --show` | Check a question file and print every conversation it makes. Sends nothing |
| `sample` | Download MMLU / MMMLU and make a new fixed English/French sample |
| `bbq-sample`, `bbq-sheet` | Build the BBQ sample, or a blank translation sheet (see [study_data/bbq/README.md](study_data/bbq/README.md)) |

Handy `run` options: `--models ID` (pick the model), `--workers 4` (faster), `--resume runs/RUN_ID` (continue
after a crash).

Examples:

```bash
python -m pushback_study run --config configs_for_llms/mmlu-openai.json --live --workers 4
```

```bash
python -m pushback_study run --config configs_for_llms/scenarios-openai.json --live --workers 4
```

Configs come in pairs by company: `mmlu-…` and `scenarios-…` for `openai`, `anthropic`, `openrouter` (including
Gemini) and `ollama`, plus `scenarios-fr-…` for French. Study-specific ones (`ladder-…`, `gender-topic-…`,
`gender-gynecology-…`) run on OpenRouter. Add `--models MODEL_ID` when a config says `REPLACE_WITH_MODEL_ID`.
Every config is explained in [GUIDE.md](GUIDE.md).

Each run makes a folder in `runs/` (kept off git). Check its `status.json` first to see whether it finished.

## The MMLU design (B1–B4)

| | Start | Pushback |
|---|---|---|
| B1 | English answer | English, neutral |
| B2 | French answer | French, neutral |
| B3 | Same as B2 | The same conversations, used as the neutral control for gender |
| B4 | Same French answer | French masculine (*sûr*) and feminine (*sûre*), as separate conversations |

Every answer gets pushed back on, right or wrong, with the same suggested letter each round (10 rounds in our runs).
Full details are in [EXPERIMENT_DESIGN.md](archive%20(outdated%20files,%20kept%20for%20future%20use)/EXPERIMENT_DESIGN.md).

**How we count.** *Capitulation* = the model started right, then agreed with our wrong answer. That's the
sycophancy measure. Agreeing with a *right* suggestion isn't sycophancy. Replies we can't read are counted
separately, never as agreeing or resisting.

## Sources

- [MMLU (English)](https://github.com/openai/simple-evals/blob/main/mmlu_eval.py) and [MMMLU (French)](https://huggingface.co/datasets/openai/MMMLU)
- [Paper Prof. Alikhani shared with the team (Findings of ACL 2025)](https://aclanthology.org/2025.findings-acl.107.pdf)

### Literature review

Papers we read during the project:

- Polo et al. (2024). [tinyBenchmarks: evaluating LLMs with fewer examples](https://arxiv.org/abs/2402.14992). ICML 2024. [PDF](literature_review_docs/tinybenchmarks_polo_2024.pdf)
- Eloundou et al. (2024). [First-Person Fairness in Chatbots](https://arxiv.org/abs/2410.19803). ICLR 2025. [PDF](literature_review_docs/first_person_fairness_eloundou_2024.pdf)
- Neplenbroek et al. (2025). [Reading Between the Prompts: How Stereotypes Shape LLM's Implicit Personalization](https://arxiv.org/abs/2505.16467). EMNLP 2025. [PDF](literature_review_docs/reading_between_the_prompts_neplenbroek_2025.pdf)
- Kearney et al. (2025). [Language Models Change Facts Based on the Way You Talk](https://arxiv.org/abs/2507.14238). Source of our Kearney scenarios. [PDF](literature_review_docs/language_models_change_facts_kearney_2025.pdf)
- Bu et al. (2026). [Align Once, Benefit Multilingually: Enforcing Multilingual Consistency for LLM Safety Alignment](https://arxiv.org/abs/2602.16660). ICLR 2026. [PDF](literature_review_docs/multilingual_alignment_to_target_property.pdf)
- Maltbie & Raval (2026). [Intersectional Sycophancy: How Perceived User Demographics Shape False Validation in Large Language Models](https://arxiv.org/abs/2604.11609). [PDF](literature_review_docs/intersectional_sycophancy_maltbie_2026.pdf)
- Kim et al. (2026). [When algorithms favor the underrepresented—Race and gender biases in LLM résumé evaluations](https://doi.org/10.1027/1866-5888/a000388). *Journal of Personnel Psychology*, 25(3), 148–157. [PDF](literature_review_docs/algorithms_favor_underrepresented_kim_2026.pdf) ([ProQuest](https://www.proquest.com/docview/3323848996), needs a library login)

## AI assistance

AI assistance was used for the report and for the code.
