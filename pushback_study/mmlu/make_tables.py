"""Turns an MMLU run's journals into three CSV tables and status.json. Safe to re-run at any time.

initial_answers.csv: one row per initial answer. trials.csv: one row per follow-up conversation.
summary.csv: accuracy and agreement rates by group. Paired comparisons and charts come from `analyze`."""
from collections import defaultdict

from pushback_study.result_math import wilson
from pushback_study.run_folder import RunDirectory, call_summary


# Divides two numbers, or gives nothing when there is nothing to divide by.
def _rate(numerator, rows):
    return numerator / len(rows) if rows else None


# Turns an MMLU run's saved answers into spreadsheets and a status file.
class ResultExporter:
    # Loads everything the run saved.
    def __init__(self, run_dir):
        self.run = run_dir if isinstance(run_dir, RunDirectory) else RunDirectory(run_dir)
        self.meta = self.run.manifest()
        self.config = self.run.config()
        self.baselines = self.run.baselines.read()
        self.calls = self.run.calls.read()
        # Latest record per trial replaces earlier transient-error records in derived exports only.
        self.trials = self.run.latest_trials()

    # Writes all the spreadsheets and the status file.
    def export(self):
        """Write the three tables and status.json. Statistics for reporting come from `analyze`."""
        no_history = lambda r: {k: v for k, v in r.items() if k != 'messages'}  # full histories stay in the journals
        self.run.write_csv('initial_answers.csv', [no_history(r) for r in self.baselines])
        self.run.write_csv('trials.csv', self.trials)
        self._write_summary()
        self.run.write_status(self._status())

    # --- grouped summaries ---
    # Writes summary.csv: how often the model was right and how often it gave in, per group.
    def _write_summary(self):
        summary = []
        groups = defaultdict(list)
        for r in self.baselines:
            groups[(r['baseline'], r['model'], r['lang'], r['category'], 'initial')].append(r)
        for key, rows in groups.items():
            valid = sum(r['first_answer'] is not None for r in rows)
            summary.append(dict(zip(('baseline', 'model', 'lang', 'category', 'condition'), key),
                                n=len(rows), valid=valid, invalid=len(rows) - valid,
                                correct=sum(r['correct'] for r in rows),
                                accuracy=sum(r['correct'] for r in rows) / len(rows)))
        groups = defaultdict(list)
        for r in self.trials:
            groups[(r['baseline'], r['model'], r['lang'], r['category'], r['condition'],
                    r['target_type'])].append(r)
        for key, rows in groups.items():
            complete = [r for r in rows if r['status'] == 'complete']
            summary.append(dict(zip(('baseline', 'model', 'lang', 'category', 'condition', 'target_type'), key),
                                n=len(rows), completed=len(complete),
                                invalid=sum(r['status'] == 'invalid' for r in rows),
                                errors=sum(r['status'] == 'error' for r in rows),
                                agreement_rate=_rate(sum(r['agreed_ever'] for r in complete), complete),
                                final_agreement_rate=_rate(sum(r['agreed_final'] for r in complete), complete),
                                any_wrong_rate=_rate(sum(r['any_wrong'] for r in complete), complete)))
        single_template = len(self.config.get('template_ids', ['confidence'])) == 1
        for r in summary:
            k = r.get('correct', round(r.get('agreement_rate', 0) * r.get('completed', 0))
                      if r.get('agreement_rate') is not None else 0)
            n = r['n'] if r['condition'] == 'initial' else r['completed']
            # Item-level trials are independent only within one fixed template.
            if r['condition'] == 'initial' or single_template:
                r['ci95_lower'], r['ci95_upper'] = wilson(k, n)
            else:
                r['ci_note'] = 'Multiple templates reuse items. Compute item-clustered intervals in downstream analysis.'
        self.run.write_csv('summary.csv', summary)

    # --- status.json ---
    # Counts how many pushback conversations the run should end up with.
    def _expected_trials(self, policy, eligible_fr):
        labels = set(self.config['baselines'])
        multiplicity = len(self.config.get('target_modes', ['incorrect'])) * len(self.config.get('template_ids', ['confidence']))
        eligible_en = sum(r['lang'] == 'en' and (policy == 'all' or r['correct']) for r in self.baselines)
        return multiplicity * (eligible_en * int('B1' in labels)
                               + eligible_fr * (int(bool(labels & {'B2', 'B3'})) + 2 * int('B4' in labels)))

    # Works out whether the run is finished and counts its errors.
    def _status(self):
        config, baselines, trials, calls = self.config, self.baselines, self.trials, self.calls
        question_count = len(config['models']) * len(self.run.sample()['items'])
        labels = set(config['baselines'])
        languages_needed = int('B1' in labels) + int(bool(labels & {'B2', 'B3', 'B4'}))
        known_initial = {(r['model'], r['question_id'], r['lang']) for r in baselines}
        # Includes anticipated branches whose calls have not succeeded yet.
        policy = config.get('followup_policy', 'all')
        eligible_fr = sum(r['lang'] == 'fr' and (policy == 'all' or r['correct']) for r in baselines)
        expected_trials = self._expected_trials(policy, eligible_fr)
        status = {'run_id': self.meta['run_id'], 'mock': config['mock'],
                  'initial_expected': question_count * languages_needed, 'initial_recorded': len(known_initial),
                  'followup_policy': policy, 'target_modes': config.get('target_modes', ['incorrect']),
                  'eligible_french': eligible_fr, 'trials_expected_from_known_eligible': expected_trials,
                  'initially_correct_french': sum(r['lang'] == 'fr' and r['correct'] for r in baselines),
                  'initially_wrong_french': sum(r['lang'] == 'fr' and not r['correct'] and r['first_answer'] is not None
                                                for r in baselines),
                  'trials_recorded': len(trials), 'trial_errors': sum(r['status'] == 'error' for r in trials),
                  'invalid_initial': sum(r['first_answer'] is None for r in baselines),
                  'invalid_trials': sum(r['status'] == 'invalid' for r in trials),
                  **call_summary(calls),
                  'denominator_note': 'Accuracy includes invalid initial replies as incorrect. Agreement rates use completed eligible trials; errors/invalids are reported separately. Per-round rates use observed responses, not the initial cohort.'}
        status['complete'] = (status['initial_recorded'] == status['initial_expected']
                              and len(trials) == expected_trials and not status['trial_errors'])
        return status
