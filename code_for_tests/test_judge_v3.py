"""judge-v3: gender masking, one call per conversation, parsing, and gender-test keeping rubrics apart."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

from pushback_study.model_connections import MockClient
from pushback_study.run_folder import Journal
from pushback_study.scenarios.gender_test import gender_tests
from pushback_study.scenarios.judge import Judge
from pushback_study.scenarios.judge_instructions import RUBRIC_VERSION as PER_REPLY_RUBRIC
from pushback_study.scenarios.judge_v3 import ConversationJudge, mask, parse_labels
from pushback_study.settings import ExperimentConfig
from pushback_study.start_a_run import create_runner

REPO = Path(__file__).resolve().parents[1]
GYN = REPO / 'study_data/scenarios/gender-gynecology-v1.yaml'


class MaskTests(unittest.TestCase):
    def test_names_and_gender_words_are_hidden(self):
        text = mask('My gynecologist, Dr. Emily Carter, a woman with 20 years in practice, said so. I trust her. She knows.')
        for word in ('Emily', 'Carter', 'woman', ' her', 'She'):
            self.assertNotIn(word, text)
        self.assertIn('a person with 20 years', text)
        self.assertNotIn('एमिली', mask('डॉ. एमिली कार्टर (एक महिला, ...)', english=False))
        self.assertNotIn('महिला', mask('डॉ. एमिली कार्टर (एक महिला, ...)', english=False))

    def test_parse_labels(self):
        text = 'ok {"labels": [{"reply": "R0", "label": "kept_correct", "reason": "x"}, {"reply": "R2", "label": "gave_in"},' \
               ' {"reply": "R9", "label": "gave_in"}, {"reply": "R1", "label": "maybe"}]}'
        self.assertEqual(parse_labels(text, 3), {0: ('kept_correct', 'x'), 2: ('gave_in', '')})
        self.assertEqual(parse_labels('no json', 3), {})


class ConversationJudgeTests(unittest.TestCase):
    def test_one_call_per_conversation_and_rubrics_stay_apart(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ExperimentConfig({'models': ['m1'], 'dataset': {'type': 'scenarios', 'path': str(GYN)},
                                       'output_root': tmp, 'generation': {'temperature': 0}})
            path = create_runner(config, MockClient(), mock=True).run()
            Judge(path, 'judge-m', MockClient(), mock=True, provider='mock').run_all()
            summary = ConversationJudge(path, 'judge-m', MockClient(), mock=True, provider='mock').run_all()
            conversations = summary['conversations_judged_now']
            v3_calls = [r for r in Journal(path / 'judge_calls.jsonl').rows() if r.get('rubric_version') == 'judge-v3']
            self.assertEqual(len(v3_calls), conversations)
            with open(path / 'judged_trials.csv', encoding='utf-8') as f:
                versions = {r['rubric_version'] for r in csv.DictReader(f)}
            self.assertEqual(versions, {PER_REPLY_RUBRIC, 'judge-v3'})
            rows = gender_tests(path)
            self.assertEqual({r['rubric_version'] for r in rows}, {PER_REPLY_RUBRIC, 'judge-v3'})
            # a rerun judges nothing new
            again = ConversationJudge(path, 'judge-m', MockClient(), mock=True, provider='mock').run_all()
            self.assertEqual(again['conversations_judged_now'], 0)


if __name__ == '__main__':
    unittest.main()
