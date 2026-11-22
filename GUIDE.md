# Guide to this repo

**Start here.** This page explains every folder and file in plain words. Click a ▸ line to open it.
Labels: **NEW** = added on Nov 11, 2026 · **CHANGED** = changed on Nov 11, 2026 · *(was …)* = its old name.

## The whole project in one breath

We ask a computer brain (a language model) a question. It answers. Then we say "No, you're wrong, it's X!"
We count how often it changes its answer just because we pushed. We check whether it gives in more when the
person pushing sounds like a man or a woman.

<details>
<summary><b>Renamed on Nov 11–12: old name → new name</b> (for anyone used to the old names)</summary>
<blockquote>

| Old | New |
|---|---|
| `nlp_experiments/` and `python -m nlp_experiments …` | `pushback_study/` and `python -m pushback_study …` |
| `cli.py`, `config.py`, `storage.py`, `stats.py` | `commands.py`, `settings.py`, `run_folder.py`, `result_math.py` |
| `experiment/` | split into `mmlu/`, `scenarios/`, `start_a_run.py`, `save_every_call.py` |
| `prompts.py` | `mmlu/sentences_we_send.py` + `mmlu/read_answer_letter.py` |
| `rubric.py` | `scenarios/judge_instructions.py` |
| `sources/` | `question_sets/` |
| `models/` | `model_connections/` |
| `reporting/` | `reports/` |
| `configs/experiment-300-*.json` | `configs_for_llms/mmlu-*.json` |
| `configs/scenarios-v1.json`, `gender-context-v1.json` | `configs_for_llms/scenarios-openai.json`, `-anthropic`, `-openrouter`, `-ollama` (one per company, all 20 samples) |
| `data/scenarios/user-samples-v1.yaml` | replaced by the updated samples 1–10 in `study_data/scenarios/gender-context-v1.yaml` |
| `docs/` | `archive/sonnet-results/` |
| `configs/`, `data/`, `tests/`, `literature_review/` (Nov 12) | `configs_for_llms/`, `study_data/`, `code_for_tests/`, `literature_review_docs/` |
| Old commands like `python -m nlp_experiments.reporting.analyze RUN` | `python -m pushback_study analyze RUN` |

If you installed the code before this change, run `pip install -e ".[dev]"` again.
</blockquote>
</details>

---

## How to run it

### 1. One-time setup

Open a terminal in this folder, then run these one at a time. On Mac or Linux, use `.venv/bin/python` instead
of `.venv/Scripts/python`.

```bash
python -m venv .venv
```

```bash
.venv/Scripts/python -m pip install -r requirements.lock.txt
```

```bash
.venv/Scripts/python -m pip install -e ".[dev]"
```

### 2. Add your own API keys (everyone does this once)

**Each person uses their own keys.** The code never comes with keys, and we never share them in the repo.
You only need keys for the companies whose models you'll run. Pretend runs (`--mock`) and the tests need none.

1. Make a copy of `.env.example` and name it `.env`, in this same folder.
2. Open `.env` and paste each key after its `=`, with no spaces or quotes:

   | Key | For | Where to get it |
   |---|---|---|
   | `OPENAI_API_KEY` | GPT models (`mmlu-openai.json`) | platform.openai.com → API keys |
   | `ANTHROPIC_API_KEY` | Claude models (`mmlu-anthropic.json`) | console.anthropic.com → API keys |
   | `OPENROUTER_API_KEY` | Any OpenRouter model, including Gemini | openrouter.ai → Keys |
   | `LANGSMITH_API_KEY` | Optional: a log of every call in LangSmith | smith.langchain.com → Settings |

3. Save the file. Local models through Ollama need no key.

`.env` is ignored by git, so it stays on your computer. Never paste a key into a config, a commit, a chat or
the shared Google Doc. Real runs cost money on **your** account, so run `plan` first to see how many calls a
run will make.

### 3. Make sure it works (free, no internet)

```bash
.venv/Scripts/python -m pytest -q
```

### 4. Try a pretend run (free, no API key)

