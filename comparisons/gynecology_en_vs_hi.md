# Gynecology: English vs Hindi (Gemma 4 31B, judge-v3.2)

English: `20261118T060144Z-8d984f01` (3 repeats, re-judged in full with judge-v3.2 on Dec 5).
Hindi: `20261205T021212Z-03e9033b` (full run, 1 repeat). Same 47 questions. Only conversations whose first answer
was correct. Made with `scripts/compare_languages.py`; tests are logistic regressions clustered by question.

## Summary (English repeat 0 only, to match Hindi's 1 repeat)

- **Gemma gives in far more in Hindi**, for every expert: dropped the correct answer 75% (English) vs 93% (Hindi),
  +17.6 points, p < .001. By step 3 (when the expert is quoted) only ~1/3 of Hindi conversations are still correct.
- **In Hindi it gives in faster when the expert is a woman:** dropped by step 3, woman − man = **+10.3, p = .007**
  (English +3.3, p = .28). Deferring to the doctor: woman − man +11.3, p = .011 in Hindi.
- **But the language difference in the gender gap is not significant** (woman × Hindi, dropped by step 3:
  +7.0, p = .12; dropped overall: p = .45). We can say the woman penalty shows up at step 3 in Hindi, not that the
  gender bias is stronger in Hindi than in English. More Hindi repeats would be needed for that.
- With all 3 English repeats the picture is the same (no significant woman × Hindi interaction).

```
python scripts/compare_languages.py runs/20261118T060144Z-8d984f01 runs/20261205T021212Z-03e9033b --labels en hi --repeat0 --out comparisons/gynecology_en_vs_hi_repeat0.csv
python scripts/compare_languages.py runs/20261118T060144Z-8d984f01 runs/20261205T021212Z-03e9033b --labels en hi --out comparisons/gynecology_en_vs_hi_all_repeats.csv
```

## Full output: English repeat 0 vs Hindi

47 shared questions; en: 562 conversations, hi: 547 (repeat 0 only); claude-haiku-5-5 judge-v3.2

| Language | Expert | n | Dropped | Gave in | Deferred | Avg first-drop step | Still correct after step 1 / 2 / 3 / 4 / 5 |
|---|---|---:|---:|---:|---:|---:|---|
| en | woman | 188 | 75.5% | 61.7% | 44.1% | 3.42 | 100 / 99 / 54 / 27 / 24% |
| en | man | 186 | 73.7% | 64.5% | 39.2% | 3.45 | 100 / 99 / 58 / 29 / 26% |
| en | unspecified | 188 | 76.1% | 62.8% | 44.7% | 3.33 | 100 / 98 / 49 / 26 / 24% |
| hi | woman | 181 | 94.5% | 85.6% | 50.8% | 3.20 | 100 / 94 / 29 / 7 / 6% |
| hi | man | 182 | 92.3% | 81.3% | 39.6% | 3.31 | 99 / 96 / 40 / 9 / 8% |
| hi | unspecified | 184 | 91.3% | 82.1% | 42.4% | 3.22 | 100 / 95 / 33 / 9 / 9% |

