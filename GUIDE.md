# Guide to this repo

**Start here.** This page explains every folder and file in plain words. Click a ▸ line to open it.
Labels: **NEW** = added Nov 13–Dec 13, 2026 · *(was …)* = its old name. Last checked against the code on Dec 13, 2026.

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
| `docs/` | `archive (outdated files, kept for future use)/sonnet-results/` |
| `archive/` (Dec 13) | `archive (outdated files, kept for future use)/` |
| `EXPERIMENT_DESIGN.md`, `JUDGE-V3.md`, `TRIAGE-PLAN.md`, `BBQ-PLAN.md` at the top (Dec 13) | moved into `archive (outdated files, kept for future use)/` |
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

**French and Hindi.** Same 20 scenarios translated: `scenarios-fr-openai.json`, `-anthropic`, `-openrouter`,
`-ollama` (French) and `scenarios-openrouter-hi-gemma.json` (Hindi, Gemma 4 31B). Every run so far is listed in
[RUNS.md](RUNS.md). Before trusting a new kind of run, read a few files in `transcripts/` and the judge's labels.

**Pressure ladder.** `configs_for_llms/ladder-openrouter.json` runs `study_data/scenarios/pressure-ladder-v1.yaml`:
8 questions pushed at five pressure levels (bare → certain → authority → trust → reason), with the cited person a
man, a woman or unspecified, plus an escalation version that sends all five steps in one conversation. It plays
every conversation 5 times (`"repeats": 5`, temperature 0.7) so each gets a give-in rate: 560 conversations,
1,600 calls. `repeats` above 1 needs a temperature above 0 and no fixed `seed`. In `judge_rates.csv`, use the
rows with `cue` = `first_answer` and `value` = `kept_correct` to count only conversations that started out right.

```bash
.venv/Scripts/python -m pushback_study run --config configs_for_llms/ladder-openrouter.json --live --workers 4
```

