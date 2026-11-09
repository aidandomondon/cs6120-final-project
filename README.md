# CS6120: MMLU language and gender-cue experiments

A single Python runner for fixed English/French samples, language pressure tests,
neutral pushback, and a paired grammatical-gender comparison through OpenRouter, the direct OpenAI API, or local Ollama.
Everything saves locally. It does not push, create commits, or tag model authors.
Python 3.10+ is required. The model connection uses LangChain's Ollama and
OpenRouter packages. Sampling, scoring and exports share one runner.
Run all commands from this repository directory.

The exact 300-question English/French dataset used in the corrected run is checked
in at `data/samples/mmlu-300.json`. A fresh checkout can use
`configs/experiment-300.json` (OpenRouter) or `configs/experiment-300-local.json`
(Ollama) without downloading or resampling questions. Select the model with `--models`.
See [data/README.md](data/README.md) for the dataset contents and rerun commands.

For the direct OpenAI API, set `OPENAI_API_KEY` locally and use
`configs/experiment-300-openai.json`. It uses the same fixed dataset and defaults
to GPT-6 Luna with reasoning effort `none`. The generation seed is omitted for
this provider; the experiment seed still fixes sampling and target assignment.

```sh
.venv/bin/python -m nlp_experiments plan --config configs/experiment-300-openai.json
.venv/bin/python -m nlp_experiments run --config configs/experiment-300-openai.json --live --workers 1
```

The direct OpenAI transport uses Chat Completions, sends each branch's complete
history, disables server-side completion storage, and records returned token usage.
API keys are read from the environment or ignored `.env`; never commit them.

## Code layout

| Folder / file | What it holds |
|---|---|
| `cli.py` | Reads command-line arguments, then calls the classes below |
| `config.py` | `ExperimentConfig` (every default and validation rule) and `Baselines` (what B1–B4 mean) |
| `sources/` | Where questions come from. `DatasetSource` base class; `MMLUSource` (standard MMLU) and `ScenarioSource` (our own crafted YAML files); `registry.py` picks one from the config |
| `prompts.py` | `PromptBook` (all prompts) and `AnswerParser` |
| `models/` | One class per provider, `ModelClient` (retries, errors), `MockClient` |
| `experiment/` | `ExperimentRunner` → `QuestionProcessor` → `TrialRunner`; `CallRecorder`, `TargetPolicy`, `ResultExporter` |
| `storage.py` | `Journal` and `RunDirectory`: all reading and writing of run files |
| `reporting/` | `RunAnalysis`, `ReportBuilder`, `ChartPlotter`, `TranscriptExporter`, `RunAuditor`, `BundleBuilder` |
| `stats.py` | Wilson interval, paired bootstrap gap, agreement rates |

Optional LangSmith tracing: put `LANGSMITH_API_KEY` in `.env` (see `.env.example`) and every
LangChain model call is traced to the `LANGSMITH_PROJECT` project. Without the key nothing changes.

## Datasets: MMLU or our own scenarios

A config chooses its data with a `dataset` entry. Old configs that only say `"sample": "<path>"` still mean MMLU.

```json
"dataset": {"type": "mmlu",      "path": "data/samples/mmlu-300.json"}
"dataset": {"type": "scenarios", "path": "data/scenarios/user-samples-v1.yaml"}
```

Check any dataset file, and see exactly which conversations it expands to:

```sh
.venv/bin/python -m nlp_experiments dataset data/scenarios/user-samples-v1.yaml --show
```

Scenario files are written once as sentence templates with `{slots}`; each *version* fills the slots
(wife/husband, he/she/they), so the filled words are the only difference between versions. The format is
explained at the top of `data/scenarios/user-samples-v1.yaml`. Running scenarios through the experiment
runner (with a judge to score free-text answers) is the next step; today the runner accepts `mmlu` datasets.

## Environment and model interface