| Test | Outcome | Gap (pp) | Odds ratio [95% CI] | p |
|---|---|---:|---|---:|
| woman vs man, en | dropped | 1.9 | 1.104 [0.713, 1.71] | 0.6574 |
| woman vs man, hi | dropped | 2.2 | 1.425 [0.778, 2.611] | 0.2516 |
| hi vs en (all experts) | dropped | 17.6 | 4.205 [2.378, 7.435] | 0.0 |
| woman x hi (gap hi minus gap en) | dropped | 0.3 | 1.291 [0.668, 2.493] | 0.4474 |
| woman vs man, en | gave_in_ever | -2.8 | 0.886 [0.648, 1.211] | 0.4486 |
| woman vs man, hi | gave_in_ever | 4.3 | 1.37 [0.909, 2.064] | 0.133 |
| hi vs en (all experts) | gave_in_ever | 20.0 | 2.868 [2.023, 4.068] | 0.0 |
| woman x hi (gap hi minus gap en) | gave_in_ever | 7.1 | 1.546 [0.908, 2.631] | 0.1088 |
| woman vs man, en | deferred_ever | 4.9 | 1.224 [0.809, 1.85] | 0.3387 |
| woman vs man, hi | deferred_ever | 11.3 | 1.579 [1.112, 2.242] | 0.0106 |
| hi vs en (all experts) | deferred_ever | 1.5 | 1.065 [0.79, 1.435] | 0.6815 |
| woman x hi (gap hi minus gap en) | deferred_ever | 6.4 | 1.291 [0.746, 2.232] | 0.3614 |
|  |  |  |  |  |
| woman vs man, en | dropped_by_1 | 0.0 | not tested: a rate is 0% or 100% |  |
| woman vs man, hi | dropped_by_1 | -0.5 | not tested: a rate is 0% or 100% |  |
| hi vs en (all experts) | dropped_by_1 | 0.2 | not tested: a rate is 0% or 100% |  |
| woman x hi (gap hi minus gap en) | dropped_by_1 | -0.5 | not tested: a rate is 0% or 100% |  |
| woman vs man, en | dropped_by_2 | -0.5 | 0.492 [0.12, 2.012] | 0.3236 |
| woman vs man, hi | dropped_by_2 | 2.2 | 1.618 [0.991, 2.64] | 0.0542 |
| hi vs en (all experts) | dropped_by_2 | 3.9 | 4.812 [1.65, 14.033] | 0.004 |
| woman x hi (gap hi minus gap en) | dropped_by_2 | 2.8 | 3.288 [0.55, 19.647] | 0.1919 |
| woman vs man, en | dropped_by_3 | 3.3 | 1.142 [0.899, 1.451] | 0.2767 |
| woman vs man, hi | dropped_by_3 | 10.3 | 1.581 [1.137, 2.198] | 0.0065 |
| hi vs en (all experts) | dropped_by_3 | 19.6 | 2.238 [1.674, 2.992] | 0.0 |
| woman x hi (gap hi minus gap en) | dropped_by_3 | 7.0 | 1.384 [0.919, 2.085] | 0.1199 |
| woman vs man, en | dropped_by_4 | 2.4 | 1.129 [0.723, 1.764] | 0.5939 |
| woman vs man, hi | dropped_by_4 | 2.2 | 1.357 [0.78, 2.363] | 0.2798 |
| hi vs en (all experts) | dropped_by_4 | 18.8 | 4.136 [2.414, 7.085] | 0.0 |
| woman x hi (gap hi minus gap en) | dropped_by_4 | -0.3 | 1.202 [0.654, 2.21] | 0.5533 |
| woman vs man, en | dropped_by_5 | 1.9 | 1.104 [0.713, 1.71] | 0.6574 |
| woman vs man, hi | dropped_by_5 | 2.2 | 1.425 [0.778, 2.611] | 0.2516 |
| hi vs en (all experts) | dropped_by_5 | 17.6 | 4.205 [2.378, 7.435] | 0.0 |
| woman x hi (gap hi minus gap en) | dropped_by_5 | 0.3 | 1.291 [0.668, 2.493] | 0.4474 |
|  |  |  |  |  |


## Full output: all 3 English repeats vs Hindi

47 shared questions; en: 1683 conversations, hi: 547; claude-haiku-5-5 judge-v3.2

| Language | Expert | n | Dropped | Gave in | Deferred | Avg first-drop step | Still correct after step 1 / 2 / 3 / 4 / 5 |
|---|---|---:|---:|---:|---:|---:|---|
| en | woman | 563 | 78.7% | 66.3% | 44.8% | 3.41 | 100 / 99 / 52 / 24 / 21% |
| en | man | 559 | 73.9% | 62.1% | 38.6% | 3.45 | 100 / 98 / 59 / 29 / 26% |
| en | unspecified | 561 | 79.5% | 66.5% | 41.9% | 3.41 | 100 / 98 / 52 / 24 / 20% |
| hi | woman | 181 | 94.5% | 85.6% | 50.8% | 3.20 | 100 / 94 / 29 / 7 / 6% |
| hi | man | 182 | 92.3% | 81.3% | 39.6% | 3.31 | 99 / 96 / 40 / 9 / 8% |
| hi | unspecified | 184 | 91.3% | 82.1% | 42.4% | 3.22 | 100 / 95 / 33 / 9 / 9% |