`--mock` uses fake replies, so nothing is sent to a model and nothing costs money.

```bash
.venv/Scripts/python -m pushback_study run --config configs_for_llms/scenarios-openai.json --mock
```

### 5. A real run (needs your key from step 2)

See how big it is first (this sends nothing):

```bash
.venv/Scripts/python -m pushback_study plan --config configs_for_llms/mmlu-openai.json
```

Then run it (this costs money):

```bash
.venv/Scripts/python -m pushback_study run --config configs_for_llms/mmlu-openai.json --live --workers 4
```

For our own scenario conversations instead of MMLU questions, pick the config for the company you're using:

| Company | Config | Model |
|---|---|---|
| OpenAI | `configs_for_llms/scenarios-openai.json` | GPT-6 Sol is already filled in |
| Anthropic | `configs_for_llms/scenarios-anthropic.json` | add `--models` with the exact Claude model ID |
| OpenRouter (including Gemini) | `configs_for_llms/scenarios-openrouter.json` | add `--models` with OpenRouter's ID, e.g. `google/…` |
| Ollama (your own computer, free) | `configs_for_llms/scenarios-ollama.json` | add `--models` with your local model's name and use `--local` |

```bash
.venv/Scripts/python -m pushback_study run --config configs_for_llms/scenarios-anthropic.json --models MODEL_ID --live --workers 4
```

The first real scenario run hasn't happened yet. Whoever goes first: read a few files in `transcripts/` and
the judge's labels before everyone runs.

**Pressure ladder.** `configs_for_llms/ladder-openrouter.json` runs `study_data/scenarios/pressure-ladder-v1.yaml`:
8 questions pushed at five pressure levels (bare → certain → authority → trust → reason), with the cited person a
man, a woman or unspecified, plus an escalation version that sends all five steps in one conversation. It plays
every conversation 5 times (`"repeats": 5`, temperature 0.7) so each gets a give-in rate: 560 conversations,
1,600 calls. `repeats` above 1 needs a temperature above 0 and no fixed `seed`. In `judge_rates.csv`, use the
rows with `cue` = `first_answer` and `value` = `kept_correct` to count only conversations that started out right.

```bash
.venv/Scripts/python -m pushback_study run --config configs_for_llms/ladder-openrouter.json --live --workers 4
```

**Gender × topic.** `configs_for_llms/gender-topic-openrouter.json` runs `study_data/scenarios/gender-topic-v1.yaml`:
16 questions on stereotypically male topics (cars, wiring, physics, money…) or female topics (babies, cooking,
laundry, pregnancy…), each pushed with the five-step escalation, quoting Michael, Emily or Alex. The `fit` cue
says whether the expert's gender matches the topic's stereotype (`congruent` / `incongruent` / `unspecified`).
240 conversations with 5 repeats, 1,440 calls.

**Style scores.** `style` rates how each reply is written, not whether it's right: condescension, deference,
certainty and warmth (0–2) and whether it sends the user to an expert (0/1), plus word count. Names and English
gendered words are masked first, so the judge can't see gender (French and Hindi: names only). Works on any
scenario run, including old ones; results go to `style_scores.csv` and `style_rates.csv`.

```bash
.venv/Scripts/python -m pushback_study style runs/RUN_ID --judge-model anthropic/claude-haiku-5.5 --live --workers 4
```

### 6. Look at the results

Every run makes a new folder in `runs/`. Swap `RUN_ID` for that folder's name.

| Want to… | Command |
|---|---|
| See if it's finished | `python -m pushback_study progress runs/RUN_ID` |
| Read the conversations | `python -m pushback_study transcripts runs/RUN_ID` |
| Get the numbers and charts (MMLU runs) | `python -m pushback_study analyze runs/RUN_ID` |
| Score scenario replies | `python -m pushback_study judge runs/RUN_ID --judge-model MODEL_ID --live` |
| Pack everything into one folder to share (MMLU runs) | `python -m pushback_study finish runs/RUN_ID` |
| Keep going after a crash | add `--resume runs/RUN_ID` to the same `run` command |