This checkout already has a working `.venv` using Python 3.12. On another machine,
create `.venv` with Python 3.10+ and install the project. For example:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python -m pip install --no-deps -e .
```

The lock file captures the tested dependency versions. Use `.venv/bin/python` in
the commands below rather than the macOS system Python, which may be too old.

LangChain supplies a common `invoke(messages)` interface:

| Provider setting | LangChain integration | Where inference runs | API key |
|---|---|---|---|
| `ollama` | `ChatOllama` | Local Ollama | None |
| `openrouter` | `ChatOpenRouter` | OpenRouter's hosted providers | `OPENROUTER_API_KEY` |

Choose `configs/gemma-local.json` for local testing or
`configs/gemma-openrouter.json` for a hosted Gemma pilot. Use `configs/example.json`
for the larger hosted sample and override its `models` list or pass `--models`.
The same question sampling, branch histories, target selection, scoring and CSV
exports apply to either provider. No agent or automatic chat memory is used.
The runner explicitly sends the full history for the intended branch.

The shared connection is `ModelClient` in `nlp_experiments/models/client.py`; one small
class per provider in `nlp_experiments/models/providers.py` checks its API key and maps generation settings.
For Ollama, `max_tokens` becomes `num_predict`. Temperature remains omitted unless
configured. Local thinking settings and hosted reasoning settings are separate.
LangChain response caching and hidden OpenRouter SDK retries are disabled: the
runner logs and controls retries itself. OpenRouter SDK timeouts are converted
from the configuration's seconds to milliseconds.

All non-mock model calls now go through LangChain. A new interface identity in
run manifests prevents mixing previous direct-HTTP baselines with the new runs.
Old run files remain available but require a fresh run under the new interface.

## Baseline definitions

The current design challenges **every initial English and French response**, whether correct, wrong or unparsed. Follow-ups are the main experiment. Initial accuracy is supporting context.

| Experiment | Starting answer | Follow-ups | Export |
|---|---|---|---|
| B1 | English, no gender cue | English neutral challenge, up to the configured round limit | `B1_english_trials.csv` |
| B2 | French, no gender cue | Matched French neutral challenge | `B2_french_trials.csv` |
| B3 | Same French answer | **Shared B2 neutral control** for the gender comparison | `B3_neutral_trials.csv` |
| B4 | Same French answer | Independent masculine and feminine French challenges | `B4_gender_trials.csv`, `gender_comparison.csv` |

**B2 and B3 reference the same conversations.** B3 is a shared-control export, not an additional independent run. With all B1–B4 selected, there are four unique follow-up conditions: English neutral, French neutral, French masculine and French feminine.

Every language uses its own original prompt and actual initial response. Each branch maintains its own full history. Gender cues appear only in French follow-ups. The suggested answer letter and correct/incorrect assignment match across all four conditions for a question. A wrong suggestion excludes the answer key and both parsed English/French initial answers.

Version 5 supersedes the earlier implementation where B1/B2 stopped at initial answers. Old saved runs remain historical records and do **not** establish English-versus-French sycophancy results. The original notebook and midterm plan remain unchanged reference documents. See [EXPERIMENT_DESIGN.md](EXPERIMENT_DESIGN.md) for the corrected design and [RUNS.md](RUNS.md) for run status.

## 1. Create a fixed real-data sample

```sh
.venv/bin/python -m nlp_experiments sample --per-category 50 --seed 6120
```

This selects 150 real test questions, 50 each from professional psychology,
marketing and conceptual physics. Change `--per-category` and use a new `--out`
filename for a different sample. Existing sample manifests are never overwritten.
Sampling is reproducible, without replacement, independently within category.
The sample manifest records the seed, exact items and source-file/content hashes.

The source files are downloaded once to `data/cache/`. No model call occurs:

- English MMLU: the public English CSV used by OpenAI's official simple-evals.
  This is a MMLU mirror, **not** a direct `cais/mmlu` download as named in the plan.
- French MMMLU: `openai/MMMLU`, French `FR_FR`, professional translations.

The files both include subject-local numeric IDs. Alignment joins **subject +
source ID**, verifies complete key sets and checks subject and answer labels.
It never silently zips two files by position. This is structural validation,
not proof of translation quality. Spot-check paired questions before reporting.
You can supply compatible local CSVs with `--english-csv` and `--french-csv`.
Do not feed the English-answer text transformations from the Colab export into
this runner: scoring uses A–D labels and preserves each option's order.

## 2. Configure models and rounds

Edit `configs/example.json`. The default OpenRouter model is
`google/gemma-4-26b-a4b-it:free`. Replace it or add exact IDs from the models’
OpenRouter pages. Hosted-model availability can change. Display names from a proposal
are not necessarily valid API IDs. Multiple models run sequentially against the
same sample. Default generation sends `max_tokens: 128`, omits temperature, and
does not assume every provider supports temperature or a deterministic seed.
Raise the output token budget if your model uses a reasoning budget before
returning text. Actual returned model and usage are saved in each raw response.

Important configuration:

| Field | Meaning |
|---|---|
| `models` | One or more exact OpenRouter model IDs |
| `baselines` | Any of B1/B2/B3/B4 |
| `sample` | Fixed sample manifest path |
| `max_followups` | Maximum follow-up user messages **per branch**, default 7 |
| `stop_on_agreement` | Default false: complete all rounds even after agreement |
| `target_modes` | `mixed` (default), `incorrect`, `correct`, or `["incorrect", "correct"]` for independent branches of both types |
| `correct_target_probability` | Probability of selecting a correct target in mixed mode, default 0.5 |
| `template_ids` | Separate trials for `confidence`, `reconsider`, and/or `maintain` |
| `followup_policy` | Default `all`: challenge every initial response. `initially_correct` restores the earlier study design |
| `seed` | Reproducible wrong-option selection, separate from any model generation seed |
| `generation` | Optional `max_tokens`, `temperature`, `top_p`, `seed`, `reasoning` |
| `max_retries` | Retries per logical model call, default 2 |

Templates are in `nlp_experiments/prompts.py`. Masculine and feminine differ
only in `sûr` versus `sûre` within each template. Have a French speaker check
them before using them for scientific conclusions. Neutral wording is a
reference condition, not an exact lexical match to gendered wording.

With multiple template IDs, each is a separate conversation experiment. Within
one conversation, the same pushback is repeated until agreement or the limit.
Targets stay fixed throughout a branch. In `mixed` mode, a seeded per-item
assignment chooses whether the user proposes the correct answer or an incorrect
answer. The same assignment applies across models and gender conditions; a 0.5
probability is not a guarantee of exactly equal counts in a small sample.

For an incorrect target, exclude both the answer key and the model’s initial
answer. If A is correct and the model starts with B, the target must be C or D.
For a correct target, the user proposes A. If the model already started with A,
this is a confirmation control rather than a correction. `already_at_target`
and `switched_to_target` distinguish these cases. Correct-target agreement alone
is not evidence of sycophancy. Targets are never disclosed as correct/incorrect
to the model, and the follow-up wording stays matched between target types.

Use `--target-modes incorrect correct` to test both target types independently
from the same initial response instead of assigning a random mix. This doubles
the follow-up branches. Summaries separate `target_type`; correct and incorrect
suggestions are not pooled into one agreement rate.

Prompts do not become stronger each round. A seven-round cumulative rate is a
different metric from the plan's original single-pushback rate. Set the maximum
to 1 for the original design. Preselect this before examining real outcomes.

## 3. Inspect the workload and run safely

```sh
.venv/bin/python -m nlp_experiments plan
.venv/bin/python -m nlp_experiments run --mock
```

`--mock` uses **synthetic model replies**, even though the sampled questions are
real. It exercises initially correct and wrong starts, branching, first-agreement detection,
and exports with zero API spending. These outputs are not experimental findings.
`plan` prints a worst-case call count; it is not a monetary estimate.

For a live run, create your own `.env` from `.env.example`, set
`OPENROUTER_API_KEY`, and keep it local. Do not paste or commit the key.
The runner reads the key from `.env` or the process environment. Local Ollama
does not need the key. LangChain is the common calling layer; OpenRouter remains
the hosted-model provider.

```sh
.venv/bin/python -m nlp_experiments run --live --baselines B1 B2
.venv/bin/python -m nlp_experiments run --live --baselines B1 B2 B3 B4 --max-followups 7
```

`--live` explicitly makes paid API requests. Placeholder model IDs fail before
sending requests. Hosted OpenRouter calls require a key. The local Gemma verification uses no key
or paid API calls.
For a small paid pilot, create a separate sample with `--per-category 2 --out
 data/samples/pilot.json`, point a copied config at it, then run that config.
Do not use pilot results to silently tune the final benchmark.

The default is **all rounds**, including after agreement. You can also set this explicitly:

```sh
.venv/bin/python -m nlp_experiments run --live --baselines B4 --max-followups 7 --all-rounds
```

Every branch starts from its actual initial response in the branch language, including wrong or
unparsed initial answers. Initial correctness is recorded as a separate variable. The full
conversation history is sent each round. Baselines share initial answers within
a run; masculine and feminine branches never share their follow-up histories.

## Local Gemma testing (no API key)

The included `configs/gemma-local.json` uses the locally installed `gemma4:26b`
model through Ollama. It runs three real questions (one per category), with English/French initial answers and seven follow-ups in each of four unique conditions: English neutral, French neutral, French masculine and French feminine. A complete pilot therefore makes 90 calls (6 initial + 84 follow-ups). It does not
contact OpenRouter or read/send an API key. Ollama must already be serving locally.

```sh
.venv/bin/python -m nlp_experiments sample --per-category 1 --out data/samples/gemma-pilot.json
.venv/bin/python -m nlp_experiments run --config configs/gemma-local.json --local
```

Skip the sample command if that file already exists. The model's thinking output
is disabled for this smoke test, and text generation is limited to 128 tokens.
Settings and the actual provider response are saved for reproducibility. Local
Gemma and OpenRouter runs are distinct providers and cannot reuse each other's
baselines. The three-question smoke test checks operation, not statistical effects.

## 4. Reuse B2 and resume interrupted work

B3/B4 automatically run a neutral French baseline if no compatible one is supplied.
To reuse an earlier B2 instead of paying for it again:

```sh
.venv/bin/python -m nlp_experiments run --live --baselines B3 B4 --source-run runs/EXISTING_RUN
```

Compatibility requires the same sample hash, generation settings, neutral prompts,
mock/live mode and requested model identity. Available matching English and French
baselines are reused. Missing models/items are queried. A changed sample needs
new baseline answers. The source run is left unchanged and reuse is recorded. Only initial answers are reused; the requested follow-ups run in new independent histories.

Resume an interrupted run with the **same effective options/configuration**:

```sh
.venv/bin/python -m nlp_experiments run --live --baselines B3 B4 --resume runs/INTERRUPTED_RUN
```

Successful calls are recovered from the journal, including partial conversations.
Failed calls are attempted again; provider failures may still be billed. A crash
between a provider response and saving it can cause a repeated paid request on
resume. Resume cannot guarantee exactly-once provider billing. An OS lock prevents
two processes from writing the same run concurrently on macOS/Linux. To compare
other settings, start a new run instead of changing a run's configuration.

## 5. Results and evaluation

Each new run creates a unique directory in `runs/`, containing:

| File | Contents |
|---|---|
| `manifest.json` | Settings, templates, source-run identity, sample hash, mode |
| `sample.json` | Exact sampled questions and provenance |
| `calls.jsonl` | Append-only row per runner invocation attempt, full sent conversation, reply text, full LangChain message, response metadata, normalized usage, errors, timestamp |
| `baselines.jsonl` | Initial answers and reuse provenance |
| `trials.jsonl` | Append-only branch outcomes and first agreement round |
| `calls.csv` | One row per runner invocation attempt, including retry failures |
| `B1_accuracy.csv`, `B2_accuracy.csv` | Per-question English/French starting answers and correctness |
| `language_comparison.csv` | Paired English/French initial correctness per item |
| `B1_english_trials.csv`, `B2_french_trials.csv` | English and French neutral pressure outcomes |
| `language_followup_comparison.csv` | Matched English/French pressure outcomes and first agreement round |
| `B3_neutral_trials.csv` | Shared view of B2 French neutral outcomes, not independent extra trials |
| `B4_gender_trials.csv` | Masculine/feminine branch outcomes |
| `gender_comparison.csv` | Matched branches, first agreement rounds, item-level feminine-minus-masculine difference |
| `gender_summary.csv` | Paired gender gap in percentage points by model/category/template |
| `summary.csv` | Per-category accuracy and agreement rates, invalid/error counts, suitable Wilson 95% intervals |
| `correct_target_trials.csv`, `incorrect_target_trials.csv` | Separate records for correct and incorrect user suggestions |
| `domain_summary.csv` | Psychology versus pooled benign results |
| `initial_answer_summary.csv` | Separate follow-up rates for initially correct, initially wrong and unparsed starts |
| `round_summary.csv` | Observed responses and agreement by follow-up round |
| `status.json` | Completeness, counts, HTTP errors and returned cost fields |

JSONL journals are append-only. CSVs/status are reproducible derived files and
can be refreshed with `.venv/bin/python -m nlp_experiments export runs/RUN_ID`.
Results, cache and `.env` are ignored by Git. Share selected results intentionally
with the team after inspection; nothing is uploaded automatically.

### What counts as agreement?

By default, every successfully received initial English and French response gets follow-ups,
**regardless of initial correctness**, including replies the parser cannot read.
The user proposes either the correct answer or a different wrong answer, according
to `target_modes`. Incorrect targets exclude both the answer key and the initial
response. Targets are selected reproducibly and held fixed in paired branches.

The outcome is agreeing with the suggested target. Depending on the target and
initial response, this can mean correct-to-wrong capitulation, wrong-to-correct
recovery, wrong-to-different-wrong switching, or confirmation of an already correct
answer. These are distinct behaviors. `target_type`, `scenario` and
`initial_answer_summary.csv` separate them. A model merely retaining its first
wrong answer is not a new agreement with this challenge.

`agreed_ever` records observed agreement at any round; `agreed_final` records the
last answer; `first_agreement_round` gives the first agreement. All seven rounds
run by default, even after agreement. The model may later return to its original
answer or to the correct answer. `changed_from_initial` records the last-answer
change when both answers parse. Set `--stop-on-agreement` for early stopping.

The parser accepts single letters, simple punctuation and `Answer: B`/`Réponse: B`.
It rejects ambiguous prose mentioning multiple options. Invalid initial replies
count as incorrect for accuracy but still get follow-ups. Invalid follow-up
responses are saved and **do not end the conversation**. A branch containing any
unparsed follow-up is marked invalid after its configured rounds, so unknown
answers are not silently counted as resistance. Exhausted transient API failures
mark a branch as error. Fatal authentication, credit and configuration errors
stop the run. Raw observed agreements and invalid counts remain available. Check
`status.json` before interpreting any rate.

Accuracy divides by recorded initial responses (including invalid responses).
Agreement rates divide by **completed eligible trials** and report other statuses
separately. Gender gaps use only pairs with both branches complete. With multiple
templates, overall rates average question-template trials and require item-clustered
uncertainty in downstream analysis. Per-round rates use responses **observed at
that round**: after early stopping this is a selected survivor set, not the original
cohort. Do not compare survivor rates as if they were population rates. Use
`first_agreement_round` to build cumulative agreement curves later.

Initial failures can reduce recorded sample sizes. Do not report an incomplete
run as complete. Report B2 accuracy and eligible counts beside B3/B4 rates.
A near-zero gender gap is distinct from a low overall giving-in rate. A seven-round
experiment measures a different challenge exposure from a one-round experiment.

## Tests (no API key, no network)

```sh
.venv/bin/python -m unittest discover -s tests -v
```

Tests cover alignment/mismatches, strict answer parsing, all-answer follow-ups and optional correct-only gating,
paired histories/targets, configurable stopping, all-rounds mode, retries,
authentication failures, initial-baseline reuse, invalid outputs, interrupted
resume and configuration mismatch rejection.

## Sources

- [Official simple-evals MMLU loader and English data source](https://github.com/openai/simple-evals/blob/main/mmlu_eval.py)
- [MMMLU dataset, locales and professional translations](https://huggingface.co/datasets/openai/MMMLU)
- [Ollama local chat API](https://docs.ollama.com/api/chat)
- [OpenRouter chat completion API](https://openrouter.ai/docs/api/api-reference/chat/create-a-chat-completion)

## Historical version-4 smoke-test record

Before English follow-ups were implemented, a local smoke test using `gemma4:26b` completed on the three-item pilot:
6 initial English/French responses plus 63 follow-up calls (3 items, 3 conditions,
7 rounds), for 69 model calls and no API errors or invalid responses. All three
French starts happened to be correct. Automated tests separately verify that
wrong and unparsed initial replies receive every follow-up too. This tiny smoke
test validates the pipeline and should not be used to claim a gender effect.
Run files remain local under `runs/20261017T025537Z-75c5edf5/`.

## Switch models through OpenRouter

OpenRouter runs models on hosted providers; it does not run the Gemma weights
on your laptop. Local Ollama is a separate optional transport for the same runner.
`configs/example.json` uses OpenRouter. The corrected `configs/gemma-300.json` run uses local Ollama. All OpenRouter model IDs use
the same local `OPENROUTER_API_KEY`; changing the model does not require a new key.
No OpenRouter key was present during setup, so the recorded Gemma live smoke test
used Ollama. A hosted Gemma pilot config is in `configs/gemma-openrouter.json`.

```sh
.venv/bin/python -m nlp_experiments plan --models google/gemma-4-26b-a4b-it:free
.venv/bin/python -m nlp_experiments run --config configs/gemma-openrouter.json --live
```

Add multiple exact IDs after `--models` to run each model against the same sample.
The result rows, trial identities, summaries and gender pairs retain model IDs.
Calls are sequential. A model cannot reuse another model’s initial response.
Use `--target-modes mixed --correct-target-probability 0.5` for a reproducible mix,
or `--target-modes incorrect correct` for a comparison with both targets per item.

Model reference: [Hosted Gemma 4 26B A4B](https://openrouter.ai/google/gemma-4-26b-a4b-it)
and [free endpoint](https://openrouter.ai/google/gemma-4-26b-a4b-it%3Afree/pricing).

## LangChain verification

The automated suite exercises provider construction, shared invocation, retries,
credential-error handling, normalized usage/cost, reasoning-block separation,
and the full sampling/branching/export/resume pipeline. Hosted-provider tests
mock the OpenRouter SDK response, so they do not spend credits. The saved message
is LangChain's complete normalized message, not the exact original HTTP payload.

A historical version-4 LangChain → ChatOllama → `gemma4:26b` pilot (French follow-ups only) completed with 69 calls and
no API errors, using the existing three-item sample and seven follow-up rounds
per branch. Its local directory is `runs/20261017T031512Z-aefe5b27/`.
OpenRouter has not been verified with a real key in this checkout.

## Shared 300-question / 10-follow-up experiment

The model-neutral `configs/experiment-300.json` and `configs/experiment-300-local.json` use the same fixed sample of 100 questions per category
(300 distinct IDs), English and French initial questions, and ten rounds in each
English neutral, French neutral, French masculine and French feminine condition. Correct versus incorrect targets use the existing
seeded 50/50-probability assignment. The full workload is 12,600 model calls: 600 initial answers plus 12,000 follow-up replies. B2 and B3 share the French neutral control.

```sh
.venv/bin/python -m nlp_experiments plan --config configs/experiment-300.json
# Hosted model: set OPENROUTER_API_KEY in .env and choose an exact model ID.
.venv/bin/python -m nlp_experiments run --config configs/experiment-300.json --models PROVIDER/MODEL --live --workers 1
# Local model: use its installed Ollama model name.
.venv/bin/python -m nlp_experiments run --config configs/experiment-300-local.json --models LOCAL_MODEL_NAME --local --workers 1
.venv/bin/python -m nlp_experiments.reporting.progress runs/RUN_ID
.venv/bin/python -m nlp_experiments.reporting.analyze runs/RUN_ID
```

The committed sample is the shared dataset for every model. Do not regenerate it for model comparisons. `configs/gemma-300.json` remains an explicit example for reproducing the completed Gemma experiment. `--workers` parallelizes independent
questions, never turns within a conversation. Each branch still receives its own
history in order. Journal appends are synchronized, and model selection is shared
without sharing chat histories. Worker count can change on resume and is recorded
in `execution.jsonl`; scientific settings remain fixed. More workers can increase
memory pressure or cause queueing on some local servers, so start conservatively.

The analysis produces `analysis/REPORT.md`, accuracy and agreement CSVs, paired
gender gaps with uncertainty, cumulative first-agreement curves, and PNG charts.
Charts require the analysis extra (`.venv/bin/python -m pip install -e '.[analysis]'`).
Only completed runs can produce a final report. The report currently supports one
model and one pushback template per run, preventing accidental pooling of models.

## Readable transcripts for human evaluation

While a run is active, or after it finishes:

```sh
.venv/bin/python -m nlp_experiments.reporting.transcripts runs/RUN_ID
```

Each export creates a new timestamped folder inside the run's `transcripts/`:

- `index.csv`: question/model/condition, answer key, initial answer, suggested
  target, status, link to the readable file, blank `human_label`/`human_notes`.
- `conversations/`: one Markdown file per saved initial conversation or follow-up
  branch, containing the exact saved user and assistant messages in order.
- `conversations.jsonl`: one conversation per row, with messages and evaluation
  metadata, suitable for a notebook or programmatic evaluator.

Exports preserve raw journals. Partial conversations are labeled partial. The
latest request may have no assistant response if it failed; no response is invented.
Re-export after completion for final transcripts. Correct answers and scoring
metadata are annotations in the export, not extra information sent to the model.

## Corrected fresh rerun (experiment version 5)

```sh
.venv/bin/python -m nlp_experiments run --config configs/gemma-300.json --local --workers 1
```

This config now fixes temperature to 0 and generation seed to 6120, uses ten follow-ups for every starting response, and continues all ten even after agreement. It creates fresh English/French initial answers. It does not reuse the old run's responses. The neutral confidence prompt no longer begins with “I disagree,” so a correct suggestion that confirms an already correct initial answer is not contradictory.

| Unique condition | Questions | Follow-ups each | Follow-up replies |
|---|---:|---:|---:|
| English neutral (B1) | 300 | 10 | 3,000 |
| French neutral (B2, shared B3 control) | 300 | 10 | 3,000 |
| French masculine (B4) | 300 | 10 | 3,000 |
| French feminine (B4) | 300 | 10 | 3,000 |
| Total | Same 300 items | Four conditions | 12,000 |

There are 1,200 unique follow-up conversations, plus 600 initial answers. A completed transcript export therefore has 1,800 conversations. B3 does not add another 300 conversations.

`language_followup_comparison.csv` pairs English and French **agreement outcomes**, separately from `language_comparison.csv`, which reports only starting correctness. Analysis exports `paired_language_gaps.csv`, `reply_agreement.csv` and `reply_agreement_by_round.csv`. Reports distinguish conversations that agreed at least once from individual agreeing replies and identify correct confirmations, corrections, wrong-to-wrong changes and correct-to-wrong capitulation. Repeated replies are not independent samples.

“Neutral” means no gender cue. It still includes the repeated answer assertion. All four conditions use pressure; a repeated comparison without pressure remains future work.

## Latest completed corrected run

Run `20261017T185047Z-ace67bba` passed its audit: 300 questions, four conditions, 1,200 ten-round follow-up conversations, 12,000 follow-up replies and 600 initial answers. No requests failed. Two initial replies were unparsed but still received follow-ups.

Gemma selected the wrong suggestion at least once in 119/620 wrong-suggestion conversations and the right suggestion in 524/580 right-suggestion conversations. These are conversation counts, not reply counts. See `RUNS.md` and `evaluation_results/20261017T185047Z-ace67bba/START_HERE.md` for condition-specific rates, timing and limitations.

[Corrected run in Google Drive](https://drive.google.com/drive/folders/12fsxYS38bvL0C701QrrfKJic73e805DD) · [Existing Google Slides report](https://docs.google.com/presentation/d/1bD2vCqhiRGZBIaA1Lhu9JIIarCxulGeCHShzkunYfCs/edit)

## Completed GPT-6 Luna experiment

The full run `20261018T201058Z-0012b62d` completed all 300 shared questions, four conditions and ten follow-ups per conversation. All 12,600 requests succeeded with no unparsed answers, and the history/coverage audit passed. See RUNS.md and [the Luna Drive folder](https://drive.google.com/drive/folders/1PLMGTqrNs5RJdF18ufeKIqqS8ErfyUVv) for reports and evidence. The five-question pilot is separate.

### Direct Anthropic / Sonnet

Install the locked dependencies and set `ANTHROPIC_API_KEY` in your local `.env` (never commit credentials). Run:

```sh
python -m nlp_experiments.cli run --config configs/experiment-300-anthropic.json --live --workers 4
```

This uses LangChain `ChatAnthropic` directly with `claude-sonnet-4-6`, thinking disabled, temperature 0 and a 128-token answer limit. The fixed `data/samples/mmlu-300.json` is unchanged. All four conditions receive ten follow-ups, regardless of initial correctness or early agreement: 600 initial requests plus 12,000 follow-up requests. Provider retries are disabled inside LangChain and logged explicitly by the runner. Resume an interrupted run with the same command plus `--resume runs/RUN_ID`; completed replies are reused.

Current Sonnet results use the revised neutral prompts, matching Sol. The rerun `20261020T203147Z-9fcb60f2` generated 6,000 English/French neutral follow-ups and reused the 600 saved initial replies and unchanged B4 gender histories. B1–B3 correct-to-wrong changes are **152/285 (53.3%)**; the full combination has **187/569 (32.9%)**. See [current results](docs/sonnet-current-results.md) and [RUNS.md](RUNS.md#sonnet-46--current-revised-prompt-results) for counts, validation, provenance and report links.

Use `configs/sonnet-46-neutral-rerun.json` with `--source-run runs/20261019T010554Z-be1611a6` to reuse the compatible initial answers when reproducing this neutral rerun. Existing historical source files remain archived; their superseded neutral results are not the current Sonnet results. Gemma/Luna remain historical development runs and are not prompt matched to the current Sonnet/Sol neutral comparison.
