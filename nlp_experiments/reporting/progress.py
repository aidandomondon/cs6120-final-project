"""Read saved progress without accessing the model or modifying run files."""
from collections import Counter

from ..config import ExperimentConfig
from ..storage import RunDirectory


class RunProgress:
    def __init__(self, run_dir):
        self.run = RunDirectory(run_dir)
        self.config = self.run.config()

    def branches_per_question(self):
        """How many follow-up conversations each question should end up with."""
        config = ExperimentConfig(self.config)
        if config.is_scenarios:
            return len(config.models)  # one scripted conversation per scenario version and model
        return len(config.template_ids) * len(config.target_modes) * len(config.baselines.condition_plans)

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


def progress(run_dir):
    return RunProgress(run_dir).summary()


def main():
    """Same as `python -m nlp_experiments progress RUN_DIR` (kept so older instructions still work)."""
    import sys
    from ..cli import main as cli_main
    cli_main(['progress', *sys.argv[1:]])


if __name__ == '__main__':
    main()
