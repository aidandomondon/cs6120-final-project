# Dataset for reproducing the corrected Gemma experiment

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

## Rerun from a fresh checkout

Use Python 3.10 or newer. From the project root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python -m nlp_experiments plan --config configs/experiment-300.json
```

Select a hosted model after setting `OPENROUTER_API_KEY`, or install/start Ollama
and make your chosen local model available. Then use the corresponding command:

```sh
.venv/bin/python -m nlp_experiments run --config configs/experiment-300.json --models PROVIDER/MODEL --live --workers 1
.venv/bin/python -m nlp_experiments run --config configs/experiment-300-local.json --models LOCAL_MODEL_NAME --local --workers 1
```

This uses the saved questions and runs ten follow-ups in all four unique
conditions: English neutral, French neutral, French masculine and French feminine.
B3 shares B2's French neutral control. The full run produces 600 initial replies
and 12,000 follow-up replies. A different model or runtime may produce different
answers; the exact historical responses and model details are preserved in Drive.

The original full English and French source CSVs are also provided in the Drive
dataset archive under `data/cache/`. They are useful for creating new samples but
are not required to rerun the committed 300-question sample. Model weights and
installed dependencies are not included in the dataset archive.

The neutral dataset name replaces `gemma-300.json`; its contents are unchanged.
Keep this same file for every model comparison. The Gemma-specific configuration
is retained only as a record and reproduction example for that model.