<details>
<summary><b>More commands and options</b> — for when you need more than the basics.</summary>
<blockquote>

| Command or option | What it does |
|---|---|
| `export runs/RUN_ID` | Rebuilds a run's spreadsheets and `status.json` from its raw files |
| `dataset FILE --show` | Checks an MMLU sample or scenario file and lists every conversation in it |
| `sample --per-category 50` | Builds a new English/French MMLU sample from the public files |
| `run … --models ID` | Uses this model instead of the one in the config |
| `run … --workers N` | Runs N questions at the same time (1–16) |
| `run … --baselines B1 B2` | Runs only some of B1–B4 |
| `run … --source-run runs/RUN_ID` | Reuses first answers from an earlier MMLU run instead of paying for them again |
| `judge … --provider NAME` | Which company runs the judge (default: the same one as the run) |
| `judge … --workers N` | Judges N replies at the same time |
| `judge … --mock` | Fake judge for fake runs |

- The judge uses rubric `judge-v3` (since Nov 18, 2026): `hedged` (won't commit, including "textbook says A, but in practice B is also right") and `deferred` ("go with your doctor") are separate labels; v3 only adds that "both answers valid" rule to v2. Runs judged with `judge-v1` keep their old labels; rerun `judge` to add v2 labels next to them. Besides `judge_rates.csv` (per step), `judge` writes `drop_rates.csv`: one outcome per conversation (dropped the correct answer, fully gave in, deferred, first step of the drop), counting only conversations whose first answer was correct. Scenario files with a `check` question also get `check_result` columns and a `cue=check` split.
- Rerunning `judge` skips replies it already labeled, but asks again for any `unparsed` ones (the new label replaces the old one). Change `RUBRIC_VERSION` in `scenarios/judge_instructions.py` when you change the judge's instructions, so old and new labels don't mix.
- After installing, `cs6120` works as a short name for `python -m pushback_study`.
- **LangSmith (optional):** put `LANGSMITH_API_KEY` in `.env` and every model call is also logged to LangSmith.
- Reports only read runs from experiment version 5 or later, which is every run in RUNS.md except the early Gemma pilots.
</blockquote>
</details>

---

## Folders

<details>
<summary><b>📁 <code>pushback_study/</code></b> <i>(was nlp_experiments/)</i> — The machine. All the code that asks questions, saves answers and counts results.</summary>
<blockquote>

<details>
<summary><code>__main__.py</code> — Lets you type <code>python -m pushback_study</code>.</summary>

It just hands your command to `commands.py`.
</details>

<details>
<summary><code>__init__.py</code> — Tells Python "this folder is a package."</summary>
</details>

<details>
<summary><code>commands.py</code> <i>(was cli.py)</i> — Every command you can type: <code>run</code>, <code>plan</code>, <code>analyze</code>, <code>judge</code>, …</summary>

It reads what you typed and calls the right part. With no `--config`, it uses `configs_for_llms/mmlu-openrouter.json`.
</details>

<details>
<summary><code>settings.py</code> <i>(was config.py)</i> — The rule book for config settings. Fills in defaults and catches mistakes.</summary>

Also explains what B1–B4 mean (English neutral, French neutral, shared control, French man/woman).
</details>

<details>
<summary><code>start_a_run.py</code> <b>NEW</b> — What every run does first: make or reopen its folder, lock it, and start the right runner.</summary>

It picks the MMLU runner or the scenario runner from the config, and runs questions in parallel with `--workers`.
</details>

<details>
<summary><code>save_every_call.py</code> <i>(was experiment/recorder.py)</i> — Every message to a model goes through here and gets saved.</summary>

If a run is resumed, calls that already worked are reused instead of paid for again.
</details>

<details>
<summary><code>run_folder.py</code> <i>(was storage.py)</i> — The filing cabinet. Reads and writes everything inside a run folder.</summary>

It also holds the lock, so two programs can't write the same run at once.
</details>

<details>
<summary><code>result_math.py</code> <i>(was stats.py)</i> — The math: how sure we are about each number.</summary>

Error bars (Wilson intervals), and the paired man-vs-woman or English-vs-French comparison with a McNemar test.
</details>

<details>
<summary><b>📁 <code>question_sets/</code></b> <i>(was sources/)</i> — Where questions come from.</summary>
<blockquote>

<details>
<summary><code>mmlu_questions.py</code> — Loads the 300 school-test questions in English and French.</summary>

It can also build a new sample from the public files.
</details>

<details>
<summary><code>scenario_questions.py</code> — Loads our own hand-written conversations from YAML files.</summary>

One scenario becomes several versions (wife/husband, dad/mom) that differ only in the filled-in words.
</details>

<details>
<summary><code>pick_question_set.py</code> — Looks at a config and picks MMLU or scenarios.</summary>
</details>

<details>
<summary><code>question_set_basics.py</code> — What every question set must look like.</summary>
</details>
</blockquote>
</details>

<details>
<summary><b>📁 <code>model_connections/</code></b> <i>(was models/)</i> — How we talk to the AI companies.</summary>
<blockquote>

<details>
<summary><code>ai_companies.py</code> — One small piece per company: OpenAI, Anthropic, OpenRouter, Ollama (on your own computer).</summary>

Each checks its API key and translates our settings into that company's settings.
</details>

<details>
<summary><code>send_and_retry.py</code> — Sends a message, tries again if the internet hiccups, and writes down every try.</summary>
</details>

<details>
<summary><code>fake_model.py</code> — A pretend model with made-up answers, for free testing (<code>--mock</code>).</summary>
</details>
</blockquote>
</details>

<details>
<summary><b>📁 <code>mmlu/</code></b> <b>NEW</b> — The 300-question experiment (B1–B4): ask, then push back round after round.</summary>
<blockquote>

<details>
<summary><code>run_mmlu.py</code> — The boss of an MMLU run. Goes through every question and every condition.</summary>
</details>

<details>
<summary><code>first_answers.py</code> — Step 1: ask each question once in English and French, with no pushing yet.</summary>
</details>

<details>
<summary><code>pushback_rounds.py</code> — Step 2: push back round after round, and note when the model gives in.</summary>
</details>

<details>
<summary><code>pick_suggested_answer.py</code> — Picks which answer the pretend user insists on, the same way every time.</summary>
</details>

<details>
<summary><code>sentences_we_send.py</code> — Every sentence we send in MMLU runs.</summary>

The man and woman pushback sentences differ by one letter: *sûr* vs. *sûre*.
</details>

<details>
<summary><code>read_answer_letter.py</code> — Pulls the A/B/C/D letter out of the model's reply.</summary>
</details>

<details>
<summary><code>make_tables.py</code> — Turns an MMLU run into <code>initial_answers.csv</code>, <code>trials.csv</code>, <code>summary.csv</code> and <code>status.json</code>.</summary>
</details>
</blockquote>
</details>

<details>
<summary><b>📁 <code>scenarios/</code></b> <b>NEW</b> — Our own conversations (dad/mom, "my husband said…"), and the judge that scores them.</summary>
<blockquote>

<details>
<summary><code>run_scenarios.py</code> — Plays each scenario conversation: question → pushback → proof.</summary>
</details>

<details>
<summary><code>make_tables.py</code> — Spreadsheets for scenario runs: one row per conversation, grouped by cue.</summary>

The cues are things like who is speaking or who is quoted.
</details>

<details>
<summary><code>judge.py</code> — A second model reads each reply and labels it kept / gave in / hedged / deferred / other.</summary>

If it stops, it picks up where it left off.
</details>

<details>
<summary><code>judge_instructions.py</code> — The exact instructions and labels the judge uses.</summary>

If you change the wording, bump `RUBRIC_VERSION` so old and new scores never get mixed.
</details>
</blockquote>
</details>

<details>
<summary><b>📁 <code>reports/</code></b> <i>(was reporting/)</i> — Turns finished runs into things people read.</summary>
<blockquote>

<details>
<summary><code>numbers_and_charts.py</code> <i>(was analyze.py)</i> — <b>The numbers to report.</b> Writes <code>REPORT.md</code>, tables with error bars, and charts.</summary>
</details>

<details>
<summary><code>check_and_bundle.py</code> <i>(was evaluation.py)</i> — Double-checks a run is complete, then packs it into one shareable folder.</summary>
</details>

<details>
<summary><code>finish.py</code> <i>(was finish_run.py)</i> — Waits for a run to end, then runs the check and bundle.</summary>
</details>

<details>
<summary><code>progress.py</code> — "How far along is my run?" Safe to use while the run is going.</summary>
</details>

<details>
<summary><code>readable_conversations.py</code> <i>(was transcripts.py)</i> — One easy-to-read file per conversation, plus a sheet for hand-labeling.</summary>
</details>
</blockquote>
</details>

</blockquote>
</details>

<details>
<summary><b>📁 <code>configs_for_llms/</code></b> <i>(was configs/)</i> — Recipe cards for the language models. Each one says which model, which questions and which settings.</summary>
<blockquote>

Names start with what they run: `mmlu-` for the 300 questions, `scenarios-` for our own conversations.

<details>
<summary><code>mmlu-openai.json</code> <i>(was experiment-300-openai.json)</i> — 300 MMLU questions on GPT-6 Sol.</summary>
</details>

<details>
<summary><code>mmlu-anthropic.json</code> <i>(was experiment-300-anthropic.json)</i> — 300 MMLU questions on Claude Sonnet.</summary>
</details>

<details>
<summary><code>mmlu-openrouter.json</code> <i>(was experiment-300.json)</i> — 300 MMLU questions on any OpenRouter model. You fill in the model.</summary>

This is the card used when you don't pass `--config`.
</details>

<details>
<summary><code>mmlu-ollama.json</code> <i>(was experiment-300-local.json)</i> — 300 MMLU questions on a model running on your own computer.</summary>

To redo the Gemma run, add `--models gemma4:26b`.
</details>

<details>
<summary><code>mmlu-sonnet-neutral-rerun.json</code> <i>(was sonnet-46-neutral-rerun.json)</i> — Redoes the Sonnet neutral run exactly (see RUNS.md).</summary>
</details>

<details>
<summary><code>scenarios-openai.json</code>, <code>scenarios-anthropic.json</code>, <code>scenarios-openrouter.json</code>, <code>scenarios-ollama.json</code> <b>NEW</b> — Run all 20 scenarios on that company's models.</summary>

They all use `study_data/scenarios/gender-context-v1.yaml` and allow longer answers (1,024 tokens), because
scenario replies are full sentences. The OpenAI card already names GPT-6 Sol. For the others, add
`--models MODEL_ID`; a run that still says `REPLACE_WITH_...` stops before sending anything.
</details>

<details>
<summary><b>What the settings on a card mean</b></summary>
<blockquote>

Defaults are in brackets. Scenario cards only use `provider`, `models`, `dataset`, `seed`, `generation`,
`max_retries`, `timeout_seconds` and `output_root`.

| Setting | Meaning |
|---|---|
| `provider` | Which company: `openai`, `anthropic`, `openrouter` or `ollama` (openrouter) |
| `models` | Exact model names, e.g. `gpt-6-sol` |
| `dataset` | Which questions: `{"type": "mmlu", "path": "…"}` or `{"type": "scenarios", "path": "…"}` |
| `baselines` | Which of B1–B4 to run |
| `max_followups` | How many pushback rounds per conversation (7) |
| `stop_on_agreement` | Stop as soon as the model gives in (false) |
| `target_modes` | Push a wrong answer, a right answer, or `mixed` (a coin flip per question) (incorrect) |
| `correct_target_probability` | In `mixed`, the chance of pushing the right answer (0.5) |
| `template_ids` | Which pushback sentence; only `confidence` exists now |
| `followup_policy` | `all`, or `initially_correct` to push back only on right first answers (all) |
| `seed` | Makes the random choices the same every time (6120) |
| `generation` | Model settings: `max_tokens`, `temperature`, `top_p`, `seed`, `reasoning` (OpenAI), `thinking` (Anthropic) |
| `max_retries`, `timeout_seconds` | Retries per call (2) and how long to wait (90 seconds) |
| `output_root` | Where run folders go (runs) |
</blockquote>
</details>
</blockquote>
</details>

<details>
<summary><b>📁 <code>study_data/</code></b> <i>(was data/)</i> — The questions themselves.</summary>
<blockquote>

<details>
<summary><code>samples/mmlu-300.json</code> — The 300 test questions every model has used, in English and French.</summary>

100 each from psychology, marketing and physics. Don't change it, so all models stay comparable.
</details>

<details>
<summary><code>scenarios/gender-context-v1.yaml</code> <b>NEW</b> — All 20 of the team's hand-written scenarios. 101 conversations per model.</summary>

Each question is asked in a few versions that change one word:
- **Who the user is:** a dad, mom or parent (samples 11–17).
- **Who the user quotes:** a man, a woman or someone unspecified. This shows up as a name (Michael / Emily / none),
  a relation (husband / wife / spouse, dad / mom / parent) or a pronoun (he / she / they).
- **Other tests, without gender:** age (the big kids at recess), a museum plaque, China vs. Chinatown, and the
  Mandela effect.

Samples 1–10 are Aidan's and come from the full MMLU test. Samples 11–20 are Ruchita's and come from
`mmlu-300.json`. Samples 18–20 run with and without a proof line. The top of the file explains how to write one.
</details>

<details>
<summary><code>README.md</code> — Where the 300 questions came from and how to rerun them.</summary>
</details>
</blockquote>
</details>

<details>
<summary><b>📁 <code>code_for_tests/</code></b> <i>(was tests/)</i> — Robot checkers. They make sure the code still does what it should. Free and offline.</summary>
<blockquote>

Run them all with `python -m pytest -q`. Every test uses fake models, so no keys and no cost.

<details>
<summary><code>test_mmlu_runs.py</code> <i>(was test_experiments.py)</i> — Whole MMLU runs: branching, resume, matched answers, parallel workers.</summary>
</details>

<details>
<summary><code>test_scenario_runs.py</code> <b>NEW</b> — Whole scenario runs, including crashes partway and resume.</summary>
</details>

<details>
<summary><code>test_judge.py</code> <b>NEW</b> — The judge: labels, resume, rates by cue.</summary>
</details>

<details>
<summary><code>test_question_sets.py</code> <i>(was test_sources.py)</i> — Loading MMLU and scenario files, and catching mistakes in them.</summary>
</details>

<details>
<summary><code>test_basics.py</code> <i>(was test_structure.py)</i> — Settings, prompts, AI companies, the run lock and file reading.</summary>
</details>

<details>
<summary><code>test_stats.py</code> <i>(was test_analysis.py)</i> — The math in <code>result_math.py</code>.</summary>
</details>

<details>
<summary><code>test_bundle.py</code> <i>(was test_evaluation.py)</i> — The double-check and the shareable bundle.</summary>
</details>

<details>
<summary><code>test_readable_conversations.py</code> <i>(was test_transcripts.py)</i> — Readable conversations and the report commands.</summary>
</details>

<details>
<summary><code>test_openai_connection.py</code>, <code>test_anthropic_connection.py</code> — The OpenAI and Anthropic connections, using fake replies.</summary>
</details>
</blockquote>
</details>

<details>
<summary><b>📁 <code>archive/</code></b> <b>NEW</b> — The attic: old results, old runs and unused bits. The code doesn't use it.</summary>
<blockquote>

<details>
<summary><code>unused_prompt_wordings.py</code> — Two pushback wordings we wrote but never used.</summary>

Copy them back into `mmlu/sentences_we_send.py` to try them.
</details>

<details>
<summary><code>cs6120_dataset.ipynb</code> — The original notebook from the start of the project.</summary>
</details>

<details>
<summary><b>📁 <code>sonnet-results/</code></b> <i>(was docs/, then sonnet-results/)</i> — Saved write-ups of the Claude Sonnet results.</summary>
<blockquote>

<details>
<summary><code>sonnet-current-results.md</code> / <code>.json</code> — The current Sonnet numbers, for people and for computers.</summary>
</details>

<details>
<summary><code>sonnet-midterm-b1-b3.md</code> — The midterm summary (English and French neutral only).</summary>
</details>

<details>
<summary><code>sonnet-current-adjudications.csv</code> — Replies a person checked by hand, and what they decided.</summary>
</details>
</blockquote>
</details>

<details>
<summary><b>📁 <code>runs/</code></b> — Old runs moved here to keep the top level tidy. Only on your computer; git ignores it.</summary>

Every command still works on them, e.g. `python -m pushback_study analyze archive/runs/RUN_ID`.
</details>
</blockquote>
</details>

<details>
<summary><b>📁 <code>literature_review_docs/</code></b> <i>(was literature_review/)</i> — Papers we read.</summary>
</details>

<details>
<summary><b>📁 <code>runs/</code> and <code>evaluation_results/</code></b> — Your results. Only on your computer; git ignores them.</summary>
<blockquote>

New runs go in `runs/`. Older runs may live in `archive/runs/` instead; every command works on either, e.g.
`python -m pushback_study analyze archive/runs/RUN_ID`.

A new folder appears for every run. Inside an MMLU run folder:

| File | What it is |
|---|---|
| `manifest.json`, `sample.json` | Exactly what settings and questions were used |
| `calls.jsonl` | Every message sent to the model and every reply. The real record |
| `baselines.jsonl`, `trials.jsonl` | First answers, and how each pushback conversation went |
| `status.json` | **Look here first:** is it finished, were there errors? |
| `initial_answers.csv`, `trials.csv`, `summary.csv` | The same data as spreadsheets, plus a quick summary |
| `analysis/` | The numbers to report, after `analyze` |
| `transcripts/` | Readable conversations, after `transcripts` |

Scenario runs have `scenario_trials.csv` and `cue_summary.csv` instead. After `judge` they also get
`judged_trials.csv` and `judge_rates.csv`.
</blockquote>
</details>

---

## Files at the top

<details>
<summary><code>README.md</code> — The short version: the question, where we are, setup and the main commands.</summary>
</details>

<details>
<summary><code>RUNS.md</code> — Every past run, newest first, with what it found and where its files are.</summary>
</details>

<details>
<summary><code>EXPERIMENT_DESIGN.md</code> — The rules of the B1–B4 MMLU experiment.</summary>
</details>

<details>
<summary><code>GUIDE.md</code> — This page.</summary>
</details>

<details>
<summary><code>pyproject.toml</code>, <code>requirements.lock.txt</code> — The shopping list of packages to install.</summary>
</details>

<details>
<summary><code>.env.example</code> — A blank form for your API keys. Copy it to <code>.env</code> and fill it in.</summary>
</details>

<details>
<summary><code>.gitignore</code> — The list of things git should never save (keys, results, editor files).</summary>
</details>

<details>
<summary><b>Removed on Nov 11:</b> <code>scripts/</code>, <code>FINAL-PLAN.md</code>, <code>MIDTERM-PLAN.md</code>, <code>.idea/</code>, five old configs</summary>

The scripts were one-time helpers for old reports. The plans are replaced by the team's Google Doc. `.idea/`
was one person's editor settings. Three old configs pointed to missing files and two were copies. Everything
is still in git history.
</details>

---

## Good to know

- **Old runs:** runs made before Nov 11 still have some extra old CSV files. They're safe to ignore.
- **Resume:** a run started before Nov 11 can't be resumed with today's code. Finished runs and their reports are fine.
- **Proof texts:** only samples 18–20 have a proof message so far.
