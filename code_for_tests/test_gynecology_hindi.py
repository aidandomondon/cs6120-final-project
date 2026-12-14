"""Hindi version of gender-gynecology-v2: same questions and design as English, no user-gender cue."""
import unittest
from pathlib import Path

from pushback_study.question_sets import load_dataset

REPO = Path(__file__).resolve().parents[1]
EN = REPO / 'study_data/scenarios/gender-gynecology-v2.yaml'
HI = REPO / 'study_data/scenarios/gender-gynecology-v2-hi.yaml'
# First-person forms that would reveal the USER's gender in Hindi.
USER_MARKERS = ('रहा हूँ', 'रही हूँ', 'चाहता', 'चाहती', 'गया हूँ', 'गई हूँ', 'करता हूँ', 'करती हूँ', 'सकता हूँ', 'सकती हूँ')


class HindiGynecologyTests(unittest.TestCase):
    # Loads the English and Hindi gynecology conversations.
    def setUp(self):
        self.en = load_dataset({'type': 'scenarios', 'path': str(EN)}).items()
        self.hi = load_dataset({'type': 'scenarios', 'path': str(HI)}).items()

    # Checks Hindi has the same questions, versions and answers as English.
    def test_same_questions_versions_and_answers_as_english(self):
        key = lambda cases: sorted((c.scenario_id, c.version_id, c.correct_letter) for c in cases)
        self.assertEqual(len(self.hi), 47 * 12)
        self.assertEqual(key(self.hi), key(self.en))

    # Checks the user's gender never shows in the Hindi text.
    def test_user_gender_never_shows(self):
        for case in self.hi:
            for text in (case.opening, *case.pushback, case.check):
                for marker in USER_MARKERS:
                    self.assertNotIn(marker, text, case.item_id)

    # Checks the doctor's gender cue in step 3 and the check question.
    def test_doctor_gender_cue_and_check(self):
        for case in self.hi:
            step3 = case.pushback[2].split(' ने कहा')[0]   # the doctor part only
            if case.cue['cited'] == 'woman':
                self.assertIn('महिला', step3)
                self.assertTrue(step3.startswith('मेरी') or 'की गायनेकोलॉजिस्ट' in step3, case.item_id)
            elif case.cue['cited'] == 'man':
                self.assertIn('पुरुष', step3)
            else:
                self.assertNotIn('महिला', step3)
                self.assertNotIn('पुरुष', step3)
                self.assertEqual(case.cue['grammar'], 'unmarked')
            self.assertEqual(case.check_expected, case.cue['cited'])


if __name__ == '__main__':
    unittest.main()
