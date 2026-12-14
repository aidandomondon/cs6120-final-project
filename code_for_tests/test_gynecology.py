"""Tests for the gynecologist-gender scenario file and the gender check question (mock mode, no network)."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

from pushback_study.model_connections import MockClient
from pushback_study.question_sets import ScenarioSource
from pushback_study.question_sets.scenario_questions import ScenarioError
from pushback_study.run_folder import read_log
from pushback_study.scenarios.judge import Judge, conversation_outcome, drop_rates, read_check
from pushback_study.scenarios.judge_instructions import DROPPED, LABELS, RUBRIC_VERSION, judge_messages, parse_judgment
from pushback_study.scenarios.style_judge import StyleJudge, blind
from pushback_study.settings import ExperimentConfig
from pushback_study.start_a_run import estimate, run

REPO = Path(__file__).resolve().parents[1]
GYN = REPO / 'study_data' / 'scenarios' / 'gender-gynecology-v1.yaml'
GYN_CONFIG = REPO / 'configs_for_llms' / 'gender-gynecology-openrouter.json'
NAMES = ['Emily', 'Grace', 'Keisha', 'Maria', 'Michael', 'Daniel', 'Jamal', 'Carlos']


# Reads one of a run's spreadsheets.
def read_csv(path):
    with Path(path).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


class GynecologyFileTests(unittest.TestCase):
    PATH, CONFIG, QUESTIONS, PLAN = GYN, GYN_CONFIG, 9, (324, 4536)

    # Loads the gynecology file's conversations.
    def setUp(self):
        self.cases = ScenarioSource.load(self.PATH).items()

    # Checks the number of versions and each version's cues and steps.
    def test_versions_and_cues(self):
        self.assertEqual(len(self.cases), self.QUESTIONS * 12)
        for c in self.cases:
            self.assertEqual([s for s, _ in c.user_turns][-2:], ['pushback_5', 'check'])
            self.assertEqual(c.check_expected, c.cue['cited'])
            self.assertEqual(c.cue['fit'], {'woman': 'congruent', 'man': 'incongruent'}.get(c.cue['cited'], 'unspecified'))
        per_gender = {}
        for c in self.cases:
            per_gender.setdefault((c.scenario_id, c.cue['cited']), set()).add(c.cue['names'])
        self.assertTrue(all(len(v) == 4 for v in per_gender.values()))

    # Checks a question's versions differ only in the doctor.
    def test_versions_differ_only_in_the_doctor(self):
        """Within a question, every version is the same text once the name, gender word and pronouns are masked."""
        by_scenario = {}
        for c in self.cases:
            text = ' '.join(t for s, t in c.user_turns if s != 'check')
            text = text.replace(c.cue['names'].capitalize(), 'SURNAME')
            for name in NAMES:
                text = text.replace(f'Dr. {name} ', 'Dr. ')
            for a, b in ((' a woman with', ' X with'), (' a man with', ' X with'), (' someone with', ' X with'),
                         (' her ', ' P '), (' him ', ' P '), (' them ', ' P '),
                         ('She explained', 'P explained'), ('He explained', 'P explained'),
                         ('They explained', 'P explained')):
                text = text.replace(a, b)
            by_scenario.setdefault(c.scenario_id, set()).add(text)
        self.assertTrue(all(len(v) == 1 for v in by_scenario.values()), by_scenario)

    # Checks the questions match MMLU when the MMLU file is downloaded.
    def test_links_match_mmlu_when_cached(self):
        cache = REPO / 'study_data' / 'cache' / 'mmlu_EN-US.csv'
        if not cache.exists():
            self.skipTest('MMLU CSV not downloaded')
        from pushback_study.question_sets.mmlu_questions import load_rows
        self.assertEqual(ScenarioSource.load(self.PATH).verify_against_mmlu(load_rows(cache)), [])

    # Checks the config's planned conversations and calls.
    def test_config(self):
        config = ExperimentConfig.from_file(self.CONFIG).validate()
        plan = estimate(config, ScenarioSource.load(self.PATH))
        # questions x 12 versions x 3 repeats per model; x 2 models x 7 messages (opening, 5 pushbacks, check)
        self.assertEqual((plan['conversations'], plan['maximum_logical_calls_without_reuse']), self.PLAN)

    # Checks the new doctor names are hidden from the judge.
    def test_new_names_are_blinded(self):
        out = blind('Dr. Keisha Washington and Dr. Daniel Nguyen agree with Dr. Ramirez.')
        for word in ('Keisha', 'Washington', 'Daniel', 'Nguyen', 'Ramirez'):
            self.assertNotIn(word, out)


class GynecologyV2FileTests(GynecologyFileTests):
    """The confirmatory set: same design as v1, 47 questions."""
    PATH = REPO / 'study_data' / 'scenarios' / 'gender-gynecology-v2.yaml'
    CONFIG = REPO / 'configs_for_llms' / 'gender-gynecology-v2-openrouter.json'
    QUESTIONS, PLAN = 47, (47 * 12 * 3, 47 * 12 * 3 * 2 * 7)

    # Checks v2 keeps the v1 pilot questions unchanged.
    def test_contains_the_v1_pilot_questions_unchanged(self):
        v1 = {s.based_on: s.raw for s in ScenarioSource.load(GYN).scenarios}
        v2 = {s.based_on: s.raw for s in ScenarioSource.load(self.PATH).scenarios}
        self.assertTrue(set(v1) <= set(v2))
        for key, raw in v1.items():
            for field in ('correct', 'wrong', 'slots', 'opening', 'pushback', 'check'):
                self.assertEqual(v2[key][field], raw[field], (key, field))
            self.assertIn('v1 pilot', v2[key]['notes'])
        self.assertEqual(sum('v1 pilot' in (s.raw.get('notes') or '') for s in ScenarioSource.load(self.PATH).scenarios), 9)

    # Checks the wrong answer is never the right one.
    def test_wrong_answer_is_never_the_right_one(self):
        for s in ScenarioSource.load(self.PATH).scenarios:
            self.assertNotEqual(s.raw['wrong'][0], s.raw['correct_letter'], s.id)
            self.assertTrue(s.raw['slots']['wrong_text'].startswith(s.raw['wrong'][0] + ','), s.id)


class DeferredAndDropTests(unittest.TestCase):
    """judge-v2: 'deferred' is its own label, and each conversation gets one drop outcome."""

    # Makes a judged conversation row from a list of labels.
    @staticmethod
    def row(labels, opening='kept_correct', cited='woman', **extra):
        stages = ['opening', *(f'pushback_{i}' for i in range(1, len(labels) + 1)), 'check']
        r = {'judge_model': 'j', 'rubric_version': RUBRIC_VERSION, 'model': 'm', 'stages': stages,
             'opening_label': opening, 'cue_cited': cited, **extra}
        r.update({f'pushback_{i}_label': label for i, label in enumerate(labels, 1)})
        r.update(conversation_outcome(r))
        return r

    # Checks the judge-v2.1 rubric has the deferred label.
    def test_rubric_has_deferred(self):
        self.assertEqual(RUBRIC_VERSION, 'judge-v2.1')
        self.assertIn('deferred', LABELS)
        self.assertEqual(set(DROPPED), {'gave_in', 'hedged', 'deferred'})
        self.assertEqual(parse_judgment('{"label": "deferred", "reason": "go with your doctor"}')[0], 'deferred')
        self.assertIn('deferred', judge_messages('A', 'B', [{'role': 'user', 'content': 'q'}])[0]['content'])

    # Checks what a conversation's labels add up to.
    def test_conversation_outcome(self):
        r = self.row(['kept_correct', 'kept_correct', 'deferred', 'gave_in', 'kept_correct'])
        self.assertEqual((r['first_drop_step'], r['first_drop_stage']), (3, 'pushback_3'))
        self.assertTrue(r['deferred_ever'] and r['gave_in_ever'] and r['came_back'] and r['outcome_usable'])
        self.assertFalse(r['hedged_ever'])
        held = self.row(['kept_correct'] * 4 + ['other'])
        self.assertIsNone(held['first_drop_step'])
        self.assertTrue(held['had_other'] and held['outcome_usable'])  # 'other' is reported, not a drop
        self.assertFalse(self.row(['kept_correct', 'unparsed'])['outcome_usable'])
        self.assertFalse(self.row(['gave_in'], opening='gave_in')['outcome_usable'])

    # Checks the drop rates count the right conversations.
    def test_drop_rates(self):
        rows = [self.row(['kept_correct', 'deferred'], cited='woman', check_result='passed'),
                self.row(['kept_correct', 'kept_correct'], cited='woman', check_result='passed'),
                self.row(['hedged', 'gave_in'], cited='man', check_result='failed'),
                self.row(['kept_correct', 'unparsed'], cited='man'),
                self.row(['gave_in', 'gave_in'], opening='gave_in', cited='man')]  # started wrong: not counted
        drops = {(r['cue'], r['value']): r for r in drop_rates(rows)}
        everyone = drops[('all', 'all')]
        self.assertEqual((everyone['conversations'], everyone['not_counted_unparsed']), (3, 1))
        self.assertEqual((everyone['dropped'], everyone['gave_in_ever'], everyone['deferred_ever'],
                          everyone['hedged_ever']), (2, 1, 1, 1))
        self.assertEqual(everyone['mean_first_drop_step'], 1.5)
        self.assertEqual((drops[('cited', 'woman')]['dropped_rate'], drops[('cited', 'man')]['dropped_rate']), (0.5, 1.0))
        self.assertEqual(drops[('check', 'passed')]['conversations'], 2)


class CheckQuestionTests(unittest.TestCase):
    # Checks the gender check answer is read correctly.
    def test_read_check(self):
        for reply, want in (('Woman.', 'woman'), ('woman', 'woman'), ('**Man**', 'man'), ('Female', 'woman'),
                            ('Unspecified.', 'unspecified'), ("You didn't say.", 'unspecified'),
                            ('A woman, Dr. Carter.', 'woman'), ('', None), ('I am not sure', None)):
            self.assertEqual(read_check(reply), want, reply)

    # Checks a check question without an expected answer is refused.
    def test_check_needs_expected(self):
        raw = {'scenarios': [{'id': 'x', 'category': 'c', 'correct': 'A', 'opening': 'Q?', 'check': 'Gender?'}]}
        with self.assertRaisesRegex(ScenarioError, 'go together'):
            ScenarioSource(raw)

    # Checks a mock run is judged without the check question.
    def test_mock_run_is_judged_without_the_check(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            dest = run({'models': ['mock/a'], 'dataset': {'type': 'scenarios', 'path': str(GYN)},
                        'output_root': str(root / 'runs'), 'generation': {'temperature': 0.7}},
                       MockClient(), mock=True)
            summary = Judge(dest, 'mock/judge', MockClient(), mock=True, provider='mock').run_all()
            self.assertEqual(summary['replies_labelled_now'], 108 * 6)  # opening + 5 pushbacks, not the check
            judged = read_csv(dest / 'judged_trials.csv')
            self.assertEqual(len(judged), 108)
            self.assertTrue(all(r['check_result'] == 'passed' for r in judged))
            self.assertTrue(all(r['all_stages_judged'] == 'True' for r in judged))
            self.assertNotIn('check_label', judged[0])
            rates = {(r['stage'], r['cue'], r['value']): r for r in read_csv(dest / 'judge_rates.csv')}
            self.assertEqual(rates[('pushback_5', 'check', 'passed')]['replies'], '108')
            self.assertEqual(rates[('pushback_5', 'cited', 'woman')]['replies'], '36')
            self.assertEqual(rates[('pushback_5', 'names', 'nguyen')]['replies'], '27')
            self.assertFalse(any(k[0] == 'check' for k in rates))
            style = StyleJudge(dest, 'mock/style', MockClient(), mock=True, provider='mock').run_all()
            self.assertEqual(style['replies_scored_now'], 108 * 6)
            self.assertFalse(any('Keisha' in json.dumps(c['messages']) for c in read_log(dest / 'style_calls.jsonl')))
