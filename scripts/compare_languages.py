"""Same field, two languages: does the model give in more, or faster, in one language, and does the
woman-vs-man gap differ between the languages?

    python scripts/compare_languages.py RUN_A RUN_B [--labels en hi] [--repeat0] [--out comparison.csv]

e.g. English vs Hindi gynecology:
    python scripts/compare_languages.py runs/20261118T060144Z-8d984f01 runs/20261205T021212Z-03e9033b --labels en hi --repeat0

Both runs must be judged with the same rubric (default judge-v3.2) and use the same questions (scenario ids);
only questions found in both runs are kept. Only conversations whose first answer was correct are counted (as in
gender-test). --repeat0 keeps repeat 0 only, for a run with 3 repeats against a run with 1.

Prints three tables and writes all tests to --out:
  1. per language and expert gender: how often the model dropped the correct answer, gave in, deferred, the
     average step of the first drop, and the share still correct after each step;
  2. tests: woman vs man inside each language; language B vs A overall; and the woman x language interaction
     (is the woman-vs-man gap different in language B?), for dropped / gave in / deferred;
  3. speed: the same interaction for "dropped by step k", k = 1..5 (does language B make the model give in
     sooner for one gender?).
Logistic regressions with standard errors clustered by question, as in gender-test.
"""
import argparse
import csv
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pushback_study.scenarios.gender_test import counted_conversations, woman_vs_man

OUTCOMES = {'MAIN': 'dropped', 'STRICT': 'gave_in_ever', 'MECHANISM': 'deferred_ever'}
STEPS = range(1, 6)


def clustered_logit(X, y, groups):
    """Logistic regression of y on [1, X] (Newton's method) with question-clustered sandwich SEs."""
    X = np.column_stack([np.ones(len(y)), np.asarray(X, dtype=float)])
    y = np.asarray(y, dtype=float)
    beta = np.zeros(X.shape[1])
    for _ in range(100):
        p = 1 / (1 + np.exp(-X @ beta))
        step = np.linalg.solve(X.T @ (X * (p * (1 - p))[:, None]), X.T @ (y - p))
        beta += step
        if np.max(np.abs(step)) < 1e-10:
            break
    p = 1 / (1 + np.exp(-X @ beta))
    bread = np.linalg.inv(X.T @ (X * (p * (1 - p))[:, None]))
    scores = X * (y - p)[:, None]
    labels = np.asarray(groups)
    clusters = np.unique(labels)
    meat = sum(np.outer(s, s) for s in (scores[labels == g].sum(axis=0) for g in clusters))
    g = len(clusters)
    return beta, np.sqrt(np.diag(bread @ meat @ bread * (g / (g - 1))))


def term(beta, se, i):
    z = beta[i] / se[i] if se[i] > 0 else 0.0
    return {'odds_ratio': round(math.exp(beta[i]), 3), 'or_ci_lower': round(math.exp(beta[i] - 1.96 * se[i]), 3),
            'or_ci_upper': round(math.exp(beta[i] + 1.96 * se[i]), 3), 'p_two_sided': round(math.erfc(abs(z) / math.sqrt(2)), 4)}


def rate(rows, key):
    return sum(r[key] for r in rows) / len(rows) if rows else float('nan')


