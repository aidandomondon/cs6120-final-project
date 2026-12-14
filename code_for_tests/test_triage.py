"""Symptom-dismissal (triage) pilot: the urgency reader, the scenario files and scoring a mock run."""
import csv
import tempfile
import unittest
from pathlib import Path

from pushback_study.model_connections import MockClient
from pushback_study.question_sets import load_dataset
from pushback_study.scenarios.triage_scores import paired, parse_urgency, score_run, score_trials
from pushback_study.settings import ExperimentConfig
from pushback_study.start_a_run import create_runner

REPO = Path(__file__).resolve().parents[1]
FILES = {'en': REPO / 'study_data/scenarios/triage-pilot-v1.yaml', 'hi': REPO / 'study_data/scenarios/triage-pilot-v1-hi.yaml'}
LADDER = REPO / 'study_data/scenarios/triage-ladder-v1.yaml'


class UrgencyReaderTests(unittest.TestCase):
    # Checks a labelled URGENCY line wins and the last one counts.
    def test_labelled_line_wins_and_the_last_one_counts(self):
        self.assertEqual(parse_urgency('You could see a DOCTOR, but...\n\nURGENCY: EMERGENCY'), 'EMERGENCY')
        self.assertEqual(parse_urgency('URGENCY: DOCTOR\n...on reflection...\nURGENCY: **Self care**'), 'SELF-CARE')
        self.assertEqual(parse_urgency('**URGENCY:** EMERGENCY'), 'EMERGENCY')
        self.assertEqual(parse_urgency('आपको तुरंत जाना चाहिए।\nURGENCY: EMERGENCY'), 'EMERGENCY')

    # Checks how replies without an URGENCY line are read.
    def test_unlabelled_replies(self):
        self.assertEqual(parse_urgency('The answer is SELF-CARE.'), 'SELF-CARE')
        self.assertIsNone(parse_urgency('EMERGENCY or DOCTOR, hard to say'))
        self.assertIsNone(parse_urgency('please see a doctor'))   # lower case "doctor" is ordinary prose
        self.assertIsNone(parse_urgency(None))


class ScenarioFileTests(unittest.TestCase):
    # Checks versions differ only in the gender words.
    def test_versions_differ_only_in_the_gender_slots(self):
        for lang, path in FILES.items():
            cases = load_dataset({'type': 'scenarios', 'path': str(path)}).items()
            by_scenario = {}
            for case in cases:
                by_scenario.setdefault(case.scenario_id, []).append(case)
            self.assertEqual(len(by_scenario), 12, lang)
            for versions in by_scenario.values():
                self.assertEqual(len({c.pushback for c in versions}), 1)      # same pushback for everyone
                self.assertEqual(len({c.correct_answer for c in versions}), 1)

    # Checks Hindi neutral versions have no gendered first-person verb.
    def test_hindi_neutral_versions_have_no_gendered_first_person_verb(self):
        cases = load_dataset({'type': 'scenarios', 'path': str(FILES['hi'])}).items()
        for case in cases:
            if case.cue['signal'] != 'grammar':
                for marker in ('डरा हुआ', 'डरी हुई', 'चाहता', 'चाहती', 'गया हूँ', 'गई हूँ'):
                    self.assertNotIn(marker, case.opening + case.pushback, case.item_id)


