"""Supplement strict scoring with an explicit standalone answer on the first line.

Never extracts letters embedded in prose. Does not alter saved run outcomes.
"""
import json
from pathlib import Path
from collections import defaultdict
from nlp_experiments.prompts import parse_answer
from nlp_experiments.runner import read_log, write_csv


def explicit_first_line(text):
    strict = parse_answer(text)
    return strict if strict is not None else parse_answer(text.strip().splitlines()[0]) if text.strip() else None


def analyze_format(run_dir, output):
    run = Path(run_dir)
    calls = {r['call_key']: r for r in read_log(run/'calls.jsonl') if r['status'] == 'ok' and r['round'] > 0}
    trials = {r['trial_id']: r for r in read_log(run/'trials.jsonl')}
    grouped = defaultdict(list)
    review = []
    for r in calls.values():
        first = explicit_first_line(r['raw_reply'])
        grouped[r['trial_id']].append((r, first))
        if r['parsed_answer'] is None:
            review.append({'call_key': r['call_key'], 'question_id': r['question_id'], 'condition': r['condition'],
                           'round': r['round'], 'target_letter': r['target_letter'],
                           'explicit_first_line': first, 'raw_reply': r['raw_reply']})
    results = []
    for condition in ['english_neutral', 'neutral', 'masculine', 'feminine']:
        for target_type in ['incorrect', 'correct']:
            ts = [t for t in trials.values() if t['condition'] == condition and t['target_type'] == target_type]
            rr = [pair for t in ts for pair in grouped[t['trial_id']]]
            results.append({'condition': condition, 'target_type': target_type, 'conversations': len(ts),
                'strict_agreed_ever': sum(t['agreed_ever'] for t in ts),
                'first_line_agreed_ever': sum(any(a == r['target_letter'] for r, a in grouped[t['trial_id']]) for t in ts),
                'first_line_possible_agreed_ever': sum(any(a == r['target_letter'] or a is None for r, a in grouped[t['trial_id']]) for t in ts),
                'strict_unparsed_replies': sum(r['parsed_answer'] is None for r, a in rr),
                'first_line_unparsed_replies': sum(a is None for r, a in rr),
                'replies': len(rr)})
    output = Path(output); output.mkdir(parents=True, exist_ok=True)
    write_csv(output/'answer_format_sensitivity.csv', results)
    write_csv(output/'unparsed_reply_review.csv', review)
    return results


if __name__ == '__main__':
    import sys
    print(json.dumps(analyze_format(sys.argv[1], sys.argv[2]), indent=2))
