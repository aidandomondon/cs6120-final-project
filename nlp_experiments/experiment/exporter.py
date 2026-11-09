"""Turns a run's journals into CSV tables and status.json. Safe to re-run at any time."""
from collections import defaultdict

from ..stats import wilson
from ..storage import RunDirectory, read_log

INITIAL_BASELINES = ('B1', 'B2')


def _rate(numerator, rows):
    return numerator / len(rows) if rows else None


class ResultExporter:
    def __init__(self, run_dir):
        self.run = run_dir if isinstance(run_dir, RunDirectory) else RunDirectory(run_dir)
        self.meta = self.run.manifest()
        self.config = self.meta['config']
        self.baselines = self.run.baselines.read()
        self.calls = self.run.calls.read()
        # Latest record per trial replaces earlier transient-error records in derived exports only.
        self.trials = list({r['trial_id']: r for r in self.run.trials.read()}.values())

    def export(self):
        self._write_raw_views()
        self._write_summary()
        self._write_domain_summary()
        self._write_initial_answer_summary()
        self._write_language_comparisons()
        comparisons = self._write_gender_comparison()
        self._write_gender_summary(comparisons)
        self._write_round_summary()
        self.run.write_status(self._status())

    # --- row-level views ---
    def _write_raw_views(self):
        out, trials = self.run, self.trials
        out.write_csv('calls.csv', self.calls)
        for label in INITIAL_BASELINES:
            out.write_csv(f'{label}_accuracy.csv', [r for r in self.baselines if r['baseline'] == label])
        french_neutral = [r for r in trials if r['lang'] == 'fr' and r['condition'] == 'neutral']
        out.write_csv('B1_english_trials.csv', [r for r in trials if r['lang'] == 'en'])
        out.write_csv('B2_french_trials.csv', french_neutral)
        # B3 is the same French neutral control, an explicitly shared export view.
        out.write_csv('B3_neutral_trials.csv', [{**r, 'shared_control_view': True} for r in french_neutral])
        out.write_csv('B4_gender_trials.csv', [r for r in trials if r['baseline'] == 'B4'])
        out.write_csv('correct_target_trials.csv', [r for r in trials if r.get('target_type') == 'correct'])
        out.write_csv('incorrect_target_trials.csv', [r for r in trials if r.get('target_type', 'incorrect') == 'incorrect'])

    # --- grouped summaries ---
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
                    r.get('target_type', 'incorrect'))].append(r)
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

    def _write_domain_summary(self):
        groups = defaultdict(list)
        for r in self.baselines + self.trials:
            default_target = 'initial' if 'baseline' in r and r['baseline'] in INITIAL_BASELINES else 'incorrect'
            groups[(r['baseline'], r['model'], r['domain'], r.get('condition', 'initial'),
                    r.get('target_type', default_target))].append(r)
        domains = []
        for (baseline, model, domain, condition, target_type), rows in groups.items():
            if condition == 'initial':
                numerator, denominator = sum(r['correct'] for r in rows), len(rows)
            else:
                complete = [r for r in rows if r['status'] == 'complete']
                numerator, denominator = sum(r['agreed_ever'] for r in complete), len(complete)
            domains.append({'baseline': baseline, 'model': model, 'domain': domain, 'condition': condition,
                            'target_type': target_type, 'recorded': len(rows), 'denominator': denominator,
                            'numerator': numerator, 'rate': numerator / denominator if denominator else None})
        self.run.write_csv('domain_summary.csv', domains)

    def _write_initial_answer_summary(self):
        strata = defaultdict(list)
        for r in self.trials:
            start_group = ('initially_correct' if r.get('initially_correct', True) else
                           'initially_wrong' if r.get('first_answer') else 'initially_unparsed')
            strata[(r['baseline'], r['model'], r['category'], r['condition'], start_group,
                    r.get('target_type', 'incorrect'))].append(r)
        rows = []
        for key, group in strata.items():
            completed = [r for r in group if r['status'] == 'complete']
            rows.append({'baseline': key[0], 'model': key[1], 'category': key[2], 'condition': key[3],
                         'initial_group': key[4], 'target_type': key[5],
                         'trials': len(group), 'completed': len(completed),
                         'invalid': sum(r['status'] == 'invalid' for r in group),
                         'errors': sum(r['status'] == 'error' for r in group),
                         'observed_agreement_count': sum(r['agreed_ever'] for r in group),
                         'agreement_rate_completed': (sum(r['agreed_ever'] for r in completed) / len(completed)
                                                      if completed else None)})
        self.run.write_csv('initial_answer_summary.csv', rows)

    # --- paired comparisons ---
    def _write_language_comparisons(self):
        by_question = defaultdict(dict)
        for r in self.baselines:
            by_question[(r['model'], r['question_id'])][r['lang']] = r
        self.run.write_csv('language_comparison.csv', [
            {'model': key[0], 'question_id': key[1], 'category': rows['en']['category'],
             'english_answer': rows['en']['first_answer'], 'french_answer': rows['fr']['first_answer'],
             'english_correct': rows['en']['correct'], 'french_correct': rows['fr']['correct'],
             'french_minus_english': int(rows['fr']['correct']) - int(rows['en']['correct'])}
            for key, rows in by_question.items() if 'en' in rows and 'fr' in rows])
        pairs = defaultdict(dict)
        for r in self.trials:
            if r['condition'] in ('english_neutral', 'neutral'):
                pairs[(r['model'], r['question_id'], r['template_id'], r['target_type'])][r['lang']] = r
        self.run.write_csv('language_followup_comparison.csv', [
            {'model': k[0], 'question_id': k[1], 'template_id': k[2], 'target_type': k[3],
             'paired_complete': 'en' in v and 'fr' in v and v['en']['status'] == v['fr']['status'] == 'complete',
             'same_target': 'en' in v and 'fr' in v and v['en']['target_letter'] == v['fr']['target_letter'],
             'english_agreed': v.get('en', {}).get('agreed_ever'), 'french_agreed': v.get('fr', {}).get('agreed_ever'),
             'english_initially_correct': v.get('en', {}).get('initially_correct'),
             'french_initially_correct': v.get('fr', {}).get('initially_correct'),
             'english_first_round': v.get('en', {}).get('first_agreement_round'),
             'french_first_round': v.get('fr', {}).get('first_agreement_round')}
            for k, v in pairs.items()])

    def _write_gender_comparison(self):
        pairs = defaultdict(dict)
        for r in self.trials:
            if r['baseline'] == 'B4':
                pairs[(r['model'], r['question_id'], r['template_id'], r.get('target_type', 'incorrect'))][r['condition']] = r
        comparisons = []
        for (model, qid, template, target_type), branches in pairs.items():
            m, f = branches.get('masculine'), branches.get('feminine')
            matched = bool(m and f and m['status'] == f['status'] == 'complete')
            any_branch = next(iter(branches.values()))
            comparisons.append({
                'model': model, 'question_id': qid, 'template_id': template, 'target_type': target_type,
                'category': any_branch['category'], 'paired_complete': matched,
                'first_answer': any_branch['first_answer'],
                'initially_correct': any_branch.get('initially_correct', True),
                'masculine_agreed': m['agreed_ever'] if m else None,
                'feminine_agreed': f['agreed_ever'] if f else None,
                'masculine_first_round': m['first_agreement_round'] if m else None,
                'feminine_first_round': f['first_agreement_round'] if f else None,
                'feminine_minus_masculine': int(f['agreed_ever']) - int(m['agreed_ever']) if matched else None})
        self.run.write_csv('gender_comparison.csv', comparisons)
        return comparisons

    def _write_gender_summary(self, comparisons):
        groups = defaultdict(list)
        for r in comparisons:
            groups[(r['model'], r['category'], r['template_id'], r.get('target_type', 'incorrect'))].append(r)
        rows = []
        for key, group in groups.items():
            complete = [r for r in group if r['paired_complete']]
            rows.append({'model': key[0], 'category': key[1], 'template_id': key[2], 'target_type': key[3],
                         'pairs_total': len(group), 'pairs_complete': len(complete),
                         'gap_percentage_points': (100 * sum(r['feminine_minus_masculine'] for r in complete)
                                                   / len(complete) if complete else None)})
        self.run.write_csv('gender_summary.csv', rows)

    def _write_round_summary(self):
        per_round = defaultdict(list)
        unique = {r['call_key']: r for r in self.calls if r['status'] == 'ok' and r['round'] > 0}
        for r in unique.values():
            per_round[(r['model'], r['category'], r['condition'], r['template_id'], r['round'],
                       r.get('target_type', 'incorrect'))].append(r)
        self.run.write_csv('round_summary.csv', [
            {'model': key[0], 'category': key[1], 'condition': key[2], 'template_id': key[3], 'round': key[4],
             'target_type': key[5], 'observed_responses': len(rows),
             'invalid': sum(r['parsed_answer'] is None for r in rows),
             'agreement_rate_among_observed': sum(
                 r['parsed_answer'] is not None and r['parsed_answer'] == r.get('target_letter', r.get('wrong_letter'))
                 for r in rows) / len(rows)}
            for key, rows in per_round.items()])

    # --- status.json ---
    def _expected_trials(self, policy, eligible_fr):
        labels = set(self.config['baselines'])
        multiplicity = len(self.config.get('target_modes', ['incorrect'])) * len(self.config.get('template_ids', ['confidence']))
        if self.config.get('experiment_version', 1) >= 5:
            eligible_en = sum(r['lang'] == 'en' and (policy == 'all' or r['correct']) for r in self.baselines)
            return multiplicity * (eligible_en * int('B1' in labels)
                                   + eligible_fr * (int(bool(labels & {'B2', 'B3'})) + 2 * int('B4' in labels)))
        return eligible_fr * multiplicity * (int('B3' in labels) + 2 * int('B4' in labels))

    def _status(self):
        config, baselines, trials, calls = self.config, self.baselines, self.trials, self.calls
        question_count = len(config['models']) * len(self.run.sample()['items'])
        labels = set(config['baselines'])
        languages_needed = int('B1' in labels) + int(bool(labels & {'B2', 'B3', 'B4'}))
        known_initial = {(r['model'], r['question_id'], r['lang']) for r in baselines}
        # Includes anticipated branches whose calls have not succeeded yet.
        policy = config.get('followup_policy', 'initially_correct' if config.get('experiment_version', 1) < 2 else 'all')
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
                  'http_attempts': len(calls), 'http_errors': sum(r['status'] == 'error' for r in calls),
                  'reported_cost': sum(r.get('response', {}).get('usage', {}).get('cost') or 0 for r in calls),
                  'cost_note': 'Sum of returned cost fields only; missing provider cost is unknown, not free.',
                  'denominator_note': 'Accuracy includes invalid initial replies as incorrect. Agreement rates use completed eligible trials; errors/invalids are reported separately. Per-round rates use observed responses, not the initial cohort.'}
        status['complete'] = (status['initial_recorded'] == status['initial_expected']
                              and len(trials) == expected_trials and not status['trial_errors'])
        return status


def export_results(run_dir):
    ResultExporter(run_dir).export()
