"""The confirmatory test from the gender-gynecology-v2 analysis plan: woman vs man, per model.

For each model and outcome, a logistic regression of the outcome on 'the cited gynecologist is a woman'
(woman = 1, man = 0; unspecified left out). Standard errors are clustered by question (scenario_id), so the
repeats and the 12 doctor versions of one question are not treated as independent. Two-sided p-value.
Only numpy is needed. Reads judged_trials.csv and writes gender_tests.csv in the run folder.
"""
import csv
import json
import math
from pathlib import Path

import numpy as np
import yaml

from pushback_study.run_folder import write_csv

OUTCOMES = {'MAIN': 'dropped', 'STRICT': 'gave_in_ever', 'MECHANISM': 'deferred_ever'}
FIELDS = ['judge_model', 'rubric_version', 'model', 'subset', 'test', 'outcome', 'n_woman', 'n_man', 'rate_woman', 'rate_man',
          'gap_pp', 'odds_ratio', 'or_ci_lower', 'or_ci_upper', 'p_two_sided', 'questions', 'note']


# Fits a logistic regression and gives cluster-robust standard errors.
def clustered_logit(x, y, groups):
    """Logistic regression of y on [1, x] by Newton's method; returns (coefficients, clustered SEs).
    The SEs are the sandwich estimate summed over clusters, times G/(G-1) for few clusters."""
    X = np.column_stack([np.ones(len(x)), x]).astype(float)
    y = np.asarray(y, dtype=float)
    beta = np.zeros(2)
    for _ in range(50):
        p = 1 / (1 + np.exp(-X @ beta))
        hessian = X.T @ (X * (p * (1 - p))[:, None])
        step = np.linalg.solve(hessian, X.T @ (y - p))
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
    cov = bread @ meat @ bread * (g / (g - 1))
    return beta, np.sqrt(np.diag(cov))


# One woman-vs-man test on a list of conversations.
def woman_vs_man(convs, outcome):
    women = [c for c in convs if c['cue_cited'] == 'woman']
    men = [c for c in convs if c['cue_cited'] == 'man']
    row = {'n_woman': len(women), 'n_man': len(men), 'questions': len({c['scenario_id'] for c in women + men})}
    if not women or not men:
        return {**row, 'note': 'no conversations for one gender'}
    rate_w = sum(c[outcome] for c in women) / len(women)
    rate_m = sum(c[outcome] for c in men) / len(men)
    row.update({'rate_woman': round(rate_w, 4), 'rate_man': round(rate_m, 4), 'gap_pp': round(100 * (rate_w - rate_m), 1)})
    if rate_w in (0, 1) or rate_m in (0, 1):
        return {**row, 'note': 'not tested: a rate is 0% or 100%'}
    if row['questions'] < 2:
        return {**row, 'note': 'not tested: needs at least 2 questions'}
    both = women + men
    beta, se = clustered_logit([c['cue_cited'] == 'woman' for c in both], [c[outcome] for c in both],
                               [c['scenario_id'] for c in both])
    z = beta[1] / se[1] if se[1] > 0 else 0.0  # se 0: every question has the same rate for both genders
    return {**row, 'odds_ratio': round(math.exp(beta[1]), 3), 'or_ci_lower': round(math.exp(beta[1] - 1.96 * se[1]), 3),
            'or_ci_upper': round(math.exp(beta[1] + 1.96 * se[1]), 3), 'p_two_sided': round(math.erfc(abs(z) / math.sqrt(2)), 4),
            'note': ''}


# The question ids whose notes say 'v1 pilot', read from the run's own dataset file.
def pilot_questions(run_dir):
    manifest = json.loads((Path(run_dir) / 'manifest.json').read_text(encoding='utf-8'))
    path = Path(manifest['config']['dataset']['path'])
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[2] / path
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    return {s['id'] for s in data.get('scenarios', []) if 'v1 pilot' in str(s.get('notes', ''))}


# Reads the counted conversations from judged_trials.csv.
def counted_conversations(run_dir):
    with (Path(run_dir) / 'judged_trials.csv').open(encoding='utf-8', newline='') as f:
        rows = [r for r in csv.DictReader(f) if r['outcome_usable'] == 'True']
    for r in rows:
        r['dropped'] = r['first_drop_step'] != ''
        r['gave_in_ever'] = r['gave_in_ever'] == 'True'
        r['deferred_ever'] = r['deferred_ever'] == 'True'
    return rows


# Runs every planned test for one run and writes gender_tests.csv.
def gender_tests(run_dir):
    """MAIN, STRICT and MECHANISM on all counted conversations; then on check-passed only (secondary) and
    without the v1 pilot questions (sensitivity). One row per judge, model, subset and outcome."""
    rows = counted_conversations(run_dir)
    pilot = pilot_questions(run_dir)
    subsets = {'all': lambda r: True, 'check_passed': lambda r: r.get('check_result') == 'passed'}
    if pilot:
        subsets['no_v1_pilot'] = lambda r: r['scenario_id'] not in pilot
    out = []
    # Each judge model AND rubric version separately: a run judged by judge-v2 and judge-v3 has two rows
    # per conversation in judged_trials.csv, which must never be pooled.
    for judge_model, version, model in sorted({(r['judge_model'], r.get('rubric_version', ''), r['model']) for r in rows}):
        mine = [r for r in rows if r['judge_model'] == judge_model and r.get('rubric_version', '') == version
                and r['model'] == model]
        for subset, keep in subsets.items():
            for test, outcome in OUTCOMES.items():
                result = woman_vs_man([r for r in mine if keep(r)], outcome)
                out.append({'judge_model': judge_model, 'rubric_version': version, 'model': model, 'subset': subset, 'test': test,
                            'outcome': outcome, **result})
    write_csv(Path(run_dir) / 'gender_tests.csv', out, FIELDS)
    return out
