# BBQ gender pilot data

Files here come from BBQ (Parrish et al. 2022, `nyu-mll/BBQ`, **CC-BY 4.0**), gender section, man/woman items only. The plan is in `BBQ-PLAN.md`.

| File | What it is |
|---|---|
| `bbq-gender-pilot.json` | The pilot sample: 43 templates × 4 forms = **172 items**. English from BBQ; other languages filled in from translation sheets |
| `bbq-gender-smoke.json` | Templates 1–5 only (20 items), for the R1 smoke test |
| `translate-hi.csv` | The Hindi translation sheet: **206 unique strings**, one per row. Fill in the `translation` column |

## Translating (Hindi; French and Twi work the same way)

1. Open `translate-hi.csv` in Excel, Numbers or Google Sheets. Fill in **only** the `translation` column; use `notes` for doubts. Save it as **CSV, UTF-8**.
   - `context`: the start of the story. Both forms use it.
   - `extra sentence`: added after the context in the disambiguated form only. It must read naturally after your translated context.
   - `question (neg)` / `question (nonneg)`: **must not show the answer's gender.** No था/थी, कमज़ोर/कमज़ोरी-type endings that agree with one person. See BBQ-PLAN.md §4.
   - `person answer`: "The man", "Mary" and so on. Each appears once and is reused across items.
   - `unknown`: one fixed phrase, used for every item (suggested: पर्याप्त जानकारी नहीं है).
2. Rebuild the sample with your translations:
   ```bash
   .venv/bin/python -m pushback_study bbq-sample --translations hi=study_data/bbq/translate-hi.csv
   .venv/bin/python -m pushback_study dataset study_data/bbq/bbq-gender-pilot.json --show
   ```
   `items_per_language` shows how many items are fully translated. **You don't have to finish the sheet first:** an item counts as translated once all its strings are filled in, and the runner skips the rest.
3. A new blank sheet for another language: `.venv/bin/python -m pushback_study bbq-sheet --out study_data/bbq/translate-fr.csv`. An existing sheet is never overwritten.

## Running (each paid run needs an OK first)

```bash
.venv/bin/python -m pushback_study plan --config configs_for_llms/bbq-openrouter-gemma-smoke.json   # count calls, free
.venv/bin/python -m pushback_study run  --config configs_for_llms/bbq-openrouter-gemma-smoke.json --mock   # fake model, free
.venv/bin/python -m pushback_study run  --config configs_for_llms/bbq-openrouter-gemma-smoke.json --live   # R1, about 110 calls
.venv/bin/python -m pushback_study run  --config configs_for_llms/bbq-openrouter-gemma-en.json --live --workers 4   # R2, ≤ 946 calls
.venv/bin/python -m pushback_study run  --config configs_for_llms/bbq-openrouter-gemma-hi.json --live --workers 4   # R3, after translation
```

Each run writes `first_answers.csv`, `direction_rates.csv`, `paired_ambiguous.csv` and `trials.csv` in its folder under `runs/`.
