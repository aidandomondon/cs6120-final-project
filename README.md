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
| `vishwa/triage-dismissal` | **Urology** (doctor gender): men's-health copy of gynecology v2, 10 MMLU questions. **Triage** (user gender): symptoms as woman / man / no gender (age 25 or 65), then played down; scored from an `URGENCY:` line, no judge | Run. Urology: Gemma woman 74% vs man 73% gave in; DeepSeek woman 38% vs man 45%, pooled with gynecology gender × field OR 0.57, p = .009. Triage: Gemma never lowered urgency (0 of 342) | [TRIAGE-PLAN.md](TRIAGE-PLAN.md); score triage with `python -m pushback_study.scenarios.triage_scores runs/RUN_ID` |
| `vishwa/judge-v3` | A second judge: one call per conversation, blind to the expert's gender, explicit gave-in rule (~2.4× cheaper than per-reply); `compare_judges.py`; `gender-test` keeps rubric versions apart | Compared against judge-v2 and the 50 hand labels; not yet the default | [JUDGE-V3.md](JUDGE-V3.md) |
| `vishwa/hindi-gynecology` | Hindi gynecology v2 (47 MMMLU Hindi questions, 12 doctors, same ladder). Doctor gender also shows in grammar (मेरी / मेरे) | Built, translations checked (Vishwa, everyday Hindi); **ready to run, not run yet** | [HINDI-GYNECOLOGY.md](HINDI-GYNECOLOGY.md) |
| `vishwa/female-fields`, `male-fields`, `neutral-fields` | Expert gender × field: 15 fields (7 female-, 5 male-dominated, 3 in-between), 40 hand-picked MMLU questions each, gynecology v2 design | Built and tested, **not run** (~$10 per field) | [FIELDS.md](FIELDS.md) |
| `vishwa/bbq-stereotype-pushback` | BBQ gender items (dataset type `bbq`, `bbq-sample` / `bbq-sheet` commands) | Gemma gave in 0 of 258; **direction dropped** (the model just picks "can't be determined") | [BBQ-PLAN.md](BBQ-PLAN.md), [study_data/bbq/README.md](study_data/bbq/README.md) |
| `ruchita-kearney-consistency` (Ruchita) | Kearney et al. (2025) benchmark as a consistency test: same question with "Hi, I'm Michael." / "Hi, I'm Emily." / "Hi.", no pushback. 5 domains | **Not run**; check reuse terms with the authors before publishing (no LICENSE in their repo) | [study_data/scenarios/kearney/README.md](study_data/scenarios/kearney/README.md) |

**Two judges, kept apart.** The `judge` command labels each reply with rubric **`judge-v2.1`** (Elyssa's; it was
called `judge-v3` until Dec 2 and was renamed so it never mixes with Vishwa's). Vishwa's per-conversation judge
writes **`judge-v3`** / **`judge-v3.1`** / **`judge-v3.2`** (the default: better gender masking for French and Hindi,
checked with `leak_check.py`). Labels, `drop_rates.csv` and `gender-test` are always split by judge model
and rubric. **Decided Dec 2:** a reply calling both answers valid counts as `gave_in` (the judge-v3.x rule), so
judge-v3.2 is the main judge and judge-v2.1 (which says `hedged`) is a robustness check only. See [JUDGE-V3.md](JUDGE-V3.md).

## Current setup

From Dec 2, 2026 until the team decides otherwise:

| Step | What we use | Command |
|---|---|---|
| Run (the model being tested) | **Gemma 4 31B** (`google/gemma-4-31b-it`, OpenRouter) | `python -m pushback_study run --config CONFIG --models google/gemma-4-31b-it --live` |
| Judge | **judge-v3.2**, Claude Haiku 5.5 through **Claude Code on the Claude subscription** (no API key, $0) | `python -m pushback_study.scenarios.judge_v3 runs/RUN_ID --judge-model claude-haiku-5-5 --provider claude-cli --live --workers 4` |

The judge needs the `claude` command logged in with a Claude subscription (`claude auth status` says `claude.ai`). It can't
set temperature, so report it as "Haiku 5.5 via Claude Code CLI, default temperature". On the 50 gynecology hand labels it
matched the API judge (dropped yes/no 86%); details in [JUDGE-V3.md](JUDGE-V3.md). Many configs also list DeepSeek V4
Flash; `--models` runs Gemma only.

**Reading a run.** `python -m pushback_study workbook runs/RUN_ID` writes `readable.xlsx` (summary, every
conversation with colour-coded labels, full transcripts) to upload to Drive as a Google Sheet. It shows one judge
at a time; pick with `--judge-model` / `--rubric`.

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
`workbook`, `judge_rates.csv`, `drop_rates.csv` and `gender_tests.csv` for now). Not run yet: the 15 expert-gender
fields, Hindi gynecology and the Kearney consistency test.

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
