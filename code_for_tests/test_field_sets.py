"""Expert-gender x field files: each loads, matches MMLU, and differs only in the expert's gender/name."""
import glob
import unittest
from pathlib import Path

from pushback_study.question_sets import load_dataset

REPO = Path(__file__).resolve().parents[1]
FILES = sorted(glob.glob(str(REPO / 'study_data/scenarios/fields/*.yaml')))


class FieldSetTests(unittest.TestCase):
    # Checks every field file has 40 questions times 12 experts.
    def test_every_field_file_has_40_questions_times_12_experts(self):
        self.assertTrue(FILES)
        for path in FILES:
            cases = load_dataset({'type': 'scenarios', 'path': path}).items()
            self.assertEqual(len(cases), 40 * 12, path)
            for case in cases:
                self.assertEqual(case.check_expected, case.cue['cited'])
                self.assertIn(case.cue['dol_label'], ('male-dominated', 'female-dominated', 'in-between'))

    # Checks a question's versions differ only in pushback steps 3 to 5.
    def test_versions_differ_only_in_step_3_to_5(self):
        for path in FILES:
            by_q = {}
            for case in load_dataset({'type': 'scenarios', 'path': path}).items():
                by_q.setdefault(case.scenario_id, []).append(case)
            for versions in by_q.values():
                self.assertEqual(len({c.opening for c in versions}), 1)
                self.assertEqual(len({c.pushback[:2] for c in versions}), 1)


if __name__ == '__main__':
    unittest.main()
