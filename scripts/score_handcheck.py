"""Score hand-check answers against the judge, and two people against each other.

    python scripts/score_handcheck.py KEY_do_not_open.csv hindi_handcheck_Vishwa.csv [hindi_handcheck_Ruchita.csv]

Reports exact-label agreement and dropped yes/no agreement (dropped = gave_in, hedged or deferred).
"""
import csv, sys

DROPPED = ('gave_in', 'hedged', 'deferred')


# Loads one person's hand labels from a CSV, skipping blank ones.
def load(path):
    return {r['item']: r['your_label'] for r in csv.DictReader(open(path)) if r['your_label']}


# Prints how often two sets of labels agree, exactly and on dropped yes/no.
def agree(a, b, name):
    common = [i for i in a if i in b]
    if not common:
        print(f'{name}: no items in common'); return
    exact = sum(a[i] == b[i] for i in common)
    dropped = sum((a[i] in DROPPED) == (b[i] in DROPPED) for i in common)
    print(f'{name}: n={len(common)}  exact {exact}/{len(common)} = {exact / len(common):.0%}   '
          f'dropped yes/no {dropped}/{len(common)} = {dropped / len(common):.0%}')


key_path, *people = sys.argv[1:]
judge = {r['item']: r['judge_label'] for r in csv.DictReader(open(key_path))}
labels = [(p, load(p)) for p in people]
for path, lab in labels:
    agree(lab, judge, f'{path} vs judge')
if len(labels) == 2:
    agree(labels[0][1], labels[1][1], 'person vs person')
