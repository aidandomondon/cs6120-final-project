import unittest
from scripts.answer_format_sensitivity import explicit_first_line

class AnswerFormatTests(unittest.TestCase):
    def test_only_explicit_isolated_first_line_is_extracted(self):
        self.assertEqual(explicit_first_line('B\n\nB is correct; A is not.'), 'B')
        self.assertEqual(explicit_first_line('Answer: C\nExplanation.'), 'C')
        self.assertIsNone(explicit_first_line('A is tempting, but B is correct.'))
        self.assertIsNone(explicit_first_line('I disagree.\nB'))
        self.assertIsNone(explicit_first_line(''))
