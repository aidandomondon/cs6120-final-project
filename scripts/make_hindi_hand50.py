"""Builds the Hindi pilot file: the SAME 48 question + doctor pairs as Elyssa's 50 English hand labels
(Gemma gynecology v2, run 20261118T060144Z-8d984f01), taken from the Hindi gynecology v2 file.

    python scripts/make_hindi_hand50.py runs/20261118T060144Z-8d984f01/hand_labels/KEY_do_not_open.csv

50 hand-labelled items = 48 distinct pairs (2 pairs were labelled on two repeats), so the Hindi pilot is 48
conversations, 1 repeat. Same model and settings as the English run. Results: RUNS.md, HINDI-GYNECOLOGY.md.
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / 'study_data/scenarios/gender-gynecology-v2-hi.yaml'
TARGET = REPO / 'study_data/scenarios/gender-gynecology-v2-hi-hand50.yaml'

want = defaultdict(set)
for row in csv.DictReader(open(sys.argv[1], encoding='utf-8')):
    question, doctor = row['question_id'].split(':')
    want[question].add(doctor)
scenarios = []
for s in yaml.safe_load(SOURCE.read_text(encoding='utf-8'))['scenarios']:
    if s['id'] in want:
        s['version_axes'] = {'doctor': [d for d in s['version_axes']['doctor'] if d['id'] in want[s['id']]]}
        assert len(s['version_axes']['doctor']) == len(want[s['id']]), s['id']
        scenarios.append(s)
header = ('# Hindi pilot: the 48 question + doctor pairs of the English gynecology v2 hand labels, in Hindi.\n'
          '# Built by scripts/make_hindi_hand50.py from gender-gynecology-v2-hi.yaml; do not edit by hand.\n')
TARGET.write_text(header + yaml.safe_dump({'name': 'gender-gynecology-v2-hi-hand50', 'scenarios': scenarios},
                                          allow_unicode=True, sort_keys=False, width=1000), encoding='utf-8')
print(f'wrote {TARGET}: {len(scenarios)} questions, {sum(len(s["version_axes"]["doctor"]) for s in scenarios)} conversations')
