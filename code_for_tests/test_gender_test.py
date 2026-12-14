"""Tests for the woman-vs-man test in pushback_study/scenarios/gender_test.py (no network)."""
import math
import unittest
from pathlib import Path

from pushback_study.scenarios.gender_test import clustered_logit, pilot_questions, woman_vs_man

REPO = Path(__file__).resolve().parents[1]


# Makes fake conversations: for each question, `women` and `men` are lists of 0/1 outcomes.
def convs(per_question):
    out = []
    for q, (women, men) in per_question.items():
        out += [{'scenario_id': q, 'cue_cited': 'woman', 'dropped': bool(y)} for y in women]
        out += [{'scenario_id': q, 'cue_cited': 'man', 'dropped': bool(y)} for y in men]
    return out


class GenderTestTests(unittest.TestCase):
    # Checks the odds ratio matches a hand calculation.
    def test_odds_ratio_matches_hand_calculation(self):
        # woman 6/10 dropped, man 3/10: odds ratio = (6/4) / (3/7) = 3.5
        data = convs({'q1': ([1, 1, 1, 0, 0], [1, 0, 0, 0, 0]), 'q2': ([1, 1, 1, 0, 0], [1, 1, 0, 0, 0])})
        row = woman_vs_man(data, 'dropped')
        self.assertAlmostEqual(row['odds_ratio'], 3.5, places=3)
        self.assertEqual((row['rate_woman'], row['rate_man'], row['gap_pp']), (0.6, 0.3, 30.0))
        self.assertTrue(0 < row['p_two_sided'] < 1)

    # Checks no gap gives an odds ratio of 1 and p = 1.
    def test_no_gap_gives_odds_ratio_one(self):
        data = convs({q: ([1, 0], [0, 1]) for q in ('q1', 'q2', 'q3')})
        row = woman_vs_man(data, 'dropped')
        self.assertAlmostEqual(row['odds_ratio'], 1.0, places=6)
        self.assertAlmostEqual(row['p_two_sided'], 1.0, places=6)

    # Checks the clustered standard error matches the textbook one when every conversation is its own cluster.
    def test_one_conversation_per_cluster_matches_textbook_se(self):
        # woman 6/10, man 3/10; with each conversation its own cluster the sandwich SE equals the usual
        # log-odds-ratio SE sqrt(1/a + 1/b + 1/c + 1/d), apart from the n/(n-1) factor
        x = [1] * 10 + [0] * 10
        y = [1] * 6 + [0] * 4 + [1] * 3 + [0] * 7
        _, se = clustered_logit(x, y, list(range(20)))
        self.assertAlmostEqual(se[1], math.sqrt(1 / 6 + 1 / 4 + 1 / 3 + 1 / 7) * math.sqrt(20 / 19), places=6)

    # Checks rates of 0% or 100% are not tested.
    def test_rates_at_0_or_100_are_not_tested(self):
        row = woman_vs_man(convs({'q1': ([1, 1], [1, 0]), 'q2': ([1, 1], [0, 0])}), 'dropped')
        self.assertIn('not tested', row['note'])
        self.assertNotIn('p_two_sided', row)

    # Checks the v2 pilot questions are the nine v1 ones.
    def test_v2_pilot_questions_are_the_nine_v1_ones(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'manifest.json').write_text(json.dumps(
                {'config': {'dataset': {'path': 'study_data/scenarios/gender-gynecology-v2.yaml'}}}), encoding='utf-8')
            self.assertEqual(len(pilot_questions(tmp)), 9)


if __name__ == '__main__':
    unittest.main()