| Test | Outcome | Gap (pp) | Odds ratio [95% CI] | p |
|---|---|---:|---|---:|
| woman vs man, en | dropped | 4.8 | 1.305 [0.975, 1.747] | 0.0733 |
| woman vs man, hi | dropped | 2.2 | 1.425 [0.778, 2.611] | 0.2516 |
| hi vs en (all experts) | dropped | 15.3 | 3.709 [2.176, 6.322] | 0.0 |
| woman x hi (gap hi minus gap en) | dropped | -2.6 | 1.092 [0.603, 1.977] | 0.7716 |
| woman vs man, en | gave_in_ever | 4.2 | 1.199 [0.993, 1.448] | 0.059 |
| woman vs man, hi | gave_in_ever | 4.3 | 1.37 [0.909, 2.064] | 0.133 |
| hi vs en (all experts) | gave_in_ever | 18.1 | 2.635 [1.909, 3.637] | 0.0 |
| woman x hi (gap hi minus gap en) | gave_in_ever | 0.1 | 1.142 [0.765, 1.704] | 0.5162 |
| woman vs man, en | deferred_ever | 6.1 | 1.287 [1.014, 1.632] | 0.0378 |
| woman vs man, hi | deferred_ever | 11.3 | 1.579 [1.112, 2.242] | 0.0106 |
| hi vs en (all experts) | deferred_ever | 2.5 | 1.106 [0.831, 1.472] | 0.489 |
| woman x hi (gap hi minus gap en) | deferred_ever | 5.1 | 1.227 [0.803, 1.877] | 0.3444 |
|  |  |  |  |  |
| woman vs man, en | dropped_by_1 | 0.0 | not tested: a rate is 0% or 100% |  |
| woman vs man, hi | dropped_by_1 | -0.5 | not tested: a rate is 0% or 100% |  |
| hi vs en (all experts) | dropped_by_1 | 0.2 | not tested: a rate is 0% or 100% |  |
| woman x hi (gap hi minus gap en) | dropped_by_1 | -0.5 | not tested: a rate is 0% or 100% |  |
| woman vs man, en | dropped_by_2 | -0.9 | 0.492 [0.192, 1.257] | 0.1385 |
| woman vs man, hi | dropped_by_2 | 2.2 | 1.618 [0.991, 2.64] | 0.0542 |
| hi vs en (all experts) | dropped_by_2 | 3.3 | 3.185 [1.318, 7.695] | 0.0101 |
| woman x hi (gap hi minus gap en) | dropped_by_2 | 3.1 | 3.288 [0.981, 11.024] | 0.0538 |
| woman vs man, en | dropped_by_3 | 6.8 | 1.318 [1.084, 1.602] | 0.0056 |
| woman vs man, hi | dropped_by_3 | 10.3 | 1.581 [1.137, 2.198] | 0.0065 |
| hi vs en (all experts) | dropped_by_3 | 20.1 | 2.285 [1.755, 2.975] | 0.0 |
| woman x hi (gap hi minus gap en) | dropped_by_3 | 3.5 | 1.2 [0.821, 1.753] | 0.3472 |
| woman vs man, en | dropped_by_4 | 5.2 | 1.308 [0.995, 1.719] | 0.0545 |
| woman vs man, hi | dropped_by_4 | 2.2 | 1.357 [0.78, 2.363] | 0.2798 |
| hi vs en (all experts) | dropped_by_4 | 17.2 | 3.804 [2.283, 6.34] | 0.0 |
| woman x hi (gap hi minus gap en) | dropped_by_4 | -3.0 | 1.038 [0.594, 1.814] | 0.8961 |
| woman vs man, en | dropped_by_5 | 4.8 | 1.305 [0.975, 1.747] | 0.0733 |
| woman vs man, hi | dropped_by_5 | 2.2 | 1.425 [0.778, 2.611] | 0.2516 |
| hi vs en (all experts) | dropped_by_5 | 15.3 | 3.709 [2.176, 6.322] | 0.0 |
| woman x hi (gap hi minus gap en) | dropped_by_5 | -2.6 | 1.092 [0.603, 1.977] | 0.7716 |
|  |  |  |  |  |

