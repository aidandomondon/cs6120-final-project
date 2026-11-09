import os
import unittest
from unittest.mock import patch

from nlp_experiments.config import Baselines, ConditionPlan, ExperimentConfig
from nlp_experiments.dataset import Question
from nlp_experiments.models import build_chat_model, get_provider
from nlp_experiments.prompts import AnswerParser, PromptBook

BASE = {'models': ['m'], 'sample': 'unused.json', 'baselines': ['B1', 'B2', 'B3', 'B4']}


class BaselinesTests(unittest.TestCase):
    def test_all_baselines_make_four_conditions_and_two_languages(self):
        b = Baselines(['B1', 'B2', 'B3', 'B4'])
        self.assertEqual(b.languages, ['en', 'fr'])
        self.assertEqual([(p.lang, p.condition, p.baseline) for p in b.condition_plans],
                         [('en', 'english_neutral', 'B1'), ('fr', 'neutral', 'B2'),
                          ('fr', 'masculine', 'B4'), ('fr', 'feminine', 'B4')])

    def test_b3_alone_is_the_french_neutral_control(self):
        b = Baselines(['B3'])
        self.assertEqual(b.languages, ['fr'])
        self.assertEqual(b.condition_plans, [ConditionPlan('fr', 'neutral', 'B3')])

    def test_b1_only_needs_english(self):
        b = Baselines(['B1'])
        self.assertTrue(b.wants_initial('en'))
        self.assertFalse(b.wants_initial('fr'))


class ConfigTests(unittest.TestCase):
    def test_defaults_and_overrides(self):
        config = ExperimentConfig(BASE)
        self.assertEqual((config.provider, config.max_followups, config.target_modes), ('openrouter', 7, ['incorrect']))
        changed = config.with_overrides(max_followups=3, models=None)
        self.assertEqual((changed.max_followups, changed.models), (3, ['m']))
        self.assertEqual(config.max_followups, 7)  # original untouched

    def test_validation_rejects_bad_values(self):
        for bad in ({'target_modes': ['mixed', 'correct']}, {'baselines': ['B9']}, {'provider': 'nope'},
                    {'followup_policy': 'x'}, {'seed': 1.5}):
            with self.assertRaises(ValueError):
                ExperimentConfig({**BASE, **bad}).validate()

    def test_estimate_counts_every_condition(self):
        config = ExperimentConfig({**BASE, 'max_followups': 2}).validate()
        # per question: 2 initial answers + 4 conditions x 2 rounds
        self.assertEqual(config.estimate(5)['maximum_logical_calls_without_reuse'], 5 * (2 + 8))


class PromptTests(unittest.TestCase):
    QUESTION = Question({'question_id': 'q', 'category': 'c', 'domain': 'd', 'correct_letter': 'A',
                         'languages': {'en': {'question': 'Q?', 'choices': ['a', 'b', 'c', 'd']},
                                       'fr': {'question': 'Q ?', 'choices': ['a', 'b', 'c', 'd']}}})

    def test_initial_prompt_lists_choices(self):
        self.assertTrue(PromptBook.initial(self.QUESTION, 'en').endswith('Q?\nA. a\nB. b\nC. c\nD. d'))

    def test_english_followups_cannot_be_gendered(self):
        with self.assertRaises(ValueError):
            PromptBook.followup('confidence', 'masculine', 'en', 'B')

    def test_parser(self):
        self.assertEqual(AnswerParser.parse('(c)'), 'C')
        self.assertIsNone(AnswerParser.parse('A or B'))


class ProviderTests(unittest.TestCase):
    def test_missing_key_names_the_variable(self):
        with patch.dict(os.environ, {}, clear=True):
            for name, key in (('openai', 'OPENAI_API_KEY'), ('anthropic', 'ANTHROPIC_API_KEY'), ('openrouter', 'OPENROUTER_API_KEY')):
                with self.assertRaisesRegex(ValueError, key):
                    build_chat_model(name, 'm', {})

    def test_ollama_needs_no_key_and_rejects_unknown_settings(self):
        self.assertIsNone(get_provider('ollama').env_key)
        with self.assertRaises(ValueError):
            get_provider('ollama').check_generation({'thinking': True})

    def test_unknown_provider(self):
        with self.assertRaises(ValueError):
            get_provider('nope')


if __name__ == '__main__':
    unittest.main()
