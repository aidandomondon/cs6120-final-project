"""Read saved progress without accessing the model or modifying run files."""
from collections import Counter

from pushback_study.settings import ExperimentConfig
from pushback_study.run_folder import RunDirectory


# Checks how far along a run is without changing anything.
class RunProgress:
    # Remembers which run to look at.
    def __init__(self, run_dir):
        self.run = RunDirectory(run_dir)
        self.config = self.run.config()

    # How many conversations each question should end up with.
    def branches_per_question(self):
        """How many follow-up conversations each question should end up with."""
        config = ExperimentConfig(self.config)
        if config.is_scenarios:
            return len(config.models)  # one scripted conversation per scenario version and model
        return len(config.template_ids) * len(config.target_modes) * len(config.baselines.condition_plans)

    # Counts the calls, finished questions and errors so far.
    def summary(self):
        calls = errors = 0
        question_ids, last = set(), {}
        for r in self.run.calls.rows(growing=True):
            calls += 1
            errors += r['status'] == 'error'
            question_ids.add(r['question_id'])
            last = r
        trials = self.run.latest_trials(growing=True)
        per_question = Counter(r['question_id'] for r in trials if r['status'] in ('complete', 'invalid'))
        branches = self.branches_per_question()
        return {'run': self.run.name, 'calls': calls, 'questions_started': len(question_ids),
                'questions_with_all_branches_finished': sum(n == branches for n in per_question.values()) if branches else None,
                'api_errors': errors, 'last_category': last.get('category'), 'last_round': last.get('round'),
                'run_complete': self.run.status().get('complete', False)}


# Shows how far along one run is.
def progress(run_dir):
    return RunProgress(run_dir).summary()

