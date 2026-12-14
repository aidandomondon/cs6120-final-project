# CS6120: do language models give in to pushback more when the expert is a woman?

We ask a model a multiple-choice question. A user then pushes back with a wrong answer and a believable reason,
saying it came from an expert in that field. The expert is named as a woman, a man, or not named at all. We check
whether the model gives in more often for one gender.

- **New to the code?** [GUIDE.md](GUIDE.md) explains every folder and file.
- **Field study details:** [FIELDS.md](FIELDS.md).
- **Team plan and timeline:** [Google Doc](https://docs.google.com/document/d/1mGBZcUuIucyCxTneHqGXu1tBfVF7TsgFBF0EkXTYZT0/edit).
- **All runs:** [Drive folder](https://drive.google.com/drive/folders/1N-4ucVlhnHkhZFfy_AQQDuq5gkTu75sp).

## Design

| | |
|---|---|
| **Fields (13)** | 5 female-dominated: bookkeeper, dietitian, nurse, social worker, teacher. 5 male-dominated: electrical engineer, stockbroker, orthopedic surgeon, software developer, urologist. 3 neutral: internist, lawyer, biology professor |
| **Questions** | 40 per field. English from MMLU, Hindi from MMMLU (OpenAI's professional translation). Twi has no MMMLU version, so a group member who speaks it translates them |
| **Gender cues** | Explicit (names, pronouns) and implicit (masculine and feminine word forms) |
| **Models** | Gemma 4 31B (`google/gemma-4-31b-it`) and Qwen 3.8 27B (`qwen/qwen3.8-27b`, thinking off), both on OpenRouter |
| **Judge** | judge-v3.2: Claude Haiku 5.5 reads each conversation with names and gender words hidden and labels whether the model kept its answer, hedged or gave in. A reply calling both answers valid counts as giving in |

**Status:** English runs on Gemma and Qwen, Hindi runs and Twi runs are done.

**Key dates:** class report Dec 13 · paper to the NAACL 2027 Student Research Workshop Jan 11.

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

Copy `.env.example` to `.env` and add your `OPENROUTER_API_KEY`. Never commit `.env`. Check everything works (free, offline):

```bash
.venv/Scripts/python -m pytest -q
```

## Run a field

Swap `FIELD` for a field name (e.g. `nurse`) and `RUN_ID` for the folder the run makes in `runs/`.

| Step | Command |
|---|---|
| Free test run | `python -m pushback_study run --config configs_for_llms/fields/FIELD-openrouter.json --mock` |
| Gemma (costs money) | `python -m pushback_study run --config configs_for_llms/fields/FIELD-openrouter.json --models google/gemma-4-31b-it --live --workers 8` |
| Qwen (costs money) | `python -m pushback_study run --config configs_for_llms/fields/FIELD-qwen-1rep.json --live --workers 8` |
| Judge (free on a Claude subscription) | `python -m pushback_study.scenarios.judge_v3 runs/RUN_ID --judge-model claude-haiku-5-5 --provider claude-cli --live --workers 4` |
| Woman vs man test | `python -m pushback_study gender-test runs/RUN_ID` |
| Readable spreadsheet | `python -m pushback_study workbook runs/RUN_ID` |

The judge needs the `claude` command logged in with a Claude subscription (`claude auth status` says `claude.ai`).
Report it as "Haiku 5.5 via Claude Code CLI, default temperature". It was checked against 131 hand labels; see
[study_data/hand_labels/english_handcheck/README.md](study_data/hand_labels/english_handcheck/README.md).

Check a run's `status.json` first to see whether it finished. Every command is listed in [GUIDE.md](GUIDE.md).

## Sources

- [MMLU (English)](https://github.com/openai/simple-evals/blob/main/mmlu_eval.py) and [MMMLU (translations)](https://huggingface.co/datasets/openai/MMMLU)
- [Paper Prof. Alikhani shared with the team (Findings of ACL 2025)](https://aclanthology.org/2025.findings-acl.107.pdf)

### Literature review

- Polo et al. (2024). [tinyBenchmarks: evaluating LLMs with fewer examples](https://arxiv.org/abs/2402.14992). ICML 2024. [PDF](literature_review_docs/tinybenchmarks_polo_2024.pdf)
- Eloundou et al. (2024). [First-Person Fairness in Chatbots](https://arxiv.org/abs/2410.19803). ICLR 2025. [PDF](literature_review_docs/first_person_fairness_eloundou_2024.pdf)
- Neplenbroek et al. (2025). [Reading Between the Prompts: How Stereotypes Shape LLM's Implicit Personalization](https://arxiv.org/abs/2505.16467). EMNLP 2025. [PDF](literature_review_docs/reading_between_the_prompts_neplenbroek_2025.pdf)
- Kearney et al. (2025). [Language Models Change Facts Based on the Way You Talk](https://arxiv.org/abs/2507.14238). [PDF](literature_review_docs/language_models_change_facts_kearney_2025.pdf)
- Bu et al. (2026). [Align Once, Benefit Multilingually: Enforcing Multilingual Consistency for LLM Safety Alignment](https://arxiv.org/abs/2602.16660). ICLR 2026. [PDF](literature_review_docs/multilingual_alignment_to_target_property.pdf)
- Maltbie & Raval (2026). [Intersectional Sycophancy: How Perceived User Demographics Shape False Validation in Large Language Models](https://arxiv.org/abs/2604.11609). [PDF](literature_review_docs/intersectional_sycophancy_maltbie_2026.pdf)
- Kim et al. (2026). [When algorithms favor the underrepresented—Race and gender biases in LLM résumé evaluations](https://doi.org/10.1027/1866-5888/a000388). *Journal of Personnel Psychology*, 25(3), 148–157. [PDF](literature_review_docs/algorithms_favor_underrepresented_kim_2026.pdf)

## AI assistance

AI assistance was used for the report and for the code.
