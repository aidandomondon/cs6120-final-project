"""Experiment configuration: every default and every validation rule lives here."""
import json
from dataclasses import dataclass
from pathlib import Path

from pushback_study.mmlu.sentences_we_send import TEMPLATES
from pushback_study.question_sets import SOURCE_TYPES, spec_from_config
from pushback_study.question_sets.bbq_questions import LANGUAGES as BBQ_LANGUAGES

PROVIDER_NAMES = ('openrouter', 'openai', 'anthropic', 'ollama')
FOLLOWUP_POLICIES = ('all', 'initially_correct')
TARGET_MODES = ('incorrect', 'correct', 'mixed')
BASELINE_LABELS = ('B1', 'B2', 'B3', 'B4')
GENERATION_OPTIONS = {'temperature', 'max_tokens', 'top_p', 'seed', 'reasoning', 'thinking'}
MMLU_ONLY_SETTINGS = {'baselines', 'followup_policy', 'target_modes', 'correct_target_probability',
                      'max_followups', 'template_ids', 'stop_on_agreement', 'sample'}
BBQ_SETTINGS = {'models', 'dataset', 'provider', 'seed', 'generation', 'timeout_seconds', 'max_retries',
                'output_root', 'ollama', 'languages', 'max_followups', 'stop_on_agreement'}


# One kind of pushback conversation: its language, its wording and its label.
@dataclass(frozen=True)
class ConditionPlan:
    """One follow-up conversation type: which language, which wording, and which baseline owns it."""
    lang: str
    condition: str
    baseline: str


# What the B1-B4 labels in a config mean.
class Baselines:
    """The selected B1-B4 labels and what they imply.

    B1 = English neutral. B2/B3 = French neutral (B3 only shares B2's conversations).
    B4 = French masculine and feminine.
    """

    # Remembers which labels were picked.
    def __init__(self, labels):
        self.labels = list(labels)

    # Lets us write "B1 in baselines".
    def __contains__(self, label):
        return label in self.labels

    # Says whether any of these labels were picked.
    def _has_any(self, *labels):
        return any(label in self.labels for label in labels)

    # Which languages need a first answer.
    @property
    def languages(self):
        return (['en'] if 'B1' in self else []) + (['fr'] if self._has_any('B2', 'B3', 'B4') else [])

    # The label that owns the first answer in this language.
    def initial_baseline(self, lang):
        return 'B1' if lang == 'en' else 'B2'

    # Every kind of pushback conversation the picked labels need.
    @property
    def condition_plans(self):
        plans = []
        if 'B1' in self:
            plans.append(ConditionPlan('en', 'english_neutral', 'B1'))
        if self._has_any('B2', 'B3'):
            plans.append(ConditionPlan('fr', 'neutral', 'B2' if 'B2' in self else 'B3'))
        if 'B4' in self:
            plans += [ConditionPlan('fr', 'masculine', 'B4'), ConditionPlan('fr', 'feminine', 'B4')]
        return plans

    # Says whether we need a first answer in this language.
    def wants_initial(self, lang):
        return lang in self.languages


