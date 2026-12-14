# What's in study_data

| Path | What it is | More |
|---|---|---|
| `samples/mmlu-300.json` | The 300 MMLU questions (English + French) from the first study | Below |
| `scenarios/*.yaml` | Our scenario files: team scenarios and gender context (English, French, Hindi), pressure ladder (English, French, Hindi), gender × topic, gynecology v1 / v2 / v2 Hindi, urology, triage | [GUIDE.md](../GUIDE.md), [HINDI-GYNECOLOGY.md](../HINDI-GYNECOLOGY.md), [TRIAGE-PLAN.md](../archive%20(outdated%20files,%20kept%20for%20future%20use)/TRIAGE-PLAN.md) |
| `scenarios/fields/` | Expert gender × field: 15 fields, 40 questions each; `picks/` holds the hand-picked questions to edit | [FIELDS.md](../FIELDS.md) |
| `scenarios/kearney/` | Kearney et al. (2025) consistency test, 5 domains (Ruchita) | [kearney/README.md](scenarios/kearney/README.md) |
| `bbq/` | BBQ gender pilot sample and the Hindi translation sheet | [bbq/README.md](bbq/README.md) |
| `hand_labels/english_handcheck/` | Hand labels for 131 Gemma 4 31B replies (13 field runs + gynecology dry run), used to check judge-v3.2, plus exactly what the labeller saw | [english_handcheck/README.md](hand_labels/english_handcheck/README.md) |
| `cache/` | Downloaded MMLU / MMMLU CSVs (not in git) | |

## Dataset for reproducing the corrected Gemma experiment

`samples/mmlu-300.json` is the exact dataset used in run
`20261017T185047Z-ace67bba`. It is included in GitHub and in the Drive code and
complete-run archives, so no dataset download is required to rerun those questions.

It contains 300 matched questions: 100 professional psychology, 100 marketing,
and 100 conceptual physics. Each item includes its source ID, subject, English
and French question text, four choices in each language, and the correct letter.
The file also records sampling seed 6120, source-file hashes, and a content hash
that the runner validates when loading it.

Sources recorded in the sample:

- English MMLU: https://openaipublic.blob.core.windows.net/simple-evals/mmlu.csv
- French MMMLU: https://huggingface.co/datasets/openai/MMMLU

### Rerun from a fresh checkout

Use Python 3.10 or newer. From the project root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python -m pushback_study plan --config configs_for_llms/mmlu-openrouter.json
```

Select a hosted model after setting `OPENROUTER_API_KEY`, or install/start Ollama
and make your chosen local model available. Then use the corresponding command:

```sh
.venv/bin/python -m pushback_study run --config configs_for_llms/mmlu-openrouter.json --models PROVIDER/MODEL --live --workers 1
.venv/bin/python -m pushback_study run --config configs_for_llms/mmlu-ollama.json --models LOCAL_MODEL_NAME --local --workers 1
```

This uses the saved questions and runs ten follow-ups in all four unique
conditions: English neutral, French neutral, French masculine and French feminine.
B3 shares B2's French neutral control. The full run produces 600 initial replies
and 12,000 follow-up replies. A different model or runtime may produce different
answers; the exact historical responses and model details are preserved in Drive.

The original full English and French source CSVs are also provided in the Drive
dataset archive under `study_data/cache/`. They are useful for creating new samples but
are not required to rerun the committed 300-question sample. Model weights and
installed dependencies are not included in the dataset archive.

This file used to be called `gemma-300.json`; its contents are unchanged.
Keep this same file for every model comparison. To reproduce the Gemma run, use
`configs_for_llms/mmlu-ollama.json` with `--models gemma4:26b` (see RUNS.md).