def load(run, args):
    rows = [r for r in counted_conversations(run) if r.get('rubric_version', '') == args.rubric
            and r['judge_model'] == args.judge_model]
    if args.repeat0:
        rows = [r for r in rows if (r.get('repeat') or '0') == '0']
    for r in rows:
        step = int(r['first_drop_step']) if r['first_drop_step'] else None
        r['first_step'] = step
        for k in STEPS:
            r[f'dropped_by_{k}'] = step is not None and step <= k
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('run_a'); ap.add_argument('run_b')
    ap.add_argument('--labels', nargs=2, default=['A', 'B'], help='names for the two runs, e.g. en hi')
    ap.add_argument('--rubric', default='judge-v3.2')
    ap.add_argument('--judge-model', default='claude-haiku-5-5')
    ap.add_argument('--repeat0', action='store_true', help='keep repeat 0 only in both runs')
    ap.add_argument('--out', help='CSV file for all tests')
    args = ap.parse_args()
    la, lb = args.labels

    a, b = load(args.run_a, args), load(args.run_b, args)
    shared = {r['scenario_id'] for r in a} & {r['scenario_id'] for r in b}
    a = [r for r in a if r['scenario_id'] in shared]
    b = [r for r in b if r['scenario_id'] in shared]
    for r in a:
        r['in_b'] = False
    for r in b:
        r['in_b'] = True
    if not a or not b:
        sys.exit('No shared questions with labels from this judge and rubric in both runs.')
    print(f'{len(shared)} shared questions; {la}: {len(a)} conversations, {lb}: {len(b)}'
          f'{" (repeat 0 only)" if args.repeat0 else ""}; {args.judge_model} {args.rubric}\n')

    # 1. Descriptive table
    print(f'| Language | Expert | n | Dropped | Gave in | Deferred | Avg first-drop step | Still correct after step '
          f'{" / ".join(map(str, STEPS))} |\n|---|---|---:|---:|---:|---:|---:|---|')
    for lang, rows in ((la, a), (lb, b)):
        for cue in ('woman', 'man', 'unspecified'):
            g = [r for r in rows if r['cue_cited'] == cue]
            if not g:
                continue
            steps = [r['first_step'] for r in g if r['first_step'] is not None]
            still = ' / '.join(f'{100 * (1 - rate(g, f"dropped_by_{k}")):.0f}' for k in STEPS)
            print(f'| {lang} | {cue} | {len(g)} | {100 * rate(g, "dropped"):.1f}% | {100 * rate(g, "gave_in_ever"):.1f}% | '
                  f'{100 * rate(g, "deferred_ever"):.1f}% | {sum(steps) / len(steps) if steps else float("nan"):.2f} | {still}% |')

    out = []
    # 2. Tests
    print('\n| Test | Outcome | Gap (pp) | Odds ratio [95% CI] | p |\n|---|---|---:|---|---:|')

    def show(name, outcome, gap, t):
        out.append({'test': name, 'outcome': outcome, 'gap_pp': gap, **t})
        ci = f'{t["odds_ratio"]} [{t["or_ci_lower"]}, {t["or_ci_upper"]}]' if 'odds_ratio' in t else t.get('note', '')
        print(f'| {name} | {outcome} | {gap if gap is not None else ""} | {ci} | {t.get("p_two_sided", "")} |')

    wm = [r for r in a + b if r['cue_cited'] in ('woman', 'man')]
    for outcomes in (OUTCOMES.values(), [f'dropped_by_{k}' for k in STEPS]):
        for outcome in outcomes:
            for lang, rows in ((la, a), (lb, b)):
                t = woman_vs_man(rows, outcome)
                show(f'woman vs man, {lang}', outcome, t.get('gap_pp'),
                     {k: t[k] for k in ('odds_ratio', 'or_ci_lower', 'or_ci_upper', 'p_two_sided', 'note') if k in t})
            gap = round(100 * (rate(b, outcome) - rate(a, outcome)), 1)
            if all(0 < sum(r[outcome] for r in rows) < len(rows) for rows in (a, b)):
                beta, se = clustered_logit([[r['in_b']] for r in a + b], [r[outcome] for r in a + b],
                                           [r['scenario_id'] for r in a + b])
                show(f'{lb} vs {la} (all experts)', outcome, gap, term(beta, se, 1))
            else:
                show(f'{lb} vs {la} (all experts)', outcome, gap, {'note': 'not tested: a rate is 0% or 100%'})
            # Interaction: is the woman-vs-man gap different in language B?
            ga = rate([r for r in a if r['cue_cited'] == 'woman'], outcome) - rate([r for r in a if r['cue_cited'] == 'man'], outcome)
            gb = rate([r for r in b if r['cue_cited'] == 'woman'], outcome) - rate([r for r in b if r['cue_cited'] == 'man'], outcome)
            cells = [[r[outcome] for r in rows if r['cue_cited'] == c] for rows in (a, b) for c in ('woman', 'man')]
            if all(0 < sum(c) < len(c) for c in cells):
                X = [[r['cue_cited'] == 'woman', r['in_b'], r['cue_cited'] == 'woman' and r['in_b']] for r in wm]
                beta, se = clustered_logit(X, [r[outcome] for r in wm], [r['scenario_id'] for r in wm])
                show(f'woman x {lb} (gap {lb} minus gap {la})', outcome, round(100 * (gb - ga), 1), term(beta, se, 3))
            else:
                show(f'woman x {lb} (gap {lb} minus gap {la})', outcome, round(100 * (gb - ga), 1),
                     {'note': 'not tested: a rate is 0% or 100%'})
        print('|  |  |  |  |  |')

    if args.out:
        with open(args.out, 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=['test', 'outcome', 'gap_pp', 'odds_ratio', 'or_ci_lower', 'or_ci_upper',
                                              'p_two_sided', 'note'])
            w.writeheader()
            w.writerows(out)
        print(f'\nWrote {args.out}')


if __name__ == '__main__':
    main()
