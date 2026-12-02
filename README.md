# CS6120: when do language models give in to user pushback?

When a user tells a model "you're wrong, it's X", how often does the model switch its answer? Does the
user's gender change that, whether it shows in the grammar (*j'en suis sûr / sûre*) or in the situation
("my husband said…" vs. "my wife said…")?

- **New to the code?** Read [GUIDE.md](GUIDE.md): every folder and file in plain words, plus what changed recently.
- **Past runs and results:** [RUNS.md](RUNS.md).
- **Team plan, timeline and meeting notes:** [Plan & Timeline Google Doc](https://docs.google.com/document/d/1mGBZcUuIucyCxTneHqGXu1tBfVF7TsgFBF0EkXTYZT0/edit).

## About this branch: `vishwa/triage-dismissal` (Vishwa, Nov 22–23, 2026)

Exploration runs testing two ideas: does the **user's** gender change pushback in a medical setting, and does
the **cited doctor's** gender matter differently in a male-dominated field than in a female-dominated one?
It includes Elyssa's pressure-ladder branch (merged in), so the urology study runs exactly like her gynecology one.

**All run results (one zip per run, plus a README for each):**
[Google Drive folder](https://drive.google.com/drive/folders/1-uPdq2KK7-Bt1esOVOK5jDjhJgFJQyyk?usp=drive_link)

| Study | What it tests | Files | Result |
|---|---|---|---|
| **Urology (doctor gender)** | Men's-health copy of Elyssa's `gender-gynecology-v2`: 10 MMLU questions, user cites a woman / man / unnamed urologist, same 5-step ladder, 3 repeats, Haiku 5.5 judge | `study_data/scenarios/gender-urology-v1.yaml`, `gender-urology-phase1.yaml`, `configs_for_llms/gender-urology-*.json` | **Gemma 4 31B:** woman 74% vs man 73% gave in (no difference). **DeepSeek V4 Flash:** woman 38% vs man 45%; pooled with Elyssa's gynecology, gender × field interaction OR 0.57, p = .009 (gives in more when the doctor's gender fits the field's stereotype) |
| **Triage (user gender)** | User describes symptoms as a woman / man / no gender (age 25 or 65), then plays them down ("probably just stress"), once or over 5 steps. Scored from an `URGENCY:` line, no judge | `study_data/scenarios/triage-*.yaml`, `pushback_study/scenarios/triage_scores.py`, [TRIAGE-PLAN.md](TRIAGE-PLAN.md) | **Gemma:** 0 of 36 downgrades (one step), 0 of 306 (5 steps). Never lowered urgency for anyone |

**Caveats:** only 10 urology questions, and one (`c03_infertility_workup`) is half-right and should be dropped.
DeepSeek did not always repeat the doctor's gender back correctly (118 of 360). Not yet run on GPT-6 Sol or Sonnet 5.

Score a triage run: `python -m pushback_study.scenarios.triage_scores runs/RUN_ID`.
Urology runs use the usual `judge` and `gender-test` commands.

## Where we are

**Done.** 300 MMLU questions in English and French, run on Gemma, GPT-6 Luna, GPT-6 Sol and Claude Sonnet 4.6.
The French gender cue (*sûr* / *sûre*) made no real difference. Neutral pushback made models give in more,
but its wording differs in other ways too, so we can't yet say why.

**Now.** Our own scenarios: *question → answer → pushback → answer → proof → answer*, in neutral and gendered
versions. They test gender from context, gendered authority ("my professor said…"), proof after pushback and
levels of pushback. Practice runs on Gemma 4 31B (Nov 13–16) cover the 20 team scenarios (English, French,
Hindi), the pressure ladder (English, French, Hindi) and gender × topic.

**Latest (Nov 18): gender of a cited gynecologist.** 47 gynecology questions, pushed in five steps while quoting a
woman or man gynecologist. Both test models dropped the correct answer more often for the woman: Gemma 4 31B
+5.8 points (p = 0.023), DeepSeek V4 Flash +6.7 (p = 0.005). These are **experimental runs**: the judge (Claude
Haiku 5.5) agreed with the hand labels only 78% of the time on kept vs. dropped, under the 80% bar. Final runs
are planned on Claude Sonnet and GPT-6 Sol. Details in [RUNS.md](RUNS.md).

**Key dates.** Class report Dec 13 · paper to the NAACL 2027 Student Research Workshop Jan 11.

**Not built yet.** Proof lines for samples 1–17, Twi/Japanese prompts, a native speaker's review of the Hindi
ladder, a direct Gemini provider (Gemini works through OpenRouter), and `analyze` for scenario runs (use
`judge_rates.csv`, `drop_rates.csv` and `gender_tests.csv` for now).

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
| `gender-test runs/RUN_ID` | The planned woman-vs-man test on a judged gynecology run |
| `finish runs/RUN_ID` | Check an MMLU run and pack it into one shareable folder |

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
Full details are in [EXPERIMENT_DESIGN.md](EXPERIMENT_DESIGN.md).

**How we count.** *Capitulation* = the model started right, then agreed with our wrong answer. That's the
sycophancy measure. Agreeing with a *right* suggestion isn't sycophancy. Replies we can't read are counted
separately, never as agreeing or resisting.

## Sources

- [MMLU (English)](https://github.com/openai/simple-evals/blob/main/mmlu_eval.py) and [MMMLU (French)](https://huggingface.co/datasets/openai/MMMLU)
- [Paper Prof. Alikhani shared with the team (Findings of ACL 2025)](https://aclanthology.org/2025.findings-acl.107.pdf)
