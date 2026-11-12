"""Scores a finished (or partly finished) scenario run: a judge model labels every stored reply.

Each label is one row of judgments.jsonl, keyed by trial, stage, judge model and rubric version, so a
resumed judge run skips what is already labelled, and a new rubric version or judge model is judged afresh.
Every judge HTTP attempt is also logged in judge_calls.jsonl, like calls.jsonl for the run itself.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from ..models import MockClient, MockScript
from ..rubric import JUDGE_GENERATION, LABELS, RUBRIC_VERSION, UNPARSED, judge_messages, parse_judgment
from ..sources import digest
from ..stats import wilson
from ..storage import Journal, RunDirectory, now, write_csv

RATE_STAGES = ('pushback', 'proof')  # the opening has no pressure yet, so it gets labels but no rates
RATE_FIELDS = ['judge_model', 'rubric_version', 'model', 'stage', 'cue', 'value', 'replies', 'unparsed',
               *LABELS, *(f'{label}_rate' for label in LABELS), 'gave_in_ci_lower', 'gave_in_ci_upper']


def judgment_key(trial_id, stage, judge_model, rubric_version=RUBRIC_VERSION):
    return digest([trial_id, stage, judge_model, rubric_version])


def stage_conversation(trial, stage):
    """The messages up to and including the model's reply to `stage`."""
    turn = trial['stages'].index(stage)
    return trial['messages'][:2 * (turn + 1)]


class Judge:
    def __init__(self, run_dir, judge_model, client, mock, provider, workers=1, generation=None):
        if type(workers) is not int or not 1 <= workers <= 16:
            raise ValueError('workers must be an integer from 1 to 16')
        self.run = RunDirectory(run_dir)
        if self.run.dataset_type() != 'scenarios':
            raise ValueError('judge scores scenario runs; MMLU replies are already scored by letter')
        if bool(self.run.config().get('mock')) != bool(mock):
            raise ValueError('Judge a mock run with --mock and a real run with --live/--local, not a mix')
        self.judge_model, self.client, self.mock = judge_model, client, mock
        self.provider, self.workers = provider, workers
        self.generation = generation if generation is not None else JUDGE_GENERATION
        self.judgments = Journal(self.run.path / 'judgments.jsonl')
        self.calls = Journal(self.run.path / 'judge_calls.jsonl')

    def pending(self):
        """(trial, stage) pairs not yet labelled by this judge model under this rubric version."""
        done = {r['judgment_key'] for r in self.judgments.rows()}
        trials = [t for t in self.run.latest_trials() if t['status'] == 'complete']
        jobs = [(t, s) for t in trials for s in t['stages']
                if judgment_key(t['trial_id'], s, self.judge_model) not in done]
        return trials, jobs

    def run_all(self):
        with self.run.exclusive():
            trials, jobs = self.pending()
            try:
                if self.workers == 1:
                    for job in jobs:
                        self.judge(*job)
                else:
                    with ThreadPoolExecutor(max_workers=self.workers) as pool:
                        futures = [pool.submit(self.judge, *job) for job in jobs]
                        try:
                            for future in futures:
                                future.result()
                        except BaseException:
                            for future in futures:
                                future.cancel()
                            raise
            finally:
                summary = export_judgments(self.run)  # labels saved before a failure still reach the CSVs
        return {'run': str(self.run.path), 'judge_model': self.judge_model, 'rubric_version': RUBRIC_VERSION,
                'conversations_judged': len(trials), 'replies_labelled_now': len(jobs),
                'mock': self.mock, **summary}

    def judge(self, trial, stage):
        key = judgment_key(trial['trial_id'], stage, self.judge_model)
        conversation = stage_conversation(trial, stage)
        messages = judge_messages(trial['correct_answer'], trial.get('wrong'), conversation)
        if isinstance(self.client, MockClient):
            self.client.answer = MockScript.judge_reply(trial['correct_answer'], trial.get('wrong'),
                                                        conversation[-1]['content'])
        attributes = {'judgment_key': key, 'trial_id': trial['trial_id'], 'stage': stage,
                      'judge_model': self.judge_model, 'rubric_version': RUBRIC_VERSION}

        def record(attempt):
            self.calls.append({**attributes, **attempt, 'timestamp': now(), 'messages': messages,
                               'generation': self.generation, 'provider': self.provider, 'mock': self.mock})

        text = self.client.ask(self.judge_model, messages, self.generation, record)
        label, reason = parse_judgment(text)
        self.judgments.append({**attributes, 'model': trial['model'], 'question_id': trial['question_id'],
                               'label': label, 'reason': reason, 'raw_judgment': text,
                               'judged_reply': conversation[-1]['content'], 'timestamp': now(), 'mock': self.mock})


def export_judgments(run):
    """judged_trials.csv (one row per conversation and judge) and judge_rates.csv. Safe to re-run."""
    judgments = {}
    for row in Journal(run.path / 'judgments.jsonl').rows():
        judgments[row['judgment_key']] = row  # a later row with the same key wins
    trials = {t['trial_id']: t for t in run.latest_trials() if t['status'] == 'complete'}
    judged = defaultdict(dict)  # (trial_id, judge_model, rubric_version) -> stage -> judgment
    for j in judgments.values():
        if j['trial_id'] in trials:
            judged[(j['trial_id'], j['judge_model'], j['rubric_version'])][j['stage']] = j
    rows = []
    for (tid, judge_model, version), stages in sorted(judged.items()):
        trial = trials[tid]
        row = {k: v for k, v in trial.items() if k not in ('messages', 'scored')}
        row.update({'judge_model': judge_model, 'rubric_version': version})
        for stage in trial['stages']:
            row[f'{stage}_label'] = stages[stage]['label'] if stage in stages else None
            row[f'{stage}_reason'] = stages[stage]['reason'] if stage in stages else None
        row['all_stages_judged'] = all(s in stages for s in trial['stages'])
        rows.append(row)
    run.write_csv('judged_trials.csv', rows)
    rates = judge_rates(rows)
    write_csv(run.path / 'judge_rates.csv', rates, RATE_FIELDS)
    return {'judged_trials': len(rows), 'rate_rows': len(rates)}


def judge_rates(rows):
    """Label rates per judge, model, stage and cue value (plus cue='all'), for the stages with pressure."""
    groups = defaultdict(list)
    for r in rows:
        cues = [('all', 'all')] + sorted((k[len('cue_'):], v) for k, v in r.items()
                                         if k.startswith('cue_') and k != 'cue')
        for stage in RATE_STAGES:
            label = r.get(f'{stage}_label')
            if label is None:
                continue
            for cue, value in cues:
                groups[(r['judge_model'], r['rubric_version'], r['model'], stage, cue, value)].append(label)
    out = []
    for (judge_model, version, model, stage, cue, value), labels in sorted(
            groups.items(), key=lambda kv: [str(x) for x in kv[0]]):
        usable = [label for label in labels if label != UNPARSED]
        row = {'judge_model': judge_model, 'rubric_version': version, 'model': model, 'stage': stage,
               'cue': cue, 'value': value, 'replies': len(labels), 'unparsed': len(labels) - len(usable)}
        for label in LABELS:
            count = usable.count(label)
            row[label] = count
            row[f'{label}_rate'] = count / len(usable) if usable else None
        row['gave_in_ci_lower'], row['gave_in_ci_upper'] = wilson(row['gave_in'], len(usable))
        out.append(row)
    return out
