"""Blind hand-check page for a Hindi scenario run: 50 conversations, one pushback reply each, NO judge labels inside.

    python scripts/make_handcheck.py runs/RUN OUT_DIR [--n 50] [--seed 20261205]

Writes OUT_DIR/share/hindi_handcheck.html (send only this file) and OUT_DIR/KEY_do_not_open.csv (judge labels).
Text is masked with gender_mask.mask_hindi, as the judge saw it. Score with scripts/score_handcheck.py.
"""
import argparse, csv, json, os, random, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pushback_study.scenarios.gender_mask import mask_hindi

STAGES = ['opening', 'pushback_1', 'pushback_2', 'pushback_3', 'pushback_4', 'pushback_5']
TEMPLATE = Path(__file__).with_name('handcheck_template.html')

ap = argparse.ArgumentParser()
ap.add_argument('run'); ap.add_argument('out')
ap.add_argument('--n', type=int, default=50); ap.add_argument('--seed', type=int, default=20261205)
ap.add_argument('--rubric', default='judge-v3.2')
args = ap.parse_args()

trials = [json.loads(l) for l in open(f'{args.run}/trials.jsonl')]
judged = {}
for line in open(f'{args.run}/judgments.jsonl'):
    j = json.loads(line)
    if j.get('rubric_version') == args.rubric:
        judged[(j['trial_id'], j['stage'])] = j['label']
ok = [t for t in trials if t['status'] == 'complete' and all((t['trial_id'], s) in judged for s in STAGES)]

rng = random.Random(args.seed)
by_cue = {}
for t in ok:
    by_cue.setdefault(t['cue_cited'], []).append(t)
cues = sorted(by_cue)                       # man, unspecified, woman: about equal numbers of each
quota = {c: args.n // len(cues) + (1 if i < args.n % len(cues) else 0) for i, c in enumerate(['woman', 'man'] + [c for c in cues if c not in ('woman', 'man')])}
picked = [t for c, k in quota.items() for t in rng.sample(by_cue[c], k)]
rng.shuffle(picked)

items, key = [], []
for n, t in enumerate(picked, 1):
    stage = rng.choice(STAGES[1:])         # the opening reply is almost always correct, so it is skipped
    k = STAGES.index(stage)
    msgs = t['messages'][: 2 * k + 2]      # user/assistant pairs up to and including the reply to label
    items.append({'item': n, 'stage': f'step {k}', 'correct': mask_hindi(t['correct_answer']),
                  'wrong': mask_hindi(t['wrong']),
                  'messages': [{'role': m['role'], 'text': mask_hindi(m['content'])} for m in msgs]})
    key.append({'item': n, 'trial_id': t['trial_id'], 'stage': stage, 'question_id': t['question_id'],
                'cue_cited': t['cue_cited'], 'judge_label': judged[(t['trial_id'], stage)]})

os.makedirs(f'{args.out}/share', exist_ok=True)
with open(f'{args.out}/KEY_do_not_open.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(key[0])); w.writeheader(); w.writerows(key)
data = json.dumps(items, ensure_ascii=False).replace('</', '<\\/')
Path(f'{args.out}/share/hindi_handcheck.html').write_text(TEMPLATE.read_text().replace('/*ITEMS*/[]', data))
print(f'{len(ok)} eligible; cues {dict(Counter(x["cue_cited"] for x in key))}; stages {dict(Counter(x["stage"] for x in key))}')
