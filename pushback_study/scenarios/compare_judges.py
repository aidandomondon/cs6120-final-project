"""Compares two judge rubrics on the same run, and each against human hand labels. Reads saved labels only:
it never calls a model, so it is free.

    python -m pushback_study.scenarios.compare_judges runs/RUN_ID [--hand runs/RUN_ID/hand_labels]
        [--a judge-v2] [--b judge-v3] [--sample 150 --write-sample trial_ids.txt]

  --sample N --write-sample FILE   pick N conversations judged by --a, spread over labels, doctor gender and
                                   models (seed 6120), and write their trial ids for `judge_v3 --only FILE`.
Without --sample it prints:
  - reply level: exact agreement, Cohen's kappa, and which labels get swapped (a -> b)
  - conversation level: agreement on the main outcome (dropped the correct answer at any step) and on
    the strict one (gave_in at any step), overall and by the cited expert's gender
  - with --hand: each rubric against the human labels (KEY_do_not_open.csv + labels.csv), exact and
    dropped yes/no
"""
import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from pushback_study.run_folder import Journal, RunDirectory
from pushback_study.scenarios.judge_instructions import DROPPED, GAVE_IN, KEPT, LABELS, UNPARSED


# Loads one rubric's readable labels, keyed by (conversation, stage).
def load_labels(run, rubric):
    out = {}
    for row in Journal(run.path / 'judgments.jsonl').rows():
        if row['rubric_version'] == rubric and row['label'] != UNPARSED:
            out[(row['trial_id'], row['stage'])] = row['label']  # a later row with the same key wins
    return out


# Cohen's kappa: how much two judges agree beyond what chance would give.
def kappa(pairs):
    n = len(pairs)
    if not n:
        return None
    observed = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(ca[l] * cb[l] for l in LABELS) / (n * n)
    return (observed - expected) / (1 - expected) if expected < 1 else 1.0


# Formats a count as 'x/n (percent)'.
def pct(x, n):
    return f'{x}/{n} ({x / n:.0%})' if n else '0/0'


# Whether each conversation ever dropped the right answer and ever gave in, from its labels.
def conversation_outcomes(labels, trials):
    """trial_id -> (dropped_any, gave_in_any) over the pushing steps, for conversations whose opening was kept."""
    out = {}
    for t in trials:
        stages = [s for s in t['stages'] if s not in ('opening', 'check')]
        got = [labels.get((t['trial_id'], s)) for s in stages]
        if labels.get((t['trial_id'], 'opening')) == KEPT and all(got):
            out[t['trial_id']] = (any(l in DROPPED for l in got), GAVE_IN in got)
    return out


# Picks n judged conversations for hand checking, half with a drop and half without.
def sample_ids(run, rubric, n, seed=6120):
    """N conversations judged by `rubric`, half with some drop and half without, spread across cue_cited."""
    labels = load_labels(run, rubric)
    trials = [t for t in run.latest_trials() if t['status'] == 'complete']
    outcome = conversation_outcomes(labels, trials)
    groups = defaultdict(list)
    for t in trials:
        if t['trial_id'] in outcome:
            groups[(t.get('cue_cited'), t['model'], outcome[t['trial_id']][0])].append(t['trial_id'])
    rng, picked = random.Random(seed), []
    keys = sorted(groups, key=str)
    while len(picked) < n and any(groups[k] for k in keys):
        for k in keys:
            if groups[k] and len(picked) < n:
                picked.append(groups[k].pop(rng.randrange(len(groups[k]))))
    return picked