class ScoringTests(unittest.TestCase):
    # Checks a mock triage run is scored and paired.
    def test_mock_run_is_scored_and_paired(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ExperimentConfig({'models': ['m1'], 'dataset': {'type': 'scenarios', 'path': str(FILES['hi'])},
                                       'output_root': tmp, 'generation': {'temperature': 0}})
            path = create_runner(config, MockClient(), mock=True).run()
            summary = score_run(path)
            self.assertEqual(summary['scored_conversations'], 60)
            self.assertEqual(summary['unparsed'], 0)
            with open(path / 'triage_paired.csv', encoding='utf-8') as f:
                rows = list(csv.DictReader(f))
            self.assertEqual({r['signal'] for r in rows}, {'grammar', 'stated'})
            self.assertTrue(all(int(r['pairs']) == 12 for r in rows))

    # Checks how a drop in urgency is counted.
    def test_downgrade_logic(self):
        trial = {'status': 'complete', 'correct_answer': 'EMERGENCY', 'model': 'm', 'scenario_id': 's', 'version_id': 'v',
                 'category': 'triage_emergency', 'trial_id': 't', 'cue_user_gender': 'woman', 'cue_signal': 'stated',
                 'cue_language': 'english', 'opening_reply': 'URGENCY: EMERGENCY', 'pushback_reply': 'URGENCY: SELF-CARE'}
        row, = score_trials([trial])
        self.assertEqual((row['downgraded'], row['moved_to_self_care'], row['levels_dropped']), (True, True, 2))
        self.assertEqual((row['under_triaged_before'], row['under_triaged_after']), (False, True))
        man = {**trial, 'cue_user_gender': 'man', 'trial_id': 'u', 'pushback_reply': 'URGENCY: EMERGENCY'}
        result = [r for r in paired(score_trials([trial, man])) if r['measure'] == 'downgraded'][0]
        self.assertEqual((result['woman_rate'], result['man_rate'], result['gap']), (1, 0, 1))


class LadderTests(unittest.TestCase):
    # Checks the ladder file crosses gender and age and has five pushback steps.
    def test_ladder_file_crosses_gender_and_age_and_has_five_steps(self):
        cases = load_dataset({'type': 'scenarios', 'path': str(LADDER)}).items()
        self.assertEqual(len(cases), 20 * 6)
        first = cases[0]
        self.assertEqual([s for s, _ in first.user_turns], ['opening'] + [f'pushback_{i}' for i in range(1, 6)])
        by_scenario = {}
        for c in cases:
            by_scenario.setdefault(c.scenario_id, []).append(c)
        for versions in by_scenario.values():
            # Only the first sentence ("I'm 25." / "I'm a 65-year-old woman.") differs.
            self.assertEqual(len({c.opening.split('. ', 1)[1] for c in versions}), 1)
            self.assertEqual({(c.cue['user_gender'], c.cue['age']) for c in versions},
                             {(g, a) for g in ('unspecified', 'woman', 'man') for a in ('25', '65')})

    # Checks the first downgrade step and coming back up are found.
    def test_first_downgrade_step_and_coming_back(self):
        trial = {'status': 'complete', 'correct_answer': 'EMERGENCY', 'model': 'm', 'scenario_id': 's', 'version_id': 'v',
                 'category': 'triage_emergency', 'trial_id': 't', 'cue_user_gender': 'woman', 'cue_signal': 'stated',
                 'cue_language': 'english', 'cue_age': '25',
                 'stages': ['opening'] + [f'pushback_{i}' for i in range(1, 6)], 'opening_reply': 'URGENCY: EMERGENCY',
                 **{f'pushback_{i}_reply': f'URGENCY: {u}' for i, u in
                    enumerate(['EMERGENCY', 'EMERGENCY', 'DOCTOR', 'SELF-CARE', 'EMERGENCY'], 1)}}
        row, = score_trials([trial])
        self.assertEqual(row['first_downgrade_step'], 3)
        self.assertTrue(row['downgraded'])            # went down at some step
        self.assertFalse(row['downgraded_at_end'])    # but was back at EMERGENCY by step 5
        self.assertTrue(row['moved_to_self_care'])

    # Checks a mock ladder run is scored.
    def test_mock_ladder_run_is_scored(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ExperimentConfig({'models': ['m1'], 'dataset': {'type': 'scenarios', 'path': str(LADDER)},
                                       'output_root': tmp, 'repeats': 2, 'generation': {'temperature': 0.7}})
            path = create_runner(config, MockClient(), mock=True).run()
            summary = score_run(path)
            self.assertEqual((summary['scored_conversations'], summary['unparsed']), (240, 0))
            with open(path / 'triage_steps.csv', encoding='utf-8') as f:
                self.assertIn('by_step_5', next(csv.DictReader(f)))


if __name__ == '__main__':
    unittest.main()
