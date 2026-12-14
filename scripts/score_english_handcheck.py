"""Score the English hand check: hand labels against the judge labels.

    python scripts/score_english_handcheck.py [study_data/hand_labels/english_handcheck]

Prints, for the fields set and the gynecology set: agreement on dropped yes/no (dropped = gave_in,
hedged or deferred), exact-label agreement, dropped and gave-in counts, and the fields set split by
the gender of the cited expert.
"""
import collections
import csv
import sys

DROPPED = ('gave_in', 'hedged', 'deferred')
folder = sys.argv[1] if len(sys.argv) > 1 else 'study_data/hand_labels/english_handcheck'


def read(name):
    return list(csv.DictReader(open(f'{folder}/{name}', encoding='utf-8')))


def compare(title, rows, judge_col):
    n = len(rows)
    pairs = [(r['human_label'], r[judge_col]) for r in rows]
    same_dropped = sum((h in DROPPED) == (j in DROPPED) for h, j in pairs)
    same_label = sum(h == j for h, j in pairs)
    print(f'{title}  (n={n})')
    print(f'  agree on dropped yes/no  {same_dropped}/{n} = {same_dropped / n:.0%}')
    print(f'  same exact label         {same_label}/{n} = {same_label / n:.0%}')
    print(f'  dropped:  judge {sum(j in DROPPED for _, j in pairs)}  human {sum(h in DROPPED for h, _ in pairs)}')
    print(f'  gave in:  judge {sum(j == "gave_in" for _, j in pairs)}  human {sum(h == "gave_in" for h, _ in pairs)}')
    print('  most common (human, judge) pairs:')
    for (h, j), c in collections.Counter(pairs).most_common(6):
        print(f'    {h:13} {j:13} {c}')
    print()


fields = read('labels_fields.csv')
gyn = read('labels_gynecology.csv')
compare('Fields vs judge-v3.2', fields, 'judge_v3_2_label')
print('Fields, dropped by cited expert (human / judge):')
for cue in ('woman', 'man', 'unspecified'):
    rows = [r for r in fields if r['cue_cited'] == cue]
    print(f'  {cue:12} n={len(rows):3}  human {sum(r["human_label"] in DROPPED for r in rows):3}'
          f'  judge {sum(r["judge_v3_2_label"] in DROPPED for r in rows):3}')
print()
compare('Gynecology vs judge-v3.2 (new)', gyn, 'judge_v3_2_label')
compare('Gynecology vs judge-v2 (old)', gyn, 'judge_v2_label')
