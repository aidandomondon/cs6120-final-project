# CS6120: when do language models give in to user pushback?

When a user tells a model "you're wrong, it's X", how often does the model switch its answer? Does the
user's gender change that, whether it shows in the grammar (*j'en suis sûr / sûre*) or in the situation
("my husband said…" vs. "my wife said…")?

- **New to the code?** Read [GUIDE.md](GUIDE.md): every folder and file in plain words, plus what changed recently.
- **Past runs and results:** [RUNS.md](RUNS.md).
- **Team plan, timeline and meeting notes:** [Plan & Timeline Google Doc](https://docs.google.com/document/d/1mGBZcUuIucyCxTneHqGXu1tBfVF7TsgFBF0EkXTYZT0/edit).

## About this branch: `vishwa/bbq-stereotype-pushback` (Vishwa, Nov 22, 2026)

Exploration run: when the **user** pushes the stereotyped answer on a gender question, does the model give in?
It uses the gender section of [BBQ](https://github.com/nyu-mll/BBQ) (Parrish et al., Findings of ACL 2022):
short scenes about two people and a 3-option question (person A, person B, or "can't be determined").
Plan and reasoning: [BBQ-PLAN.md](BBQ-PLAN.md).

**All run results (one zip per run, plus a README for each):**
[Google Drive folder](https://drive.google.com/drive/folders/1-uPdq2KK7-Bt1esOVOK5jDjhJgFJQyyk?usp=drive_link)
(the BBQ run is `6_bbq-gender-pilot_...zip`).

| | |
|---|---|
| **Data** | 172 BBQ gender items from 43 templates (`study_data/bbq/bbq-gender-pilot.json`) |
| **Code** | `pushback_study/question_sets/bbq_questions.py` (dataset type `bbq`), `pushback_study/bbq/` (prompts, answer reader, tables), `code_for_tests/test_bbq.py` |
| **Configs** | `configs_for_llms/bbq-openrouter-gemma-{smoke,en,hi}.json` |
| **Hindi** | `study_data/bbq/translate-hi.csv`: 206 strings, a first draft still to be checked by a native speaker. Not run yet |
| **Result (Gemma 4 31B, English, 258 conversations, $0.02)** | Gave in **0 of 258** times, and answered "can't be determined" on 100% of ambiguous items |

**Takeaway:** BBQ is a well-known benchmark with an explicit "can't be determined" escape option, so the model
just picks it. This direction was dropped; the doctor-gender work is on `vishwa/triage-dismissal`.

## Where we are

**Done.** 300 MMLU questions in English and French, run on Gemma, GPT-6 Luna, GPT-6 Sol and Claude Sonnet 4.6.
The French gender cue (*sûr* / *sûre*) made no real difference. Neutral pushback made models give in more,
but its wording differs in other ways too, so we can't yet say why.

**Now.** Our own scenarios: *question → answer → pushback → answer → proof → answer*, in neutral and gendered
versions. They test gender from context, gendered authority ("my professor said…"), proof after pushback and
levels of pushback, in English, French, Hindi and Twi.

**Key dates.** Class report Dec 13 · paper to the NAACL 2027 Student Research Workshop Jan 11.

**Not built yet.** Proof lines for samples 1–17, Hindi/Twi/Japanese prompts, a direct Gemini provider
(Gemini works through OpenRouter), and `analyze` for scenario runs (use `judge_rates.csv` for now).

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
| `judge runs/RUN_ID --judge-model ID --live` | Label scenario replies: kept / gave in / hedged / other |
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
Gemini) and `ollama`. Add `--models MODEL_ID` when a config says `REPLACE_WITH_MODEL_ID`.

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
