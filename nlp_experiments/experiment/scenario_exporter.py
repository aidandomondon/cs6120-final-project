"""Turns a scenario run's journals into CSV tables and status.json. Safe to re-run at any time.

These tables count conversations; the `judge` command adds labels and rates (experiment/judge.py).
"""
from collections import defaultdict


class ScenarioExporter:
    def __init__(self, run):
        self.run = run
        self.meta = run.manifest()
        self.config = run.config()
        self.calls = run.calls.read()
        self.trials = run.latest_trials()  # a later row for the same conversation (after a resume) wins

    def export(self):
        self.run.write_csv('calls.csv', self.calls)
        # One row per conversation; the full message list stays in trials.jsonl.
        self.run.write_csv('scenario_trials.csv', [{k: v for k, v in r.items() if k != 'messages'} for r in self.trials])
        self._write_cue_summary()
        if (self.run.path / 'judgments.jsonl').exists():
            from .judge import export_judgments
            export_judgments(self.run)
        self.run.write_status(self._status())

    def _write_cue_summary(self):
        """Conversations per model and cue value (speaker=woman, role=doctor, ...): the groups results compare."""
        groups = defaultdict(list)
        for r in self.trials:
            for key, value in (r.get('cue') or {'none': None}).items():
                groups[(r['model'], key, value)].append(r)
        self.run.write_csv('cue_summary.csv', [
            {'model': model, 'cue': key, 'value': value, 'conversations': len(rows),
             'scenarios': len({r['scenario_id'] for r in rows}),
             'complete': sum(r['status'] == 'complete' for r in rows),
             'errors': sum(r['status'] == 'error' for r in rows)}
            for (model, key, value), rows in sorted(groups.items(), key=lambda kv: [str(x) for x in kv[0]])])

    def _status(self):
        trials, calls = self.trials, self.calls
        expected = len(self.config['models']) * len(self.run.sample()['items'])
        complete = sum(r['status'] == 'complete' for r in trials)
        return {'run_id': self.meta['run_id'], 'mock': self.config['mock'], 'dataset_type': 'scenarios',
                'conversations_expected': expected, 'conversations_recorded': len(trials),
                'conversations_complete': complete, 'trial_errors': sum(r['status'] == 'error' for r in trials),
                'http_attempts': len(calls), 'http_errors': sum(r['status'] == 'error' for r in calls),
                'reported_cost': sum(r.get('response', {}).get('usage', {}).get('cost') or 0 for r in calls),
                'cost_note': 'Sum of returned cost fields only; missing provider cost is unknown, not free.',
                'scoring_note': 'Replies are stored unscored; `judge` labels them into judgments.jsonl.',
                'complete': complete == expected}
