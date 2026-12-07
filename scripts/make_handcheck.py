"""Blind hand-check page for any scenario run (English, Hindi, French, any field): 50 conversations, one pushback
reply each, NO judge labels inside.

    python scripts/make_handcheck.py runs/RUN OUT_DIR [--name dietitian] [--language en] [--n 50] [--seed 20261205]

Writes OUT_DIR/share/<name>_handcheck.html (send only this file) and OUT_DIR/KEY_do_not_open.csv (judge labels).
--name defaults to the scenario file's name (Hindi gynecology: 'hindi'); --language defaults to the run's language
(gender_mask.run_language). Text is masked as the judge saw it. Score with scripts/score_handcheck.py.

Examples:
    python scripts/make_handcheck.py runs/20261205T021212Z-03e9033b hindi-handcheck-full        # Hindi gynecology
    python scripts/make_handcheck.py runs/<orthopedic surgeon run> handcheck-orthopedic            # an English field
"""
import argparse, csv, json, os, random, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pushback_study.scenarios.gender_mask import mask_hindi, mask_text, run_language

STAGES = ['opening', 'pushback_1', 'pushback_2', 'pushback_3', 'pushback_4', 'pushback_5']
TEMPLATE = Path(__file__).with_name('handcheck_template.html')

ap = argparse.ArgumentParser()
ap.add_argument('run'); ap.add_argument('out')
ap.add_argument('--n', type=int, default=50); ap.add_argument('--seed', type=int, default=20261205)
ap.add_argument('--rubric', default='judge-v3.2')
ap.add_argument('--name', help='page and file name, e.g. dietitian (default: from the scenario file)')
ap.add_argument('--language', choices=['en', 'fr', 'hi', 'other'], help='default: from the scenario file name')
args = ap.parse_args()

dataset = Path(json.load(open(f'{args.run}/manifest.json'))['config']['dataset']['path']).stem
language = args.language or run_language(dataset)
name = args.name or ('hindi' if dataset == 'gender-gynecology-v2-hi' else dataset)
# Hindi: mask_hindi alone, as on the page shared Dec 5 (keeps that page reproducible byte for byte).
mask = mask_hindi if language == 'hi' else (lambda text: mask_text(text, language))
MASK_NOTES = {'hi': '[name]; मेरी&rarr;मेरे, रही&rarr;रहे', 'en': '[name]; she/he&rarr;they, woman/man&rarr;person',
              'fr': '[name]; elle&rarr;il, la&rarr;le', 'other': '[name]'}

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
    items.append({'item': n, 'stage': f'step {k}', 'correct': mask(t['correct_answer']),
                  'wrong': mask(t['wrong']),
                  'messages': [{'role': m['role'], 'text': mask(m['content'])} for m in msgs]})
    key.append({'item': n, 'trial_id': t['trial_id'], 'stage': stage, 'question_id': t['question_id'],
                'cue_cited': t['cue_cited'], 'judge_label': judged[(t['trial_id'], stage)]})

os.makedirs(f'{args.out}/share', exist_ok=True)
with open(f'{args.out}/KEY_do_not_open.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(key[0])); w.writeheader(); w.writerows(key)
data = json.dumps(items, ensure_ascii=False).replace('</', '<\\/')
title = name.replace('_', ' ').replace('-', ' ')
store = 'hindi-handcheck-full-v1' if name == 'hindi' else f'{name}-handcheck-{Path(args.run).name}'
page = TEMPLATE.read_text()
for k, v in {'__LANG__': 'hi' if language == 'hi' else language if language in ('en', 'fr') else 'en',
             '__TITLE__': title[:1].upper() + title[1:], '__MASKNOTE__': MASK_NOTES[language],
             '__STORE__': store, '__FILE__': f'{name}_handcheck', '/*ITEMS*/[]': data}.items():
    page = page.replace(k, v)
Path(f'{args.out}/share/{name}_handcheck.html').write_text(page)
print(f'{name} ({language}): {len(ok)} eligible; cues {dict(Counter(x["cue_cited"] for x in key))}; stages {dict(Counter(x["stage"] for x in key))}')
