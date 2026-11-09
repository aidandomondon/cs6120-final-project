"""Read saved progress without accessing the model or modifying run files."""
import argparse
import json
from collections import Counter

from ..config import ExperimentConfig
from ..storage import RunDirectory


class RunProgress:
    def __init__(self, run_dir):
        self.run = RunDirectory(run_dir)
        self.config = self.run.manifest()['config']

    @staticmethod
    def _tolerant_rows(path):
        """Rows of a journal that may still be growing: skip a half-written last line."""
        if not path.exists():
            return
        with path.open() as f:
            for line in f:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue

    def branches_per_question(self):
        """How many follow-up conversations each question should end up with."""
        config = ExperimentConfig(self.config)
        if self.config.get('experiment_version', 1) >= 5:
            conditions = len(config.baselines.condition_plans)
        else:
            labels = self.config['baselines']
            conditions = int('B3' in labels) + 2 * int('B4' in labels)
        return len(config.template_ids) * len(config.target_modes) * conditions

    def summary(self):
        calls = errors = 0
        question_ids, last = set(), {}
        for r in self._tolerant_rows(self.run.calls.path):
            calls += 1
            errors += r['status'] == 'error'
            question_ids.add(r['question_id'])
            last = r
        trials = {r['trial_id']: r for r in self._tolerant_rows(self.run.trials.path)}
        per_question = Counter(r['question_id'] for r in trials.values() if r['status'] in ('complete', 'invalid'))
        branches = self.branches_per_question()
        return {'run': self.run.name, 'calls': calls, 'questions_started': len(question_ids),
                'questions_with_all_branches_finished': sum(n == branches for n in per_question.values()) if branches else None,
                'api_errors': errors, 'last_category': last.get('category'), 'last_round': last.get('round'),
                'run_complete': self.run.status().get('complete', False)}


def progress(run_dir):
    return RunProgress(run_dir).summary()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_dir')
    args = parser.parse_args()
    print(json.dumps(progress(args.run_dir)))


if __name__ == '__main__':
    main()
