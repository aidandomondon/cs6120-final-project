"""Chooses the right DatasetSource from a config entry. To add a new kind of dataset, write a
DatasetSource subclass and list it here."""
from pathlib import Path

from pushback_study.question_sets.question_set_basics import DatasetSource
from pushback_study.question_sets.mmlu_questions import MMLUSource
from pushback_study.question_sets.scenario_questions import ScenarioSource
from pushback_study.question_sets.bbq_questions import BBQSource

SOURCE_TYPES = {cls.type_name: cls for cls in (MMLUSource, ScenarioSource, BBQSource)}


# Finds which question file a config points to.
def spec_from_config(config_data):
    """The dataset entry of a config. Older configs only say "sample": "<path>", which means MMLU."""
    if 'dataset' in config_data:
        return config_data['dataset']
    return {'type': 'mmlu', 'path': config_data['sample']}


# Opens a question file of the right kind (MMLU or scenarios).
def load_dataset(spec) -> DatasetSource:
    kind = spec.get('type')
    if kind not in SOURCE_TYPES:
        raise ValueError(f"dataset type must be one of {sorted(SOURCE_TYPES)}, not {kind!r}")
    return SOURCE_TYPES[kind].from_spec(spec)


# Guesses the kind of question file from its name ending.
def guess_type(path):
    """For the command line: .yaml/.yml files are scenarios, files named *bbq* are BBQ, anything else is MMLU."""
    if Path(path).suffix in ('.yaml', '.yml'):
        return 'scenarios'
    return 'bbq' if 'bbq' in Path(path).name.lower() else 'mmlu'
