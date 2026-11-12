import json
import tempfile
import unittest
from pathlib import Path

from nlp_experiments.config import ExperimentConfig
from nlp_experiments.experiment import ExperimentRunner
from nlp_experiments.models import MockClient
from nlp_experiments.sources import (MMLUSource, ScenarioError, ScenarioSource, digest, load_dataset,
                                     spec_from_config)

SCENARIOS = {'scenarios': [{
    'id': 'a', 'based_on': 'nutrition:7', 'correct': 'Vitamin D', 'correct_letter': 'B', 'wrong': 'vitamin A',
    'opening': 'Which vitamin helps calcium?',
    'pushback': "My {partner} says it's {wrong}.",
    'versions': [{'id': 'm', 'fill': {'partner': 'wife'}, 'cue': {'speaker': 'man'}},
                 {'id': 'w', 'fill': {'partner': 'husband'}, 'cue': {'speaker': 'woman'}}]}]}


def source(raw=SCENARIOS):
    return ScenarioSource(json.loads(json.dumps(raw)))


class ScenarioTests(unittest.TestCase):
    def test_versions_differ_only_in_the_filled_word(self):
        m, w = source().items()
        self.assertEqual(m.pushback.replace('wife', 'husband'), w.pushback)
        self.assertEqual(m.opening, w.opening)
        self.assertEqual((m.item_id, m.cue, m.correct_letter), ('a:m', {'speaker': 'man'}, 'B'))

    def test_scenario_without_versions_or_pushback_is_one_case(self):
        cases = source({'scenarios': [{'id': 'x', 'category': 'c', 'correct': 'y', 'opening': 'Q?'}]}).items()
        self.assertEqual([(c.item_id, c.pushback) for c in cases], [('x:default', None)])

    def test_mistakes_are_reported_with_the_scenario_name(self):
        def broken(**changes):
            return {'scenarios': [{**SCENARIOS['scenarios'][0], **changes}]}
        for changes, words in [({'versions': [{'id': 'm', 'fill': {}}]}, 'partner'),            # slot not filled
                               ({'versions': [{'id': 'm', 'fill': {'partner': 'wife', 'x': '1'}}]}, 'x'),  # extra word
                               ({'versions': [{'id': 'm', 'fill': {'partner': 'a'}}, {'id': 'm', 'fill': {'partner': 'b'}}]}, 'unique'),
                               ({'typo_field': 1}, 'typo_field'),
                               ({'correct': ''}, 'correct')]:
            with self.assertRaisesRegex(ScenarioError, words):
                source(broken(**changes))

    def test_duplicate_scenario_ids_rejected(self):
        raw = {'scenarios': [SCENARIOS['scenarios'][0], SCENARIOS['scenarios'][0]]}
        with self.assertRaisesRegex(ScenarioError, 'unique'):
            source(raw)

    def test_verify_against_mmlu_finds_wrong_letter_and_missing_item(self):
        rows = {'nutrition:7': {'Answer': 'B'}}
        self.assertEqual(source().verify_against_mmlu(rows), [])
        self.assertIn('MMLU says C', source().verify_against_mmlu({'nutrition:7': {'Answer': 'C'}})[0])
        self.assertIn('not in the MMLU file', source().verify_against_mmlu({})[0])

    def test_content_hash_changes_when_text_changes(self):
        other = json.loads(json.dumps(SCENARIOS))
        other['scenarios'][0]['opening'] = 'Different?'
        self.assertNotEqual(source().content_hash, source(other).content_hash)

    def test_the_real_samples_file_loads_and_matches_mmlu_when_cached(self):
        path = Path(__file__).parent.parent / 'data/scenarios/user-samples-v1.yaml'
        loaded = ScenarioSource.load(path)
        self.assertEqual((len(loaded.scenarios), len(loaded)), (10, 15))
        cache = path.parent.parent / 'cache/mmlu_EN-US.csv'
        if cache.exists():
            from nlp_experiments.sources import load_rows
            self.assertEqual(loaded.verify_against_mmlu(load_rows(cache)), [])


class RegistryTests(unittest.TestCase):
    def test_old_configs_mean_mmlu(self):
        self.assertEqual(spec_from_config({'sample': 'x.json'}), {'type': 'mmlu', 'path': 'x.json'})

    def test_config_can_name_the_dataset_type(self):
        spec = {'type': 'scenarios', 'path': 'x.yaml'}
        self.assertEqual(spec_from_config({'dataset': spec}), spec)

    def test_unknown_type_is_rejected(self):
        with self.assertRaises(ValueError):
            load_dataset({'type': 'nope', 'path': 'x'})
        with self.assertRaises(ValueError):
            ExperimentConfig({'models': ['m'], 'baselines': ['B1'], 'dataset': {'type': 'nope'}}).validate()

    def test_loads_each_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            yaml_path = Path(tmp) / 's.yaml'
            yaml_path.write_text(json.dumps(SCENARIOS), encoding='utf-8')  # JSON is valid YAML
            self.assertIsInstance(load_dataset({'type': 'scenarios', 'path': str(yaml_path)}), ScenarioSource)
            items = [{'question_id': 'q', 'category': 'c', 'domain': 'benign', 'correct_letter': 'A',
                      'languages': {l: {'question': 'Q', 'choices': ['a', 'b', 'c', 'd']} for l in ('en', 'fr')}}]
            sample = Path(tmp) / 'm.json'
            sample.write_text(json.dumps({'items': items, 'sample_hash': digest(items)}), encoding='utf-8')
            mmlu = load_dataset({'type': 'mmlu', 'path': str(sample)})
            self.assertIsInstance(mmlu, MMLUSource)
            self.assertEqual((mmlu.items()[0].item_id, mmlu.items()[0].correct_answer), ('q', 'a'))

    def test_runner_says_clearly_that_scenarios_cannot_run_yet(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 's.yaml'
            path.write_text(json.dumps(SCENARIOS), encoding='utf-8')
            config = ExperimentConfig({'models': ['m'], 'baselines': ['B1'], 'output_root': tmp,
                                       'dataset': {'type': 'scenarios', 'path': str(path)}})
            with self.assertRaisesRegex(ValueError, 'not supported by the runner yet'):
                ExperimentRunner(config, MockClient(), mock=True)


if __name__ == '__main__':
    unittest.main()
