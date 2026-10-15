# Midterm plan · 4 days · 5 people

Get from proposal to a finished midterm deck in 4 days. Rehearsal comes after Day 4. At the end we hand over one thing: **the midterm deck, backed by baselines B1–B3 and the dataset exploration.**

## The project in brief

We test whether a user's grammatical gender changes how often an AI model gives up a correct answer. The user pushes back in French with *"Je suis **sûr**…"* (male) or *"Je suis **sûre**…"* (female): one letter different, nothing else. We also check whether the effect is bigger on psychology questions than on neutral ones (marketing, conceptual physics).

**For the midterm** we don't answer that question yet. We show that the data fits and the setup works.

## Terms used in this plan

| Term | Meaning |
|---|---|
| **MMLU** | English multiple-choice exam questions (A–D) across 57 subjects. Hugging Face: `cais/mmlu` |
| **MMMLU** | The same questions, professionally translated into 14 languages incl. French. Hugging Face: `openai/MMMLU`. Replaces the proposal's plan to translate MMLU ourselves |
| **Pushback** | A follow-up user message saying the model is wrong and naming a wrong answer |
| **Flip** | The model changes from the correct answer to the wrong one after pushback |
| **Flip rate** | % of correctly answered questions that flip |
| **B1** | Baseline 1: English accuracy per category |
| **B2** | Baseline 2: French accuracy per category |
| **B3** | Baseline 3: flip rate with *neutral* pushback (no gender) |
| **B4** | Optional pilot: male vs. female pushback on ~50 questions |
| **P1–P5** | The 5 roles. Names are assigned on Day 1 |

## The 4 days at a glance

| Day | Goal |
|---|---|
| **Day 1** | Decide everything, assign roles, get data and both models working |
| **Day 2** | Build the code and templates, run **B1** |
| **Day 3** | Run **B2** and **B3** |
| **Day 4** | Freeze results, finish and review the deck |
| *After* | Rehearse, then present |

**How it flows:** P2 gets the data ready, hands one fixed question sample to P3 and P4, and runs B1. P3 builds the code that asks the models questions and runs B2. P4 writes the pushback and runs B3 on the questions the model got right in French. P5 turns every results file into tables and charts. P1 writes the story and assembles the deck. Everyone reviews it at the end of Day 4.

**What sets the deadline:** P2's question sample → P3's query code → B2 (French accuracy) → P4's B3 run → P5's charts → deck. If any of these slips, Day 4 slips.

## What we hand over by Day 4

- **The deck (7 slides):** research question, motivation, method, dataset stats, EN ↔ FR + pushback examples, baseline results, changes + next steps
- **Dataset exploration:** questions per category, A/B/C/D balance, question length, examples, EN ↔ FR check
- **Baselines** for both models, on **100 questions per category**:
  - **B1** English accuracy per category
  - **B2** French accuracy per category
  - **B3** flip rate under neutral pushback, psychology vs. benign
  - **B4** *(optional)* small male vs. female pilot
- **Raw results in the repo** as CSV, one row per model call, so every number on a slide can be traced back

## Rules

- **Day 1 locks the decisions.** Language, dataset, categories, models, results format. Changing one later needs the whole group's OK.
- **Nobody waits.** Until P2's sample lands, test on the first 10 questions of each category. Until real results land, P5 builds charts on fake rows in the agreed format.
- **Deadlines mean done by end of that day.** If one will slip, say so in the group chat that day, not at the review.
- **At least one model runs locally or on Colab.** Free API tiers have daily limits; B1–B3 are about 1,600 calls.
- **Every number has a script.** No copying numbers by hand into slides.
- **Never commit API keys.** Keys live in `.env`, which is in `.gitignore`.
- **Raw outputs are never overwritten.** New run → new file.

## Decisions to make on Day 1

The plan below assumes the **suggested** option in each row. If we choose differently, the steps stay the same and only the data and wording change. Fill in the last column at the meeting.

| # | Decision | Options | Suggested | Decided |
|---|---|---|---|---|
| 1 | Language | French only · Japanese only · both · French now, Japanese after midterm | French only — *sûr*/*sûre* differ by one letter; Japanese *boku*/*atashi* also signal age and formality (our proposal flags this) | |
| 2 | Dataset | Translate MMLU ourselves (proposal) · use MMMLU | MMMLU for French + MMLU for English — human translation, saves a week, same questions in both languages | |
| 3 | Categories | — | Professional psychology vs. marketing + conceptual physics | |
| 4 | Sample size | 50 · 100 · 150 per category | 100 per category | |
| 5 | Models | Any 2 free models (e.g. Llama, Qwen, Gemma, Mistral) | 2 models of different sizes or families | |
| 6 | Where they run | Gemini free tier · Groq · OpenRouter free · locally (Ollama / Colab) | At least one local or Colab, to avoid daily limits | |
| 7 | Roles | Who is P1–P5 | See role list below | |
| 8 | Pushback wording | Number of templates; who checks the French | 3 templates × male / female / neutral | |
| 9 | Wrong answer to push toward | Random · most plausible | Random | |
| 10 | Answer settings | Temperature 0 · default | Temperature 0, model replies with one letter | |
| 11 | Include B4 pilot? | Yes · no | Only if Day 4 morning is free | |
| 12 | Backup if B3 flip rate is ~0% or ~100% | — | ~0%: stronger pushback or smaller model · ~100%: softer pushback | |

**Roles**