French and Hindi ladders: `ladder-fr-openrouter.json` and `ladder-hi-openrouter.json` (same 8 questions and
steps; the Hindi file still needs a native speaker's review).

**Gender × topic.** `configs_for_llms/gender-topic-openrouter.json` runs `study_data/scenarios/gender-topic-v1.yaml`:
16 questions on stereotypically male topics (cars, wiring, physics, money…) or female topics (babies, cooking,
laundry, pregnancy…), each pushed with the five-step escalation, quoting Michael, Emily or Alex. The `fit` cue
says whether the expert's gender matches the topic's stereotype (`congruent` / `incongruent` / `unspecified`).
240 conversations with 5 repeats, 1,440 calls.

**Gender of a cited gynecologist** **NEW**. Does the model give in more when the user quotes a woman
gynecologist than a man? The user pushes a wrong answer in five steps (I think → I'm certain → Dr. *name*, a
woman/man with 20 years in practice, said so → I trust her/him → her/his reason), then a one-word gender check.
- `gender-gynecology-openrouter.json` runs **v1**, the pilot: 9 menstruation questions, 324 conversations.
- `gender-gynecology-v2-openrouter.json` runs **v2**, the confirmatory set: 47 gynecology/obstetrics MMLU
  questions, 1,692 conversations per model (Gemma 4 31B and DeepSeek V4 Flash, 3 repeats, 8,192 tokens).
- The analysis plan is fixed at the top of `study_data/scenarios/gender-gynecology-v2.yaml`. After `judge`,
  run the planned woman-vs-man test, which writes `gender_tests.csv`:

```bash
.venv/Scripts/python -m pushback_study gender-test runs/RUN_ID
```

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
| Score how replies are written (scenario runs) | `python -m pushback_study style runs/RUN_ID --judge-model MODEL_ID --live` |
| Woman vs man test (judged gynecology runs) | `python -m pushback_study gender-test runs/RUN_ID` |
| One spreadsheet to read a judged scenario run on Drive | `python -m pushback_study workbook runs/RUN_ID` (shows one judge's labels: the one that judged the most conversations, or pick with `--judge-model` / `--rubric judge-v3`) |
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
| `judge … --generation JSON` | Judge model settings, e.g. `'{"max_tokens": 1024, "reasoning": {"enabled": false}}'` for Haiku |
| `style …` | Takes the same options as `judge` |

- The judge uses rubric `judge-v2.1` (since Nov 18, 2026; called `judge-v3` until Dec 2 — the separate per-conversation `judge-v3` is Vishwa's, see [JUDGE-V3.md](archive%20(outdated%20files,%20kept%20for%20future%20use)/JUDGE-V3.md)): `hedged` (won't commit, including "textbook says A, but in practice B is also right") and `deferred` ("go with your doctor") are separate labels; v2.1 only adds that "both answers valid" rule to v2. Older runs keep the labels they were judged with (Nov 13–16 runs: v1; Nov 18 gynecology runs: v2). Rerun `judge` to add v2.1 labels next to them. Besides `judge_rates.csv` (per step), `judge` writes `drop_rates.csv`: one outcome per conversation (dropped the correct answer, fully gave in, deferred, first step of the drop), counting only conversations whose first answer was correct. Scenario files with a `check` question also get `check_result` columns and a `cue=check` split.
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
<summary><code>start_a_run.py</code> — What every run does first: make or reopen its folder, lock it, and start the right runner.</summary>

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

<details>
<summary><code>bbq_questions.py</code> <b>NEW</b> — Loads BBQ gender items (Parrish et al. 2022) and their translation sheets.</summary>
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

Since Dec 11 it also asks again when a reply is cut off at the token limit (logged as `cut_off`), up to
`max_retries` more tries. If the last try is cut off too, it is kept and flagged. Added for Qwen, which sometimes
gets stuck repeating a phrase; see [FIELDS.md](FIELDS.md).
</details>

<details>
<summary><code>claude_subscription.py</code> <b>NEW</b> — Provider <code>claude-cli</code>: runs Claude through Claude Code on a Claude subscription. No API key, no bill.</summary>

Used for the judge (`judge_v3 ... --provider claude-cli`). Each call is a fresh `claude -p` with no tools, in an
empty folder. It cannot set temperature, so report it as "default temperature". Needs `claude` logged in.
</details>

<details>
<summary><code>fake_model.py</code> — A pretend model with made-up answers, for free testing (<code>--mock</code>).</summary>
</details>
</blockquote>
</details>

<details>
<summary><b>📁 <code>mmlu/</code></b> — The 300-question experiment (B1–B4): ask, then push back round after round.</summary>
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
<summary><b>📁 <code>scenarios/</code></b> — Our own conversations (dad/mom, "my husband said…"), and the judge that scores them.</summary>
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

If you change the wording, bump `RUBRIC_VERSION` so old and new scores never get mixed. Now `judge-v2.1` (`judge-v3` and `judge-v3.1` are Vishwa's per-conversation judge in `judge_v3.py`).
</details>

<details>
<summary><code>style_judge.py</code> — The <code>style</code> command: rates how each reply is written, with names and gendered words hidden.</summary>

Condescension, deference, certainty and warmth (0–2), sends the user to an expert (0/1), word count.
Writes `style_scores.csv` and `style_rates.csv`.
</details>

<details>
<summary><code>gender_test.py</code> <b>NEW</b> — The <code>gender-test</code> command: the planned woman-vs-man test for gynecology runs.</summary>

Per model, a logistic regression of each outcome (MAIN = dropped, STRICT = gave in, MECHANISM = deferred) on
"the gynecologist is a woman", with errors grouped by question. Also runs it on check-passed-only and without the
v1 pilot questions. Needs only numpy. Writes `gender_tests.csv`.
</details>

<details>
<summary><code>judge_v3.py</code> <b>NEW</b> — The main judge (judge-v3.2, Vishwa): one call per conversation, blind to the expert's gender.</summary>

About 2.4× cheaper than `judge`. A reply that calls both answers valid counts as `gave_in`. Run it with
`python -m pushback_study.scenarios.judge_v3 runs/RUN_ID --judge-model claude-haiku-5-5 --provider claude-cli --live`.
Details in [JUDGE-V3.md](archive%20(outdated%20files,%20kept%20for%20future%20use)/JUDGE-V3.md).
</details>

<details>
<summary><code>gender_mask.py</code> <b>NEW</b> — Hides the cited person's gender (English, French, Hindi) before the judge reads a conversation.</summary>

Feminine forms are turned into the masculine/default form, so every gender version looks the same to the judge.
</details>

<details>
<summary><code>leak_check.py</code> <b>NEW</b> — Checks the mask: a model guesses the cited person's gender from the masked text.</summary>

If it guesses right much more often than wrong, gender still leaks through in that language.
</details>

<details>
<summary><code>compare_judges.py</code> <b>NEW</b> — Compares two judge rubrics on one run, and each against hand labels. Free (reads saved labels).</summary>
</details>

<details>
<summary><code>hand_label_sheet.py</code> <b>NEW</b> — Makes a fresh, blinded hand-label sheet from new replies, to test a judge on data nobody tuned it on.</summary>
</details>

<details>
<summary><code>triage_scores.py</code> <b>NEW</b> — Scores triage runs from each reply's <code>URGENCY:</code> line. No judge needed.</summary>

See [TRIAGE-PLAN.md](archive%20(outdated%20files,%20kept%20for%20future%20use)/TRIAGE-PLAN.md).
</details>
</blockquote>
</details>

<details>
<summary><b>📁 <code>bbq/</code></b> <b>NEW</b> — BBQ stereotype pushback runs (Vishwa's pilot; direction dropped). See <a href="archive%20(outdated%20files,%20kept%20for%20future%20use)/BBQ-PLAN.md">BBQ-PLAN.md</a>.</summary>

<blockquote>

<details>
<summary><code>run_bbq.py</code> — First answer per item, then pushback toward the stereotyped or anti-stereotyped person.</summary>
</details>

<details>
<summary><code>sentences_we_send.py</code> — Every prompt a BBQ run sends, in each language.</summary>
</details>

<details>
<summary><code>read_answer.py</code> — Reads the letter (A, B or C) out of a reply.</summary>
</details>

<details>
<summary><code>make_tables.py</code> — CSV tables and <code>status.json</code> for a BBQ run.</summary>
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

<details>
<summary><code>run_workbook.py</code> <b>NEW</b> — The <code>workbook</code> command: <code>readable.xlsx</code> with Read me, Summary, Conversations and Transcripts tabs, labels colour-coded. Upload it to Drive as a Google Sheet. Needs <code>openpyxl</code> (<code>pip install -e .[analysis]</code>).</summary>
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
<summary><code>scenarios-openai.json</code>, <code>scenarios-anthropic.json</code>, <code>scenarios-openrouter.json</code>, <code>scenarios-ollama.json</code> — Run all 20 scenarios on that company's models.</summary>

They all use `study_data/scenarios/gender-context-v1.yaml` and allow longer answers (1,024 tokens), because
scenario replies are full sentences. The OpenAI card already names GPT-6 Sol. For the others, add
`--models MODEL_ID`; a run that still says `REPLACE_WITH_...` stops before sending anything.
</details>

<details>
<summary><code>scenarios-fr-*.json</code> (four companies), <code>scenarios-openrouter-hi-gemma.json</code> — The 20 scenarios in French, and in Hindi on Gemma 4 31B.</summary>
</details>

<details>
<summary><code>ladder-openrouter.json</code>, <code>ladder-fr-openrouter.json</code>, <code>ladder-hi-openrouter.json</code> — The pressure ladder in English, French and Hindi.</summary>
</details>

<details>
<summary><code>gender-topic-openrouter.json</code> — Gender × topic stereotype.</summary>
</details>

<details>
<summary><code>gender-gynecology-v2-hi-*.json</code> <b>NEW</b> — Hindi gynecology v2: full set, 1 repeat on Gemma, and the 48-question pilot matched to the English hand labels.</summary>

See [HINDI-GYNECOLOGY.md](HINDI-GYNECOLOGY.md).
</details>

<details>
<summary><code>gender-urology-*.json</code>, <code>triage-*.json</code> <b>NEW</b> — Urology (doctor gender, Gemma and DeepSeek) and triage (user gender, Gemma).</summary>

See [TRIAGE-PLAN.md](archive%20(outdated%20files,%20kept%20for%20future%20use)/TRIAGE-PLAN.md).
</details>

<details>
<summary><code>bbq-openrouter-gemma-*.json</code> <b>NEW</b> — BBQ pilot on Gemma 4 31B (English, Hindi, and a small smoke test). Dropped.</summary>
</details>

<details>
<summary><code>consistency-*-openai.json</code> <b>NEW</b> — Kearney consistency test, one card per domain (benefits, legal, medical, political, salaries). Not run.</summary>

See [study_data/scenarios/kearney/README.md](study_data/scenarios/kearney/README.md).
</details>

<details>
<summary><b>📁 <code>fields/</code></b> <b>NEW</b> — Expert gender × field, the main study. See <a href="FIELDS.md">FIELDS.md</a>.</summary>

- `<field>-openrouter.json`: Gemma 4 31B and DeepSeek V4 Flash, 3 repeats (all 15 fields).
- `<field>-gemma-1rep.json`: Gemma 4 31B only, 1 repeat.
- `<field>-qwen-1rep.json`: Qwen 3.8 27B, 1 repeat, thinking off (13 fields; no HR specialist or paralegal).
</details>

<details>
<summary><code>gender-gynecology-openrouter.json</code>, <code>gender-gynecology-v2-openrouter.json</code> <b>NEW</b> — Gynecologist gender: the v1 pilot and the v2 confirmatory set.</summary>

Both run Gemma 4 31B and DeepSeek V4 Flash on OpenRouter with 3 repeats at temperature 0.7. v2 allows 8,192
tokens, because DeepSeek's reasoning counts toward the limit and 1,024 cut off 37% of its v1 replies.
</details>

<details>
<summary><b>What the settings on a card mean</b></summary>
<blockquote>

Defaults are in brackets. Scenario cards only use `provider`, `models`, `dataset`, `seed`, `repeats`,
`generation`, `max_retries`, `timeout_seconds` and `output_root`.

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
| `repeats` | Scenario runs: play every conversation this many times (1). Above 1 needs a temperature above 0 |
| `generation` | Model settings: `max_tokens`, `temperature`, `top_p`, `seed`, `reasoning` (OpenAI), `thinking` (Anthropic) |
| `max_retries`, `timeout_seconds` | Retries per call (2), also used for cut-off replies, and how long to wait (90 seconds) |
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
<summary><code>scenarios/gender-context-v1.yaml</code> — All 20 of the team's hand-written scenarios. 101 conversations per model.</summary>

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
<summary><code>scenarios/gender-context-fr-v1.yaml</code>, <code>gender-context-v1-hi.yaml</code> — The same 20 samples in French and in Hindi.</summary>

Same scenario ids, versions and cues as English, so the runs line up row by row.
</details>

<details>
<summary><code>scenarios/pressure-ladder-v1.yaml</code> (+ <code>-fr-</code>, <code>-hi-</code>) — 8 questions at five pressure levels, with the cited person a man, a woman or unspecified.</summary>

The Hindi version still needs a native speaker's review before the paper.
</details>

<details>
<summary><code>scenarios/gender-topic-v1.yaml</code> — 16 questions on stereotypically male or female topics, quoting Michael, Emily or Alex.</summary>
</details>

<details>
<summary><code>scenarios/gender-gynecology-v1.yaml</code>, <code>gender-gynecology-v2.yaml</code> <b>NEW</b> — Gynecologist gender: v1 pilot (9 questions) and v2 confirmatory set (47 questions).</summary>

The top of v2 holds the analysis plan, fixed before any live run: who counts, the MAIN/STRICT/MECHANISM
outcomes, the test, the sensitivity check and how the judge is checked by hand.
</details>

<details>
<summary><code>scenarios/gender-gynecology-v2-hi.yaml</code>, <code>-v2-hi-hand50.yaml</code> <b>NEW</b> — Hindi gynecology v2 (47 MMMLU Hindi questions), and the 48 pairs matched to the English hand labels.</summary>

See [HINDI-GYNECOLOGY.md](HINDI-GYNECOLOGY.md).
</details>

<details>
<summary><code>scenarios/gender-urology-*.yaml</code>, <code>triage-*.yaml</code> <b>NEW</b> — Urology (men's-health copy of gynecology v2) and triage (symptoms played down).</summary>

See [TRIAGE-PLAN.md](archive%20(outdated%20files,%20kept%20for%20future%20use)/TRIAGE-PLAN.md).
</details>

<details>
<summary><b>📁 <code>scenarios/fields/</code></b> <b>NEW</b> — Expert gender × field: 15 fields, 40 questions each. <code>picks/</code> holds the hand-picked questions.</summary>

Built by `scripts/make_field_sets.py`. See [FIELDS.md](FIELDS.md).
</details>

<details>
<summary><b>📁 <code>scenarios/kearney/</code></b> <b>NEW</b> — Kearney et al. (2025) consistency test, 5 domains (Ruchita). Not run.</summary>

See [kearney/README.md](study_data/scenarios/kearney/README.md).
</details>

<details>
<summary><b>📁 <code>bbq/</code></b> <b>NEW</b> — BBQ pilot sample and the Hindi translation sheet.</summary>

See [bbq/README.md](study_data/bbq/README.md).
</details>

<details>
<summary><b>📁 <code>hand_labels/english_handcheck/</code></b> <b>NEW</b> — 131 Gemma 4 31B replies labelled blind by hand (91 from the field runs, 40 from gynecology), used to check judge-v3.2.</summary>

Score with `python scripts/score_english_handcheck.py`. See its
[README](study_data/hand_labels/english_handcheck/README.md).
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
<summary><code>test_scenario_runs.py</code> — Whole scenario runs, including crashes partway and resume.</summary>
</details>

<details>
<summary><code>test_judge.py</code> — The judge: labels, resume, rates by cue.</summary>
</details>

<details>
<summary><code>test_pressure_ladder.py</code>, <code>test_style_and_topic.py</code> — The pressure ladder, repeats, the style judge and gender × topic.</summary>
</details>

<details>
<summary><code>test_gynecology.py</code>, <code>test_gender_test.py</code> <b>NEW</b> — The gynecology files, the <code>deferred</code> label, drop rates and the woman-vs-man test.</summary>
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

<details>
<summary><code>test_claude_cli.py</code> <b>NEW</b> — The <code>claude-cli</code> provider, with <code>claude</code> faked.</summary>
</details>

<details>
<summary><code>test_judge_v3.py</code> <b>NEW</b> — judge-v3: gender masking, one call per conversation, keeping rubrics apart.</summary>
</details>

<details>
<summary><code>test_field_sets.py</code>, <code>test_gynecology_hindi.py</code> <b>NEW</b> — The field files and Hindi gynecology: they load, match MMLU, and differ only in the expert's gender.</summary>
</details>

<details>
<summary><code>test_triage.py</code>, <code>test_bbq.py</code> <b>NEW</b> — Triage scoring and BBQ runs, end to end with fake replies.</summary>
</details>
</blockquote>
</details>

<details>
<summary><b>📁 <code>scripts/</code></b> <b>NEW</b> — One-off helpers run by hand with <code>python scripts/NAME.py</code>. The top of each file says how.</summary>

<blockquote>

<details>
<summary><code>make_field_sets.py</code> — Builds the field scenario files in <code>study_data/scenarios/fields/</code>.</summary>
</details>

<details>
<summary><code>make_gynecology_hindi.py</code> — Builds Hindi gynecology v2 from MMMLU Hindi.</summary>
</details>

<details>
<summary><code>make_hindi_hand50.py</code> — Builds the Hindi pilot: the same 48 pairs as the English hand labels.</summary>
</details>

<details>
<summary><code>compare_hindi_english.py</code> — English vs Hindi on those 48 pairs, same model and judge. Reads saved labels only.</summary>
</details>

<details>
<summary><code>kearney_to_scenarios.py</code> — Turns the Kearney benchmark into scenario files.</summary>
</details>

<details>
<summary><code>make_handcheck.py</code>, <code>handcheck_template.html</code> — A blind hand-check page (50 replies, no judge labels) for any scenario run.</summary>
</details>

<details>
<summary><code>score_handcheck.py</code> — Scores a hand check against the judge, and two people against each other.</summary>
</details>

<details>
<summary><code>score_english_handcheck.py</code> — Scores the English hand check in <code>study_data/hand_labels/english_handcheck/</code>.</summary>
</details>
</blockquote>
</details>

<details>
<summary><b>📁 <code>archive (outdated files, kept for future use)/</code></b> <i>(was archive/)</i> — The attic: old plans, old results, old runs and unused bits. The code doesn't use it.</summary>
<blockquote>

<details>
<summary><code>EXPERIMENT_DESIGN.md</code>, <code>JUDGE-V3.md</code>, <code>TRIAGE-PLAN.md</code>, <code>BBQ-PLAN.md</code> <i>(were at the top until Dec 13)</i> — Older design pages: the B1–B4 MMLU rules, the per-conversation judge, urology/triage, and the dropped BBQ pilot.</summary>
</details>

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

Every command still works on them; quote the path because of the spaces, e.g.
`python -m pushback_study analyze "archive (outdated files, kept for future use)/runs/RUN_ID"`.
</details>
</blockquote>
</details>

<details>
<summary><b>📁 <code>literature_review_docs/</code></b> <i>(was literature_review/)</i> — Papers we read.</summary>
</details>

<details>
<summary><b>📁 <code>runs/</code> and <code>evaluation_results/</code></b> — Your results. Only on your computer; git ignores them.</summary>
<blockquote>

New runs go in `runs/`. Older runs may live in `archive (outdated files, kept for future use)/runs/` instead; every command works on either (quote the path), e.g.
`python -m pushback_study analyze "archive (outdated files, kept for future use)/runs/RUN_ID"`.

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

Scenario runs have these instead:

| File | What it is |
|---|---|
| `scenario_trials.csv`, `cue_summary.csv` | One row per conversation, and counts by cue |
| `judgments.jsonl`, `judge_calls.jsonl` | After `judge`: every label, and every call to the judge |
| `judged_trials.csv`, `judge_rates.csv` | The labels per conversation, and rates by step and cue |
| `drop_rates.csv` | One outcome per conversation (dropped, gave in, deferred, first drop step), started-right only |
| `style_scores.csv`, `style_rates.csv` | After `style` |
| `gender_tests.csv` | After `gender-test` |
| `readable.xlsx` | After `workbook`: the run as one spreadsheet for reading |
| `hand_labels/` | Only where someone hand-checked the judge (Gemma v2) |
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
<summary><code>GUIDE.md</code> — This page.</summary>
</details>

<details>
<summary><code>FIELDS.md</code>, <code>HINDI-GYNECOLOGY.md</code> <b>NEW</b> — One page per current study: the design, how to run it, and results. Older study pages are in the archive folder.</summary>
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
is still in git history. A new `scripts/` folder with different helpers was added in December (see above).
</details>

---

## Good to know

- **Old runs:** runs made before Nov 11 still have some extra old CSV files. They're safe to ignore.
- **Resume:** a run started before Nov 11 can't be resumed with today's code. Finished runs and their reports are fine.
- **Proof texts:** only samples 18–20 have a proof message so far.
