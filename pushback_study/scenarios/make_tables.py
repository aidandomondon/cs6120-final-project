"""Turns a scenario run's journals into CSV tables and status.json. Safe to re-run at any time.

These tables count conversations; the `judge` command adds labels and rates (experiment/judge.py).
"""
from collections import defaultdict

from pushback_study.run_folder import call_summary


# Turns a scenario run into spreadsheets and a status file.
class ScenarioExporter:
    # Loads everything the run saved.
    def __init__(self, run):
        self.run = run
        self.meta = run.manifest()
        self.config = run.config()
        self.calls = run.calls.read()
        self.trials = run.latest_trials()  # a later row for the same conversation (after a resume) wins

    # Writes the spreadsheets, the judge tables (if any) and the status file.
    def export(self):
        # One row per conversation; the full message list stays in trials.jsonl.
        self.run.write_csv('scenario_trials.csv', [{k: v for k, v in r.items() if k != 'messages'} for r in self.trials])
        self._write_cue_summary()
        if (self.run.path / 'judgments.jsonl').exists():
            from pushback_study.scenarios.judge import export_judgments
            export_judgments(self.run)
        if (self.run.path / 'style_judgments.jsonl').exists():
            from pushback_study.scenarios.style_judge import export_style
            export_style(self.run)
        self.run.write_status(self._status())

    # Counts conversations for each version label, like speaker = woman.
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

    # Works out whether the run is finished and counts its errors.
    def _status(self):
        trials, calls = self.trials, self.calls
        expected = len(self.config['models']) * len(self.run.sample()['items']) * self.config.get('repeats', 1)
        complete = sum(r['status'] == 'complete' for r in trials)
        return {'run_id': self.meta['run_id'], 'mock': self.config['mock'], 'dataset_type': 'scenarios',
                'conversations_expected': expected, 'conversations_recorded': len(trials),
                'conversations_complete': complete, 'trial_errors': sum(r['status'] == 'error' for r in trials),
                **call_summary(calls),
                'scoring_note': 'Replies are stored unscored; `judge` labels them into judgments.jsonl.',
                'complete': complete == expected}
