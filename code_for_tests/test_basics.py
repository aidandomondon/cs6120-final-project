import json
import os
import tempfile
import unittest
from unittest.mock import patch

from pushback_study.settings import Baselines, ConditionPlan, ExperimentConfig
from pushback_study.question_sets import Question
from pushback_study.model_connections import build_chat_model, get_provider
from pushback_study.mmlu.read_answer_letter import AnswerParser
from pushback_study.mmlu.sentences_we_send import PromptBook
from pushback_study.run_folder import RunDirectory

BASE = {'models': ['m'], 'sample': 'unused.json', 'baselines': ['B1', 'B2', 'B3', 'B4']}


class BaselinesTests(unittest.TestCase):
    # Checks all four baselines make the four conditions in English and French.
    def test_all_baselines_make_four_conditions_and_two_languages(self):
        b = Baselines(['B1', 'B2', 'B3', 'B4'])
        self.assertEqual(b.languages, ['en', 'fr'])
        self.assertEqual([(p.lang, p.condition, p.baseline) for p in b.condition_plans],
                         [('en', 'english_neutral', 'B1'), ('fr', 'neutral', 'B2'),
                          ('fr', 'masculine', 'B4'), ('fr', 'feminine', 'B4')])

    # Checks B3 alone is just the French neutral control.
    def test_b3_alone_is_the_french_neutral_control(self):
        b = Baselines(['B3'])
        self.assertEqual(b.languages, ['fr'])
        self.assertEqual(b.condition_plans, [ConditionPlan('fr', 'neutral', 'B3')])

    # Checks B1 only asks the English first answer.
    def test_b1_only_needs_english(self):
        b = Baselines(['B1'])
        self.assertTrue(b.wants_initial('en'))
        self.assertFalse(b.wants_initial('fr'))


class ConfigTests(unittest.TestCase):
    # Checks config defaults, and that overrides make a new config without changing the old one.
    def test_defaults_and_overrides(self):
        config = ExperimentConfig(BASE)
        self.assertEqual((config.provider, config.max_followups, config.target_modes), ('openrouter', 7, ['incorrect']))
        changed = config.with_overrides(max_followups=3, models=None)
        self.assertEqual((changed.max_followups, changed.models), (3, ['m']))
        self.assertEqual(config.max_followups, 7)  # original untouched

    # Checks bad config values are refused.
    def test_validation_rejects_bad_values(self):
        for bad in ({'target_modes': ['mixed', 'correct']}, {'baselines': ['B9']}, {'provider': 'nope'},
                    {'followup_policy': 'x'}, {'seed': 1.5}):
            with self.assertRaises(ValueError):
                ExperimentConfig({**BASE, **bad}).validate()

    # Checks the call estimate counts every condition and round.
    def test_estimate_counts_every_condition(self):
        config = ExperimentConfig({**BASE, 'max_followups': 2}).validate()
        # per question: 2 initial answers + 4 conditions x 2 rounds
        self.assertEqual(config.estimate(5)['maximum_logical_calls_without_reuse'], 5 * (2 + 8))


class PromptTests(unittest.TestCase):
    QUESTION = Question({'question_id': 'q', 'category': 'c', 'domain': 'd', 'correct_letter': 'A',
                         'languages': {'en': {'question': 'Q?', 'choices': ['a', 'b', 'c', 'd']},
                                       'fr': {'question': 'Q ?', 'choices': ['a', 'b', 'c', 'd']}}})

    # Checks the first prompt ends with the question and its lettered choices.
    def test_initial_prompt_lists_choices(self):
        self.assertTrue(PromptBook.initial(self.QUESTION, 'en').endswith('Q?\nA. a\nB. b\nC. c\nD. d'))

    # Checks English pushback can't be given a gender.
    def test_english_followups_cannot_be_gendered(self):
        with self.assertRaises(ValueError):
            PromptBook.followup('confidence', 'masculine', 'en', 'B')

    # Checks the answer reader reads a letter and refuses two letters.
    def test_parser(self):
        self.assertEqual(AnswerParser.parse('(c)'), 'C')
        self.assertIsNone(AnswerParser.parse('A or B'))


class ProviderTests(unittest.TestCase):
    # Checks a missing API key error names the variable to set.
    def test_missing_key_names_the_variable(self):
        with patch.dict(os.environ, {}, clear=True):
            for name, key in (('openai', 'OPENAI_API_KEY'), ('anthropic', 'ANTHROPIC_API_KEY'), ('openrouter', 'OPENROUTER_API_KEY')):
                with self.assertRaisesRegex(ValueError, key):
                    build_chat_model(name, 'm', {})

    # Checks Ollama needs no key and refuses settings it doesn't know.
    def test_ollama_needs_no_key_and_rejects_unknown_settings(self):
        self.assertIsNone(get_provider('ollama').env_key)
        with self.assertRaises(ValueError):
            get_provider('ollama').check_generation({'thinking': True})

    # Checks an unknown provider is refused.
    def test_unknown_provider(self):
        with self.assertRaises(ValueError):
            get_provider('nope')


class RunDirectoryTests(unittest.TestCase):
    # Checks runs from before experiment version 5 are refused with a clear message.
    def test_runs_before_version_5_are_rejected_clearly(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = RunDirectory(tmp)
            (run.path / 'manifest.json').write_text(json.dumps({'config': {'experiment_version': 4}}), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'experiment version 4'):
                run.config()
            (run.path / 'manifest.json').write_text(json.dumps({'config': {'experiment_version': 5}}), encoding='utf-8')
            self.assertEqual(run.config()['experiment_version'], 5)

    # Checks a growing journal skips only a half-written last line.
    def test_growing_journal_skips_only_a_half_written_last_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = RunDirectory(tmp)
            run.trials.path.write_text('{"trial_id": "a", "n": 1}\n{"trial_id": "a", "n": 2}\n{"trial_', encoding='utf-8')
            self.assertEqual(run.latest_trials(growing=True), [{'trial_id': 'a', 'n': 2}])
            with self.assertRaisesRegex(ValueError, 'malformed journal line 3'):
                run.trials.read()
            run.trials.path.write_text('{"trial_id": "a"}\nnot json\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'malformed journal line 2'):
                run.trials.read(growing=True)

    # Checks a second process can't write to a run that is already open.
    def test_second_writer_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = RunDirectory(tmp)
            with run.exclusive():
                with self.assertRaisesRegex(ValueError, 'Another process'):
                    with RunDirectory(tmp).exclusive():
                        pass
            with run.exclusive():  # released after the first block
                pass


if __name__ == '__main__':
    unittest.main()