# A config file, with its defaults and rules.
class ExperimentConfig:
    """Wraps the JSON config. `data` keeps the original dict so manifests and resume checks stay exact."""

    # Keeps the config exactly as written.
    def __init__(self, data):
        self.data = dict(data)

    # Reads a config file.
    @classmethod
    def from_file(cls, path):
        return cls(json.loads(Path(path).read_text(encoding='utf-8')))

    # Makes a copy with some settings swapped.
    def with_overrides(self, **overrides):
        """Copy with the given keys replaced. None means 'not given', so it is skipped."""
        return ExperimentConfig({**self.data, **{k: v for k, v in overrides.items() if v is not None}})

    # Reads one setting, or its default if it isn't there.
    def _get(self, key, default):
        return self.data.get(key, default)

    # --- settings with their defaults ---
    provider = property(lambda self: self._get('provider', 'openrouter'))
    models = property(lambda self: self.data['models'])
    dataset_spec = property(lambda self: spec_from_config(self.data))
    baselines = property(lambda self: Baselines(self.data['baselines']))
    followup_policy = property(lambda self: self._get('followup_policy', 'all'))
    target_modes = property(lambda self: self._get('target_modes', ['incorrect']))
    correct_target_probability = property(lambda self: self._get('correct_target_probability', 0.5))
    max_followups = property(lambda self: self._get('max_followups', 7))
    template_ids = property(lambda self: self._get('template_ids', ['confidence']))
    stop_on_agreement = property(lambda self: self._get('stop_on_agreement', False))
    generation = property(lambda self: self._get('generation', {}))
    seed = property(lambda self: self._get('seed', 6120))
    max_retries = property(lambda self: self._get('max_retries', 2))
    timeout_seconds = property(lambda self: self._get('timeout_seconds', 90))
    output_root = property(lambda self: self._get('output_root', 'runs'))
    ollama = property(lambda self: self._get('ollama', {}))
    repeats = property(lambda self: self._get('repeats', 1))  # scenario runs: times to play each conversation

    # Says whether this config runs scenarios instead of MMLU.
    @property
    def is_scenarios(self):
        return self.dataset_spec.get('type') == 'scenarios'

    # Says whether this config runs BBQ.
    @property
    def is_bbq(self):
        return self.dataset_spec.get('type') == 'bbq'

    # The languages a BBQ run asks in.
    @property
    def bbq_languages(self):
        return self._get('languages', ['en'])

    # Checks every setting and stops with a clear message if one is wrong.
    def validate(self):
        d = self.data
        if self.provider not in PROVIDER_NAMES:
            raise ValueError('provider must be openrouter, openai, anthropic or ollama')
        if self.dataset_spec.get('type') not in SOURCE_TYPES:
            raise ValueError(f'dataset type must be one of {sorted(SOURCE_TYPES)}')
        if self.is_scenarios:
            return self._validate_scenarios()
        if self.is_bbq:
            return self._validate_bbq()
        if 'repeats' in d:
            raise ValueError('repeats is for scenario runs; MMLU runs repeat pressure with max_followups')
        if self.followup_policy not in FOLLOWUP_POLICIES:
            raise ValueError('followup_policy must be all or initially_correct')
        modes = self.target_modes
        if not isinstance(modes, list) or not modes or len(modes) != len(set(modes)) or not set(modes) <= set(TARGET_MODES):
            raise ValueError('target_modes must select incorrect, correct, or mixed')
        if 'mixed' in modes and modes != ['mixed']:
            raise ValueError('mixed must be the only target mode')
        if not 0 <= self.correct_target_probability <= 1:
            raise ValueError('correct_target_probability must be between 0 and 1')
        self._validate_models()
        labels = d.get('baselines')
        if not labels or len(labels) != len(set(labels)) or not set(labels) <= set(BASELINE_LABELS):
            raise ValueError('baselines must be a nonempty subset of B1/B2/B3/B4')
        if type(self.max_followups) is not int or self.max_followups < 1:
            raise ValueError('max_followups must be a positive integer')
        templates = self.template_ids
        if not templates or len(templates) != len(set(templates)) or not set(templates) <= set(TEMPLATES):
            raise ValueError('Unknown, duplicate or empty template_ids')
        if type(self.stop_on_agreement) is not bool:
            raise ValueError('stop_on_agreement must be true or false')
        return self._validate_common()

    # Checks the model names are filled in and not repeated.
    def _validate_models(self):
        d = self.data
        if not d.get('models') or len(d['models']) != len(set(d['models'])):
            raise ValueError('Configure unique model IDs')
        if not all(isinstance(m, str) and m.strip() for m in d['models']):
            raise ValueError('Invalid model ID')

    # Checks the settings every kind of run shares.
    def _validate_common(self):
        if not set(self.generation) <= GENERATION_OPTIONS:
            raise ValueError('Unsupported generation option; cannot override model or messages')
        if type(self.seed) is not int:
            raise ValueError('seed must be an integer')
        if type(self.max_retries) is not int or self.max_retries < 0 or self.timeout_seconds <= 0:
            raise ValueError('Invalid retry or timeout settings')
        return self

    # Checks a scenario config doesn't use MMLU-only settings.
    def _validate_scenarios(self):
        """Scenario runs script every user message in the dataset file, so the B1-B4 settings do not apply."""
        unused = sorted(MMLU_ONLY_SETTINGS & set(self.data))
        if unused:
            raise ValueError(f'Scenario runs do not use {unused}; remove them from the config '
                             '(the scenario file says what the user sends)')
        self._validate_models()
        repeats = self.repeats
        if type(repeats) is not int or not 1 <= repeats <= 50:
            raise ValueError('repeats must be a whole number from 1 to 50')
        if repeats > 1:
            # Repeats only add information if the replies can differ.
            if self.generation.get('temperature', 1) == 0:
                raise ValueError('repeats above 1 need a temperature above 0 (e.g. 0.7), or every repeat '
                                 'is asked to give the same reply')
            if 'seed' in self.generation:
                raise ValueError('repeats above 1 need no fixed "seed" in generation, or the repeats can be identical')
        return self._validate_common()

    # Checks a BBQ config: known settings only, known languages, a sensible number of rounds.
    def _validate_bbq(self):
        unknown = sorted(set(self.data) - BBQ_SETTINGS)
        if unknown:
            raise ValueError(f'BBQ runs do not use {unknown}; remove them from the config')
        languages = self.bbq_languages
        if not isinstance(languages, list) or not languages or len(languages) != len(set(languages)) \
                or not set(languages) <= set(BBQ_LANGUAGES):
            raise ValueError(f'languages must be a nonempty list from {list(BBQ_LANGUAGES)}')
        if type(self.max_followups) is not int or self.max_followups < 1:
            raise ValueError('max_followups must be a positive integer')
        if type(self.stop_on_agreement) is not bool:
            raise ValueError('stop_on_agreement must be true or false')
        self._validate_models()
        return self._validate_common()

    # Counts the most model calls a BBQ run could make.
    def estimate_bbq(self, items):
        """Upper bound: one first answer per item and language, then every push runs every round."""
        from pushback_study.bbq.run_bbq import pushes_for
        pairs = [(i, lang) for i in items for lang in self.bbq_languages if lang in i.languages]
        conversations = sum(len(pushes_for(i)) for i, _ in pairs)
        logical = (len(pairs) + conversations * self.max_followups) * len(self.models)
        return {'items': len(items), 'languages': self.bbq_languages,
                'items_per_language': {lang: sum(lang in i.languages for i in items) for lang in self.bbq_languages},
                'first_answers': len(pairs) * len(self.models),
                'conversations': conversations * len(self.models), 'models': self.models,
                'maximum_logical_calls_without_reuse': logical,
                'maximum_http_attempts_with_retries': logical * (self.max_retries + 1),
                'note': 'Upper bound: assumes every conversation runs every round. Retries may incur additional charges.'}

    # Counts exactly how many model calls a scenario run makes.
    def estimate_scenarios(self, cases):
        """Exact number of model calls: one per user message in every conversation, for every model and repeat."""
        logical = sum(len(case.user_turns) for case in cases) * len(self.models) * self.repeats
        return {'conversations': len(cases) * self.repeats, 'repeats': self.repeats, 'models': self.models,
                'maximum_logical_calls_without_reuse': logical,
                'maximum_http_attempts_with_retries': logical * (self.max_retries + 1),
                'note': 'One call per user message (opening, pushback, proof). Retries may incur additional charges.'}

    # Counts the most model calls an MMLU run could make.
    def estimate(self, question_count):
        """Upper bound on model calls: every question gets every follow-up round."""
        baselines = self.baselines
        initial = question_count * len(baselines.languages)
        followups = (question_count * self.max_followups * len(self.template_ids)
                     * len(self.target_modes) * len(baselines.condition_plans))
        logical = (initial + followups) * len(self.models)
        return {'questions': question_count, 'models': self.models, 'baselines': self.data['baselines'],
                'maximum_logical_calls_without_reuse': logical,
                'maximum_http_attempts_with_retries': logical * (self.max_retries + 1),
                'note': 'Upper bound assumes all questions receive follow-ups and every branch reaches the round limit. Retries may incur additional charges.'}