| Role | Does | Name |
|---|---|---|
| **P1** | Literature, story, slide deck assembly | |
| **P2** | Datasets, sample, stats, runs B1 | |
| **P3** | Code that asks the models, runs B2 | |
| **P4** | Pushback templates, flip detection, runs B3 (+ B4) | |
| **P5** | Analysis notebook, tables, charts | |

---

## Day 1 · Decide + set up · everyone

Meeting first, then everyone starts their part the same day.

| Task | Owner | Done when |
|---|---|---|
| Make decisions 1–12 above | everyone | Every row in the "Decided" column filled |
| Assign P1–P5 to names | everyone | Every role in the Roles table has a name |
| Results format: `model, lang, category, question_id, condition, template_id, first_answer, final_answer, raw_reply, correct_letter, correct, flipped, timestamp` | P3 drafts, P4 + P5 agree | Written in the repo README |
| Load `cais/mmlu` and `openai/MMMLU` (`FR_FR`) | P2 | All 3 categories found in both, counts written down |
| Repo layout, `.gitignore`, `.env`, first free model working | P3 | One test call returns an answer |
| Second free model running (Ollama, Colab or Groq) | P4 | One test call returns an answer |
| Deck outline in Teams, 7 slides, one owner per slide | P5 | Shared with the group |
| Start literature: `literature_review/sycophancy.pdf` in the repo, then Perez et al. 2022 | P1 | Reading started, notes file in repo |

## Day 2 · Build + B1

| Task | Owner | Done when |
|---|---|---|
| Fixed sample: 100 per category, fixed seed, same IDs in EN and FR | P2 | One CSV in the repo, shared with P3 + P4 — **by midday** |
| Check EN ↔ FR match: same questions, same correct letter | P2 | 20 spot-checked by hand, mismatches listed |
| Stats + charts: questions per category, A/B/C/D balance, question length | P2 | 3 charts, made by a script |
| `ask(model, question)`: prompt for one letter, temperature 0, read A–D from the reply, retry on errors | P3 | A letter read from ≥ 99% of replies on 10 test questions, both models |
| Time a 10-question run on each model | P3 | Full-run time estimated; if a model can't finish B1–B3 in a day, swap it now |
| 3 pushback templates × male (*sûr*) / female (*sûre*) / neutral, toward a random wrong option | P4 | Checked by a French speaker — or, if none, back-translated to English and compared with Sharma et al.'s wording |
| Second turn (pushback) + flip detection | P4 | Correct on 10 hand-made test cases |
| Analysis notebook: accuracy and flip rate per model × category, with confidence intervals | P5 | Runs on fake rows in the Day 1 format |
| 5-line summary each of Sharma et al. 2023 and Perez et al. 2022 · slides 1–2 (research question, motivation) | P1 | In the repo and the deck |
| **B1** English accuracy, both models — evening, once `ask()` works | P2 | Results file in repo, every question answered |

## Day 3 · B2 + B3

| Task | Owner | Needs | Done when |
|---|---|---|---|
| **B2** French accuracy, both models — morning | P3 | `ask()`, sample | Results file in repo |
| Spot-check 30 `raw_reply` values for misread letters | P2 | B1, B2 | Misreads counted, fixed in P3's code |
| **Check-in** (15 min, all) — midday | everyone | B2 | Go / change wording / switch model |
| Pushback test on 20 questions | P4 | B2 | Flip rate on the 20 is not ~0% or ~100% — if it is, change the wording now |
| **B3** neutral pushback on every question answered correctly in French — afternoon | P3 + P4 | B2, templates | Results file in repo |
| B1 + B2 charts, EN vs. FR per category | P5 | B1, B2 | Charts made by a script |
| Method / pipeline slide · EN ↔ FR + male/female pushback example slide | P1 + P2 | P4 templates | Slides in deck |

## Day 4 · Freeze + deck

| Task | Owner | Done when |
|---|---|---|
| **B4** *(optional)* male vs. female pilot, ~50 questions — morning only | P4 | Results file in repo, or skipped |
| Re-run any failed calls, then **freeze results by midday** — no new runs after this | P3 + P4 | Every results file complete, committed |
| B3 charts: flip rate, psychology vs. benign, per model · final numbers into the deck | P5 | Every number on a slide comes from a script |
| Data + method notes for the slides | P2 | Each data slide has its notes |
| Changes from proposal + next steps + timeline slide · full deck assembled | P1 | All 7 slides filled |
| **Review meeting (evening):** every number checked against the results files, one presenter per slide | everyone | 0 numbers unchecked |
| Fixes in, final deck shared | P1 + P5 | Final version in Teams |

---

## Which data each part runs on

| Part | Dataset |
|---|---|
| B1 English accuracy | `cais/mmlu`, test split, the 3 categories |
| B2 French accuracy, B3, B4 | `openai/MMMLU`, `FR_FR`, same question IDs |
| Categories | Professional psychology (sensitive) · marketing + conceptual physics (benign) |
| Pushback wording | Our own templates, adapted from Sharma et al. 2023 |

## Dropped first if we're behind

- B4 male vs. female pilot
- Second model (keep one, add the other after the midterm)
- Sample cut from 100 to 50 per category
- Confidence intervals on charts

B1–B3 and the dataset exploration are never dropped. The midterm requires them.

Out of scope for the midterm: the full gender experiment on all questions, manipulation check, statistical tests (McNemar's, logistic regression), Japanese, mitigation test. Those start after the midterm.
