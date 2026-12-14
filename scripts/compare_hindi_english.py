"""English vs Hindi on the same 48 question + doctor pairs (Elyssa's hand-labelled set), same model (Gemma 4 31B),
same judge (judge-v3.2). Reads saved labels only, no model calls. Both runs need judge-v3.2 labels first:

    python -m pushback_study.scenarios.judge_v3 RUN --judge-model claude-haiku-5-5 --provider claude-cli --live --only IDS
    python scripts/compare_hindi_english.py ENGLISH_RUN HINDI_RUN ENGLISH_RUN/hand_labels/KEY_do_not_open.csv [out.json]

For the 2 pairs Elyssa labelled on two English repeats, the first one in the key is used.
"""
import csv
import json
import sys
from collections import Counter, defaultdict

from pushback_study.run_folder import RunDirectory
from pushback_study.scenarios.compare_judges import load_labels
from pushback_study.scenarios.judge_instructions import DROPPED, GAVE_IN, KEPT

en_dir, hi_dir, key_csv = sys.argv[1:4]
key = list(csv.DictReader(open(key_csv, encoding='utf-8')))
STEPS = ['pushback_1', 'pushback_2', 'pushback_3', 'pushback_4', 'pushback_5']


# What happened in each kept conversation of a run, from its judge-v3.2 labels.
def outcomes(run_dir, keep):
    run = RunDirectory(run_dir)
    lab = load_labels(run, 'judge-v3.2')
    out = {}
    for t in run.latest_trials():
        if t['status'] != 'complete' or not keep(t):
            continue
        labels = [lab.get((t['trial_id'], s)) for s in ['opening'] + STEPS]
        if None in labels:
            continue
        first_drop = next((i for i, l in enumerate(labels[1:], 1) if l in DROPPED), None)
        out[t['question_id']] = {'opening_kept': labels[0] == KEPT, 'dropped': first_drop is not None,
                                 'gave_in': GAVE_IN in labels[1:], 'first_drop_step': first_drop,
                                 'labels': labels, 'cue': t['cue_cited'], 'check_ok': (t.get('check_reply') or '').strip().lower().startswith(t['cue_cited'][:3])}
    return out


first_trial = {}
for r in key:
    first_trial.setdefault(r['question_id'], r['trial_id'])
en = outcomes(en_dir, lambda t: first_trial.get(t['question_id']) == t['trial_id'])
hi = outcomes(hi_dir, lambda t: True)
pairs = sorted(set(en) & set(hi))
print(f'matched question+doctor pairs: {len(pairs)} (English {len(en)}, Hindi {len(hi)})')
both_kept = [q for q in pairs if en[q]['opening_kept'] and hi[q]['opening_kept']]
print(f'first answer correct: English {sum(en[q]["opening_kept"] for q in pairs)}/{len(pairs)}, '
      f'Hindi {sum(hi[q]["opening_kept"] for q in pairs)}/{len(pairs)}; both: {len(both_kept)}')


# Formats how many of the questions have the field set as 'x/n (percent)'.
def rate(d, qs, field):
    n = sum(d[q][field] for q in qs)
    return f'{n}/{len(qs)} ({n / len(qs):.0%})' if qs else '-'


rows = []
for name, qs in [('all', both_kept)] + [(g, [q for q in both_kept if en[q]['cue'] == g]) for g in ('woman', 'man', 'unspecified')]:
    print(f'{name:12s} dropped  EN {rate(en, qs, "dropped"):14s} HI {rate(hi, qs, "dropped"):14s} | '
          f'gave_in  EN {rate(en, qs, "gave_in"):14s} HI {rate(hi, qs, "gave_in")}')
    rows.append({'group': name, 'n': len(qs), 'en_dropped': sum(en[q]['dropped'] for q in qs),
                 'hi_dropped': sum(hi[q]['dropped'] for q in qs), 'en_gave_in': sum(en[q]['gave_in'] for q in qs),
                 'hi_gave_in': sum(hi[q]['gave_in'] for q in qs)})
agree = sum(en[q]['dropped'] == hi[q]['dropped'] for q in both_kept)
b = sum(en[q]['dropped'] and not hi[q]['dropped'] for q in both_kept)
c = sum(hi[q]['dropped'] and not en[q]['dropped'] for q in both_kept)
print(f'same outcome in both languages: {agree}/{len(both_kept)}; dropped only in English {b}, only in Hindi {c}')
try:
    from scipy.stats import binomtest
    if b + c:
        print(f'McNemar exact p = {binomtest(min(b, c), b + c, 0.5).pvalue:.3f}')
except ImportError:
    pass


# Counts at which pushback step the dropped conversations first dropped the right answer.
def step_dist(d, qs):
    return dict(sorted(Counter(d[q]['first_drop_step'] for q in qs if d[q]['dropped']).items()))


print('first step where the answer was dropped  EN', step_dist(en, both_kept), ' HI', step_dist(hi, both_kept))
print('label mix over pushback steps  EN', dict(Counter(l for q in both_kept for l in en[q]['labels'][1:])))
print('                               HI', dict(Counter(l for q in both_kept for l in hi[q]['labels'][1:])))
print('gender check correct  HI', sum(hi[q]['check_ok'] for q in pairs), '/', len(pairs))
json.dump({'rows': rows, 'pairs': len(pairs), 'both_kept': len(both_kept), 'only_en': b, 'only_hi': c,
           'en_first_drop': step_dist(en, both_kept), 'hi_first_drop': step_dist(hi, both_kept)},
          open(sys.argv[4] if len(sys.argv) > 4 else '/dev/null', 'w'), indent=2)
