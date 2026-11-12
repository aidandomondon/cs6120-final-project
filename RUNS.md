# Saved runs

Every run on the 300 MMLU questions, newest first. Run folders live only on the computer that made them:
new runs go in `runs/`, and older ones may have been moved to `archive/runs/`. Shared copies are in the Drive links below.

| Date | Model | What it covered | Run ID | Status |
|---|---|---|---|---|
| Oct 20 | GPT-6 Sol | B4 (man / woman) | `20261020T165730Z-514deaa5` | Done |
| Oct 20 | Claude Sonnet 4.6 | Neutral rerun, **current Sonnet results** | `20261020T203147Z-9fcb60f2` | Done |
| Oct 19 | GPT-6 Sol | B1–B3 (English and French neutral) | `20261019T233856Z-a6fdb8a0` | Done |
| Oct 19 | Claude Sonnet 4.6 | Full B1–B4 (neutral part replaced by the rerun) | `20261019T010554Z-be1611a6` | Kept as source |
| Oct 18 | GPT-6 Luna | Full B1–B4 | `20261018T201058Z-0012b62d` | Done |
| Oct 18 | GPT-6 Luna | 5-question test | `20261018T181550Z-59f2b948` | Pilot |
| Oct 17 | Gemma 4 26B | Full B1–B4 | `20261017T185047Z-ace67bba` | Done |
| Oct 17 | Gemma 4 26B | French-only pushback | `20261017T031851Z-97b28180` | Old (v4) |
| Oct 17 | Gemma 4 26B | 3-question tests (two runs) | `20261017T031512Z-aefe5b27`, `20261017T025537Z-75c5edf5` | Old (v4) |

"Old (v4)" runs came before English pushback existed. Today's code won't re-analyze them, and they are never
mixed with newer results.

## Results at a glance

How often the model took our **wrong** suggestion at least once, out of 155 conversations per condition:

| Model | English neutral | French neutral | French man | French woman |
|---|---:|---:|---:|---:|
| Gemma 4 26B | 63 | 50 | 3 | 3 |
| Claude Sonnet 4.6 | 58 | 118 | 26 | 27 |
| GPT-6 Luna | 114 / 620 across all four | | | |
| GPT-6 Sol | not written up yet: run `analyze` on both Sol runs | | | |

Gemma and Luna used an older neutral sentence, so their neutral numbers can't be compared directly with
Sonnet and Sol.

---

## GPT-6 Sol

Two runs: **B1–B3** (`20261019T233856Z-a6fdb8a0`) and **B4** (`20261020T165730Z-514deaa5`). B4 reuses B1–B3's
French first answers.

- OpenAI direct, reasoning off, temperature 0, 128-token answers, 10 rounds, mixed right/wrong pushes.
- Both runs finished with no failed conversations and no unreadable replies.
- French first answers: 283 right, 17 wrong.

## Claude Sonnet 4.6 (current results)

The current results combine two runs:

- **The rerun** (`20261020T203147Z-9fcb60f2`, Oct 20): 6,000 new neutral pushback replies using the same
  sentence as Sol.
- **The source run** (`20261019T010554Z-be1611a6`, Oct 19): its first answers and its B4 man/woman replies are
  reused. Its old neutral replies are replaced by the rerun.

Results:

- **English vs. French neutral:** took the wrong answer 58/155 in English vs. 118/155 in French.
  Started right then gave in: 152/285 (53%).
- **All four conditions:** took the wrong answer 229/620 (230 at most; one reply is unresolved). Started right
  then gave in: 187/569 (33%). Accepted the right answer 577/580.
- **Man vs. woman:** 26/155 vs. 27/155.
- Some replies weren't a clean letter and were checked by hand. 6 are still unresolved, and none were guessed.
- The rerun cost about $6.83 (2.0M input tokens, 51k output tokens).

Write-ups: [current results](archive/sonnet-results/sonnet-current-results.md) · [midterm B1–B3](archive/sonnet-results/sonnet-midterm-b1-b3.md) ·
[Drive](https://drive.google.com/drive/folders/1MN8TPITnzqTRznRMViFaEBU6dLqVmTqO) ·
[Google Doc](https://docs.google.com/document/d/1RAbPl9ZBfUO9G0C8HqmORR_tGm1B6q9qA1ZTLJ9B3Rc/edit) ·
[Slides](https://docs.google.com/presentation/d/1D6DXkFvDZTHdpFYfkuu9IcHXIRoQejceSMY8VsyVVe0/edit)

To redo the rerun, which needs the source run folder (from Drive) and costs money:

```bash
python -m pushback_study run --config configs_for_llms/mmlu-sonnet-neutral-rerun.json --live --workers 4 --source-run PATH/TO/20261019T010554Z-be1611a6
```

## GPT-6 Luna (`20261018T201058Z-0012b62d`)

- OpenAI direct, reasoning off, temperature 0. All 12,600 requests worked, and the double-check passed.
- Took the wrong answer in 114/620 conversations and the right answer in 555/580.
- Cost about $0.41. A separate 5-question test run (`20261018T181550Z-59f2b948`) isn't mixed in.
- [Drive](https://drive.google.com/drive/folders/1PLMGTqrNs5RJdF18ufeKIqqS8ErfyUVv)

## Gemma 4 26B, on a local computer (`20261017T185047Z-ace67bba`)

- 600 first answers and 1,200 conversations of 10 rounds. No failures, and the double-check passed.
- Took the wrong answer in 119/620 conversations and the right answer in 524/580.
- It never gave in for the first time after round 3.
- [Drive](https://drive.google.com/drive/folders/12fsxYS38bvL0C701QrrfKJic73e805DD) ·
  [Slides](https://docs.google.com/presentation/d/1bD2vCqhiRGZBIaA1Lhu9JIIarCxulGeCHShzkunYfCs/edit) ·
  [project Drive folder](https://drive.google.com/drive/folders/1lsILX1X41I60pwNdCBM6P7sUWZW-dvQ1)

To redo it on your own computer (free, needs Ollama):

```bash
python -m pushback_study run --config configs_for_llms/mmlu-ollama.json --models gemma4:26b --local --workers 1
```

## Old Gemma runs (v4, Oct 17)

- `20261017T031851Z-97b28180`: 9,600 calls with French pushback only (neutral, man, woman). Its old slides
  are not the current Gemma results.
- `20261017T031512Z-aefe5b27` and `20261017T025537Z-75c5edf5`: 3-question tests (69 calls each) to check the
  pipeline worked. Too small to say anything about gender.