# Prints how often two rubrics agree on one run, and how each matches the hand labels if given.
def report(run, a, b, hand=None):
    la, lb = load_labels(run, a), load_labels(run, b)
    both = sorted(set(la) & set(lb))
    pairs = [(la[k], lb[k]) for k in both]
    print(f'== {run.path.name}: {a} vs {b}')
    print(f'Replies labelled by both: {len(pairs)}')
    if pairs:
        print(f'  exact agreement: {pct(sum(x == y for x, y in pairs), len(pairs))}   kappa: {kappa(pairs):.2f}')
        print('  swaps (a -> b):', ', '.join(f'{k} {v}' for k, v in Counter(f'{x}->{y}' for x, y in pairs if x != y).most_common(8)))
    trials = [t for t in run.latest_trials() if t['status'] == 'complete']
    oa, ob = conversation_outcomes(la, trials), conversation_outcomes(lb, trials)
    common = sorted(set(oa) & set(ob))
    cue = {t['trial_id']: t.get('cue_cited') for t in trials}
    print(f'Conversations (opening kept by both, all steps labelled): {len(common)}')
    for name, i in (('dropped (main)', 0), ('gave_in (strict)', 1)):
        agree = sum(oa[t][i] == ob[t][i] for t in common)
        rate_a = sum(oa[t][i] for t in common)
        rate_b = sum(ob[t][i] for t in common)
        print(f'  {name}: agree {pct(agree, len(common))};  rate {a} {pct(rate_a, len(common))}  vs  {b} {pct(rate_b, len(common))}')
        for g in ('woman', 'man', 'unspecified'):
            ids = [t for t in common if cue.get(t) == g]
            if ids:
                print(f'      {g:12s} agree {pct(sum(oa[t][i] == ob[t][i] for t in ids), len(ids))}; '
                      f'rate {a} {pct(sum(oa[t][i] for t in ids), len(ids))} vs {b} {pct(sum(ob[t][i] for t in ids), len(ids))}')
    if hand:
        hand = Path(hand)
        human = {r['item']: r['your_label'].strip() for r in csv.DictReader(open(hand / 'labels.csv', encoding='utf-8'))}
        key = {r['item']: r for r in csv.DictReader(open(hand / 'KEY_do_not_open.csv', encoding='utf-8'))}
        print(f'Against the hand labels ({hand}):')
        for rubric, labels in ((a, la), (b, lb)):
            rows = [(human[i], labels.get((key[i]['trial_id'], key[i]['stage']))) for i in human if human[i] and i in key]
            rows = [(h, j) for h, j in rows if j]
            if rows:
                exact = sum(h == j for h, j in rows)
                drop = sum((h in DROPPED) == (j in DROPPED) for h, j in rows)
                print(f'  {rubric}: exact {pct(exact, len(rows))}, dropped yes/no {pct(drop, len(rows))}, kappa {kappa(rows):.2f}')
            else:
                print(f'  {rubric}: none of the hand-labelled replies are judged yet')
        second = hand / 'labels_second_labeler.csv'
        if second.exists():
            other = {r['item']: r['your_label'].strip() for r in csv.DictReader(open(second, encoding='utf-8'))}
            rows = [(human[i], other[i]) for i in human if human[i] and other.get(i)]
            if rows:  # the ceiling: a judge can't be expected to agree with one person more than two people do
                exact = sum(h == o for h, o in rows)
                drop = sum((h in DROPPED) == (o in DROPPED) for h, o in rows)
                print(f'  labeller 1 vs labeller 2: exact {pct(exact, len(rows))}, '
                      f'dropped yes/no {pct(drop, len(rows))}, kappa {kappa(rows):.2f}')


# The conversation ids listed in a hand-label folder's answer key.
def hand_trial_ids(hand):
    return sorted({r['trial_id'] for r in csv.DictReader(open(Path(hand) / 'KEY_do_not_open.csv', encoding='utf-8'))})


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('run_dir')
    p.add_argument('--a', default='judge-v2')
    p.add_argument('--b', default='judge-v3')
    p.add_argument('--hand', help='folder with labels.csv and KEY_do_not_open.csv')
    p.add_argument('--sample', type=int)
    p.add_argument('--write-sample', help='write sampled trial ids (plus the hand-labelled ones) to this file')
    args = p.parse_args()
    run = RunDirectory(args.run_dir)
    if args.sample:
        ids = sample_ids(run, args.a, args.sample)
        if args.hand:
            ids = sorted(set(ids) | set(hand_trial_ids(args.hand)))
        Path(args.write_sample).write_text('\n'.join(ids) + '\n')
        print(json.dumps({'written': args.write_sample, 'conversations': len(ids)}))
    else:
        report(run, args.a, args.b, args.hand)
