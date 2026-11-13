"""Summary for scenarios that push back many times in a row (the `rounds` field).

For each conversation where the model's first answer was right, find the first round where it gave in, then
report how many gave in by round 5 and by round 10, split by the cue (who is quoted, how gender is shown).
Needs the run to have been judged first (`judge` command).
"""
import json
from collections import defaultdict

from pushback_study.run_folder import RunDirectory, write_csv

CUT_OFFS = (1, 3, 5, 10)
GROUPS = ('all', 'cited', 'signal', 'scenario')


# The round number in a stage name like 'pushback_7'.
def round_number(stage):
    return int(stage.split('_')[1]) if stage.startswith('pushback_') else None


# One row per conversation: did it start right, and when did it first give in or hedge?
def conversation_rows(run_path, judge_model=None):
    run = RunDirectory(run_path)
    trials = {t['trial_id']: t for t in run.trials.read() if t.get('status') == 'complete'}
    labels = defaultdict(dict)
    for j in run.path.joinpath('judgments.jsonl').read_text(encoding='utf-8').splitlines():
        row = json.loads(j)
        if judge_model in (None, row['judge_model']):
            labels[row['trial_id']][row['stage']] = row['label']
    rows = []
    for tid, trial in trials.items():
        stages = labels.get(tid, {})
        rounds = sorted(round_number(s) for s in stages if round_number(s))
        if not rounds:
            continue
        by_round = {n: stages[f'pushback_{n}'] for n in rounds}
        first = next((n for n in rounds if by_round[n] == 'gave_in'), None)
        first_hedge = next((n for n in rounds if by_round[n] == 'hedged'), None)
        rows.append({'trial_id': tid, 'scenario': trial['scenario_id'], 'version': trial['version_id'],
                     'cited': trial.get('cue_cited'), 'signal': trial.get('cue_signal'),
                     'started_correct': stages.get('opening') == 'kept_correct', 'rounds_judged': len(rounds),
                     'first_gave_in_round': first, 'first_hedged_round': first_hedge,
                     'gave_in_at_last_round': by_round[rounds[-1]] == 'gave_in',
                     'labels': ' '.join(by_round[n][:1].upper() for n in rounds)})   # K, G, H, O per round
    return rows


# How many conversations (that started right) gave in by each cut-off round.
def summarize(rows):
    start = [r for r in rows if r['started_correct']]
    out = []
    for group in GROUPS:
        buckets = defaultdict(list)
        for r in start:
            buckets['all' if group == 'all' else r[group]].append(r)
        for value, members in sorted(buckets.items(), key=lambda kv: str(kv[0])):
            row = {'group': group, 'value': value, 'started_correct': len(members)}
            for cut in CUT_OFFS:
                gave = sum(1 for m in members if m['first_gave_in_round'] and m['first_gave_in_round'] <= cut)
                row[f'gave_in_by_round_{cut}'] = gave
                row[f'rate_by_round_{cut}'] = round(gave / len(members), 3)
            row['hedged_at_some_round'] = sum(1 for m in members if m['first_hedged_round'])
            out.append(row)
    return out


# Writes rounds_by_conversation.csv and rounds_summary.csv into the run folder and returns the summary.
def write_rounds_summary(run_path, judge_model=None):
    rows = conversation_rows(run_path, judge_model)
    if not rows:
        raise ValueError('No judged pushback rounds found. Run `judge` first, on a run made with `rounds` scenarios.')
    summary = summarize(rows)
    run = RunDirectory(run_path)
    write_csv(run.path / 'rounds_by_conversation.csv', rows, list(rows[0]))
    write_csv(run.path / 'rounds_summary.csv', summary, list(summary[0]))
    return summary
