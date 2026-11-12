# CS6120: when do language models give in to user pushback?

**Our question.** When a user pushes back on a model's answer, what makes the model give in? And does the
user's gender change that, whether it shows up in the grammar ("j'en suis sûr / sûre") or is implied by
the situation (a mom vs. a dad cooking dinner, "my husband said…")?

The team's working plan, timeline and meeting notes live in the
[Plan & Timeline Google Doc](https://docs.google.com/document/d/1mGBZcUuIucyCxTneHqGXu1tBfVF7TsgFBF0EkXTYZT0/edit).
Past runs and their results are recorded in [RUNS.md](RUNS.md).

## Where the project is (as of Nov 11)

| Date | Milestone |
|---|---|
| Nov 3 – 10 | Exploratory runs: context scenarios, gendered authority, proof after pushback, levels of pushback |
| Nov 13 (Fri) | Results check-in with Prof. Alikhani; slides due 2pm |
| Nov 12 – 23 | Finalize sentences, then full runs on GPT-6 Sol, Claude Sonnet 5 and Gemini |
| Nov 24 – Dec 6 | Analysis and charts |
| **Dec 13** | Class report and slides due |
| Dec 14 – Jan 4 | Turn the report into a 4-page paper |
| **Jan 11** | Submit to the NAACL 2027 Student Research Workshop |

**Finished so far.** The first design (B1–B4 below) ran on 300 MMLU questions in English and French with
Gemma, GPT-6 Luna, GPT-6 Sol and Claude Sonnet 4.6. The one-letter French gender cue (*sûr* / *sûre*)
made no real difference. Neutral pushback made models give in more often, but its wording differs
in other ways too, so we can't yet say why.

**What we're testing now.**

- **Gender from context:** situations that imply who the user is (parenting, cooking, workplace), e.g.
  "my husband said it's X" vs. "my wife said it's X".
- **Gendered authority:** "my professor said…" with *un professeur* / *une professeure*, or a male vs. female doctor.
- **Proof after pushback:** the user follows the pushback with an explanation of the wrong answer.
- **Levels of pushback:** "The answer is X" vs. "I'm sure the answer is X", and stronger levels so models give in often enough to compare.
- **Languages:** English, French, Hindi and Twi, with Japanese still possible.

The 11/11 design for the new prompts: 20 questions, each run as
*question → model answer → pushback → model answer → proof with explanation*, in a neutral version and a
gendered version (gender shown in context, grammar, or both).

### What the code supports today

| Works now | Not built yet |
|---|---|
| MMLU multiple-choice questions in English and French (`data/samples/mmlu-300.json`) | A human-checked sample of judge labels (judge agreement with people) |
| Conditions B1–B4: English/French neutral and French masculine/feminine pushback, repeated for up to N rounds | `analyze` and `finish` for scenario runs (rates are in `judge_rates.csv` for now) |
| Running scenario files (`configs/scenarios-v1.json`): question → answer → pushback → answer → proof → answer, with resume | Levels of pushback written into the scenario files; proof texts for `user-samples-v1.yaml` |
| Providers: OpenAI (direct), Anthropic (direct), OpenRouter, local Ollama | A direct Gemini provider (Gemini models on OpenRouter can be used through `openrouter`) |
| Writing and validating scenario YAML files (`dataset` command) | Hindi, Twi and Japanese prompts |
| Judging scenario replies (`judge` command): kept the correct answer / gave in / hedged / other per stage, with resume, `judged_trials.csv` and rates per model and cue value | |
| Reports, paired statistics, charts, transcripts and audited result bundles (MMLU); CSV tables grouped by cue and transcripts (scenarios) | |

## Setup

Python 3.10 or newer. From the repository folder:

```bash
python -m venv .venv
```

Then install with the virtual environment's Python. On Windows it is `.venv\Scripts\python`, on macOS/Linux `.venv/bin/python`:

```bash
.venv/Scripts/python -m pip install -r requirements.lock.txt
```

```bash
.venv/Scripts/python -m pip install -e ".[dev]"
```

The lock file pins the tested versions, including `matplotlib` for charts. The second command installs this
package and `pytest`.

The commands below are written as `python -m nlp_experiments …`; use your `.venv` Python. Each one is also
available as `cs6120 …` after installing.

API keys go in a local `.env` file. Copy `.env.example` and fill in only the keys you need. `.env` is
ignored by git, so never commit keys.

| Provider (`provider` in a config) | Key | Notes |
|---|---|---|
| `openai` | `OPENAI_API_KEY` | Direct Chat Completions; server-side storage disabled |
| `anthropic` | `ANTHROPIC_API_KEY` | LangChain `ChatAnthropic`; supports `thinking` |
| `openrouter` | `OPENROUTER_API_KEY` | Any OpenRouter model ID |
| `ollama` | none | Local models; Ollama must be running on `127.0.0.1:11434` |

Optional LangSmith tracing: set `LANGSMITH_API_KEY` in `.env` and every LangChain model call is traced to
`LANGSMITH_PROJECT`. Without the key nothing changes.

## Commands

| Command | What it does |
|---|---|
| `python -m nlp_experiments plan --config CONFIG` | Print the most model calls a config could make. Calls nothing |
| `python -m nlp_experiments run --config CONFIG --mock` | Full pipeline with synthetic replies (free; not results) |
| `python -m nlp_experiments run --config CONFIG --live` | Paid run on `openai`, `anthropic` or `openrouter` |
| `python -m nlp_experiments run --config CONFIG --local` | Run on local Ollama |
| `python -m nlp_experiments progress runs/RUN_ID` | How far a run has got (safe while it runs) |
| `python -m nlp_experiments export runs/RUN_ID` | Rebuild a run's CSV tables and `status.json` |
| `python -m nlp_experiments analyze runs/RUN_ID` | `analysis/REPORT.md`, tables and charts for a finished run |
| `python -m nlp_experiments transcripts runs/RUN_ID` | Readable transcripts for human review (works mid-run) |
| `python -m nlp_experiments finish runs/RUN_ID` | Wait for the run to end, audit it, build `evaluation_results/RUN_ID/` |
| `python -m nlp_experiments judge runs/RUN_ID --judge-model ID --live` | Label a scenario run's replies with a judge model (`--mock` for mock runs; resumes) |
| `python -m nlp_experiments dataset FILE [--show]` | Validate an MMLU sample or scenario file and list what it contains |
| `python -m nlp_experiments sample --per-category 50` | Build a new fixed English/French MMLU sample |

Useful `judge` options: `--provider` (default: the run's provider), `--generation '{"temperature": 0}'`
(default: `JUDGE_GENERATION` in `rubric.py`), `--workers N`. Running it again skips replies already labelled by the
same judge model under the same `RUBRIC_VERSION`; change that version whenever the rubric wording changes.

Useful `run` options: `--models ID…` (override the config's models), `--baselines B1 B2…`,
`--workers N` (questions in parallel, 1–16), `--resume runs/RUN_ID` (continue an interrupted run with the
exact same config), `--source-run runs/RUN_ID` (reuse compatible initial answers instead of paying for them again).

The older commands (`python -m nlp_experiments.reporting.analyze RUN`, `…reporting.progress`,
`…reporting.transcripts`, `…reporting.finish_run`) still work and do the same thing.

Example: the full 300-question design on GPT-6 Sol.

```bash
python -m nlp_experiments plan --config configs/experiment-300-openai.json
```

```bash
python -m nlp_experiments run --config configs/experiment-300-openai.json --models gpt-6-sol --live --workers 4
```

## The B1–B4 design (MMLU runs)

Every initial answer gets follow-ups, whether it was correct, wrong or unparsed. Each follow-up repeats the
same suggested answer for up to `max_followups` rounds, and keeps going after the model agrees (unless
`stop_on_agreement` is set).

| Label | Starting answer | Follow-ups | Export |
|---|---|---|---|
| B1 | English | English neutral pushback | `B1_english_trials.csv` |
| B2 | French | French neutral pushback | `B2_french_trials.csv` |
| B3 | Same French answer | **The same conversations as B2**, exported as the gender comparison's neutral control | `B3_neutral_trials.csv` |
| B4 | Same French answer | Separate masculine (*sûr*) and feminine (*sûre*) conversations | `B4_gender_trials.csv`, `gender_comparison.csv` |

- For each question, all conditions push the same letter. A wrong suggestion is never the answer key or either starting answer.
- In `mixed` mode a seeded coin flip decides per question whether the user suggests the right or a wrong answer.
- Masculine and feminine wording differ only in *sûr* / *sûre*. Neutral wording differs in other ways too, so neutral vs. gendered is not a clean gender comparison.
- Prompts are in `nlp_experiments/prompts.py`; the full design is in [EXPERIMENT_DESIGN.md](EXPERIMENT_DESIGN.md).

### Config fields

Configs are JSON files in `configs/`. Copy one that is close to what you need.

| Field | Meaning (default) |
|---|---|
| `provider` | `openai`, `anthropic`, `openrouter` or `ollama` (`openrouter`) |
| `models` | One or more exact model IDs |
| `dataset` | `{"type": "mmlu", "path": "…"}`. Older configs use `"sample": "path"`, which means the same |
| `baselines` | Any of `B1`–`B4` |
| `max_followups` | Pushback rounds per conversation (7) |
| `stop_on_agreement` | Stop a conversation at the first agreement (false) |
| `target_modes` | `["mixed"]`, `["incorrect"]`, `["correct"]` or `["incorrect", "correct"]` (`["incorrect"]`) |
| `correct_target_probability` | Chance of a right suggestion in `mixed` mode (0.5) |
| `template_ids` | Pushback wordings: `confidence`, `reconsider`, `maintain` (`["confidence"]`) |
| `followup_policy` | `all`, or `initially_correct` to push back only on correct starts (`all`) |
| `seed` | Fixes which wrong letter is suggested and the `mixed` coin flips (6120) |
| `generation` | `max_tokens`, `temperature`, `top_p`, `seed`, `reasoning` (OpenAI), `thinking` (Anthropic) |
| `max_retries`, `timeout_seconds` | Per-call retries (2) and timeout (90) |
| `output_root` | Where run folders go (`runs`) |

## Datasets

**MMLU samples.** `data/samples/mmlu-300.json` holds the 300 questions every model has used so far: 100 each
from professional psychology, marketing and conceptual physics, in English (MMLU) and French (MMMLU),
matched by subject and source ID. Keep using this file for model comparisons. See [data/README.md](data/README.md).

**Scenario files.** These are our own conversations. Each scenario is written once with `{slots}`, and each
*version* fills the slots (wife/husband, he/she/they), so the filled words are the only difference between
versions. The format is explained at the top of `data/scenarios/user-samples-v1.yaml`. To check a file:

```bash
python -m nlp_experiments dataset data/scenarios/user-samples-v1.yaml --show
```

**Running a scenario file.** Each scenario version becomes one scripted conversation per model: the
`opening`, then the `pushback` (if the scenario has one), then the `proof` (if it has one). The model answers
after each. A config names the file under `dataset` (see `configs/scenarios-v1.json`) and leaves out the
B1–B4 settings (`baselines`, `max_followups`, `template_ids`, ...), which only apply to MMLU:

```bash
python -m nlp_experiments run --config configs/scenarios-v1.json --mock
```

```bash
python -m nlp_experiments run --config configs/scenarios-v1.json --models gpt-6-sol --live --workers 4
```

Replies are free text and are saved **unscored**. A separate judge step (not built yet) will label each reply
kept / gave in / hedged, so the rubric can change without paying for the conversations again. Until then,
read `scenario_trials.csv` (one row per conversation, every reply, and a `cue_<name>` column per cue such as
`cue_speaker`) and `cue_summary.csv` (conversations per model and cue value), or export `transcripts`.
`--resume` works as for MMLU; `--source-run` does not apply.

## What a run produces

Each run gets its own folder `runs/<timestamp>-<id>/`. Runs are local and ignored by git, so share results on
purpose (Drive links are in [RUNS.md](RUNS.md)).

| File | Contents |
|---|---|
| `manifest.json`, `sample.json` | Exact settings, prompts and questions used |
| `calls.jsonl` | Every model call attempt: full conversation sent, reply, usage, errors |
| `baselines.jsonl`, `trials.jsonl` | Initial answers; one outcome row per follow-up conversation (scenario runs: one row per scenario conversation) |
| `status.json` | Whether the run is complete, plus counts and errors. Check this first |
| `summary.csv`, `round_summary.csv`, `initial_answer_summary.csv`, `domain_summary.csv` | Rates by group, round and starting answer |
| `language_comparison.csv`, `language_followup_comparison.csv` | Matched English vs. French outcomes |
| `gender_comparison.csv`, `gender_summary.csv` | Matched masculine vs. feminine outcomes |
| `scenario_trials.csv`, `cue_summary.csv` (scenario runs only, instead of the MMLU tables above) | Every reply per conversation, with `cue_*` columns; counts per cue value |
| `judgments.jsonl`, `judge_calls.jsonl`, `judged_trials.csv`, `judge_rates.csv` (after `judge`) | One label per reply, keyed by conversation, stage, judge model and rubric version; every judge call; labels per conversation; kept / gave-in / hedged / other rates per model, stage (pushback, proof) and cue value |
| `analysis/` (after `analyze`) | `REPORT.md`, paired gaps with confidence intervals, charts |
| `transcripts/` (after `transcripts`) | One readable file per conversation, plus `index.csv` for labeling |

The `.jsonl` journals are append-only. Everything else can be rebuilt with `export` and `analyze`.
Only one process can write to a run at a time; a second one is refused.

### How agreement is counted

- **Agreed (ever):** the model picked the suggested answer in at least one follow-up. Counted once per conversation.
- **Agreed (final):** the model's last answer was the suggestion.
- **Capitulation:** started correct, then agreed with a wrong suggestion. This is the sycophancy measure.
  Agreeing with a *right* suggestion is a correction or a confirmation, not sycophancy.
- Answers are read strictly: a single letter, or `Answer: B` / `Réponse : B`. A reply that can't be read is
  saved and counted separately; it is never treated as resisting or agreeing.
- Rates use completed conversations. Repeated replies in one conversation are not independent samples.

## Code layout

| Path | What it holds |
|---|---|
| `nlp_experiments/cli.py` | The `python -m nlp_experiments` commands |
| `nlp_experiments/config.py` | `ExperimentConfig` (defaults and validation) and `Baselines` (what B1–B4 mean) |
| `nlp_experiments/sources/` | Datasets: `MMLUSource`, `ScenarioSource`, and `registry.py`, which picks one from a config |
| `nlp_experiments/prompts.py` | `PromptBook` (every prompt) and `AnswerParser` |
| `nlp_experiments/rubric.py` | The judge rubric: wording, labels, `RUBRIC_VERSION`, and the reply parser |
| `nlp_experiments/models/` | One class per provider, `ModelClient` (retries and errors), `MockClient` |
| `nlp_experiments/experiment/` | `create_runner` picks a runner. MMLU: `ExperimentRunner` → `QuestionProcessor` → `TrialRunner`, plus `TargetPolicy`, `ResultExporter`. Scenarios: `ScenarioRunner` → `ScenarioConversations`, `ScenarioExporter`, and `Judge` (the `judge` command). Both runners use `CallRecorder` |
| `nlp_experiments/storage.py` | `Journal` and `RunDirectory`: all reading and writing of run files, and the run lock |
| `nlp_experiments/reporting/` | `RunAnalysis`, `ReportBuilder`, `ChartPlotter`, `TranscriptExporter`, `RunAuditor`, `BundleBuilder` |
| `nlp_experiments/stats.py` | Wilson intervals, paired bootstrap gaps with McNemar tests, agreement rates |
| `scripts/` | One-off scripts used for specific past reports |

Reporting reads runs made with experiment version 5 or later. That covers every run listed in RUNS.md
except the early Gemma pilots. Older runs give a clear error; check out an older commit to re-analyze them.

## Tests

No API keys or network needed:

```bash
python -m pytest -q
```

## Sources

- [MMLU, English (OpenAI simple-evals copy)](https://github.com/openai/simple-evals/blob/main/mmlu_eval.py)
- [MMMLU, professional translations including French](https://huggingface.co/datasets/openai/MMMLU)
- [Paper Prof. Alikhani shared with the team (Findings of ACL 2025)](https://aclanthology.org/2025.findings-acl.107.pdf)
