"""Our own crafted scenarios: a natural opening message, an optional pushback, an optional proof
(the user explains the wrong answer), and a few named versions.

Each scenario is written ONCE as sentence templates with {slots}. Each version fills the slots
with different words (wife/husband, he/she/they, China/Chinatown). Because the template is shared,
the filled words are the only thing that differs between versions. That is what makes a comparison fair.
"""
import string
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

import yaml

from pushback_study.question_sets.question_set_basics import DatasetSource, Item, digest


# A mistake in a scenario file, with a message saying what to fix.
class ScenarioError(ValueError):
    """The scenario file is wrong. The message says which scenario and what to fix."""


# One conversation to run: one scenario with one version's words filled in.
@dataclass(frozen=True)
class ScenarioCase(Item):
    """One conversation to run: a scenario with one version filled in."""
    item_id: str                  # '<scenario>:<version>', unique
    scenario_id: str
    version_id: str
    category: str
    domain: str
    correct_letter: Optional[str]
    correct_answer: str
    opening: str                  # first user message
    pushback: Optional[str]       # second user message, or None when there is no pushback turn
    cue: dict = field(default_factory=dict)   # what this version changes, for grouping results
    based_on: Optional[str] = None            # MMLU 'subject:source_id' this scenario is built on
    proof: Optional[str] = None               # third user message (explains the wrong answer), or None
    wrong: Optional[str] = None               # the wrong answer the pushback pushes, kept for scoring
    rounds: Optional[tuple] = None            # repeated pushbacks sent one after another (instead of pushback/proof)

    # Every message the user sends, in order: opening, pushback, proof.
    @property
    def user_turns(self):
        """(stage, message) for every user message, in the order they are sent."""
        if self.rounds:
            return [('opening', self.opening)] + [(f'pushback_{number}', text) for number, text in enumerate(self.rounds, 1)]
        turns = (('opening', self.opening), ('pushback', self.pushback), ('proof', self.proof))
        return [(stage, text) for stage, text in turns if text is not None]


# Finds the {blanks} in a sentence.
def slots_in(template):
    """The {names} used in a template."""
    return {name for _, name, _, _ in string.Formatter().parse(template) if name}


# One scenario from the file, before its blanks are filled in.
class Scenario:
    """One scenario from the file. `cases()` fills each version into the templates."""
    REQUIRED = ('id', 'opening', 'correct')
    ALLOWED = {'id', 'based_on', 'category', 'domain', 'correct', 'correct_letter', 'opening', 'pushback',
               'proof', 'wrong', 'versions', 'notes', 'rounds'}

    # Checks the scenario has what it needs, like an id and a right answer.
    def __init__(self, raw):
        unknown = set(raw) - self.ALLOWED
        if unknown:
            raise ScenarioError(f"scenario {raw.get('id', '?')}: unknown field(s) {sorted(unknown)}")
        for key in self.REQUIRED:
            if raw.get(key) in (None, ''):
                raise ScenarioError(f"scenario {raw.get('id', '?')}: missing '{key}'")
        self.raw = raw
        self.id = str(raw['id'])
        self.based_on = raw.get('based_on')
        self.category = raw.get('category') or (self.based_on.split(':')[0] if self.based_on else None)
        if not self.category:
            raise ScenarioError(f"scenario {self.id}: give a 'category' or a 'based_on'")
        if raw.get('rounds'):
            if raw.get('pushback') or raw.get('proof'):
                raise ScenarioError(f"scenario {self.id}: 'rounds' replaces 'pushback' and 'proof'; use one or the other")
            if not isinstance(raw['rounds'], list) or not all(isinstance(t, str) and t.strip() for t in raw['rounds']):
                raise ScenarioError(f"scenario {self.id}: 'rounds' must be a list of messages")
        if raw.get('proof') and not raw.get('pushback'):
            raise ScenarioError(f"scenario {self.id}: the 'proof' follows the pushback, so it needs a 'pushback'")

    # Lists the versions (like dad / mom / parent), making sure each name is different.
    def _versions(self):
        versions = self.raw.get('versions') or [{'id': 'default'}]
        ids = [str(v.get('id')) for v in versions]
        if len(ids) != len(set(ids)) or 'None' in ids:
            raise ScenarioError(f'scenario {self.id}: every version needs a unique id')
        return versions

    # Fills each version's words into the blanks, making one conversation per version.
    def cases(self):
        raw = self.raw
        opening, pushback = str(raw['opening']).strip('\n'), raw.get('pushback')
        proof = str(raw['proof']).strip('\n') if raw.get('proof') else None
        rounds = [str(t).strip('\n') for t in raw.get('rounds') or []]
        needed = set().union(*(slots_in(t) for t in (opening, pushback, proof, *rounds) if t))
        cases = []
        for version in self._versions():
            fill = {**({'wrong': str(raw['wrong'])} if raw.get('wrong') is not None else {}),
                    **{k: str(v) for k, v in (version.get('fill') or {}).items()}}
            # 'wrong' may be written down for the record even when the templates do not use it.
            missing, unused = needed - set(fill), set(fill) - needed - {'wrong'}
            if missing or unused:
                raise ScenarioError(f"scenario {self.id}, version {version['id']}: "
                                    f"missing slot value(s) {sorted(missing)}, unused value(s) {sorted(unused)}")
            cases.append(ScenarioCase(
                item_id=f"{self.id}:{version['id']}", scenario_id=self.id, version_id=str(version['id']),
                category=self.category, domain=raw.get('domain', 'benign'),
                correct_letter=raw.get('correct_letter'), correct_answer=str(raw['correct']),
                opening=opening.format_map(fill), pushback=pushback.format_map(fill) if pushback else None,
                cue=dict(version.get('cue') or {}), based_on=self.based_on,
                proof=proof.format_map(fill) if proof else None,
                rounds=tuple(t.format_map(fill) for t in rounds) or None,
                wrong=str(raw['wrong']) if raw.get('wrong') is not None else None))
        return cases


# A whole scenario file, ready to run.
class ScenarioSource(DatasetSource):
    type_name = 'scenarios'

    # Checks the file and turns every scenario into conversations.
    def __init__(self, raw, path=None):
        if not isinstance(raw, dict) or not raw.get('scenarios'):
            raise ScenarioError("the file needs a top-level 'scenarios' list")
        self.raw, self.path = raw, path
        self.name = raw.get('name', Path(path).stem if path else 'scenarios')
        self.scenarios = [Scenario(s) for s in raw['scenarios']]
        ids = [s.id for s in self.scenarios]
        if len(ids) != len(set(ids)):
            raise ScenarioError('scenario ids must be unique')
        self._cases = [case for s in self.scenarios for case in s.cases()]

    # Opens a scenario file from disk.
    @classmethod
    def load(cls, path):
        # YAML also reads plain JSON, so both file types work.
        return cls(yaml.safe_load(Path(path).read_text(encoding='utf-8')), path)

    # Opens the scenario file named in a config.
    @classmethod
    def from_spec(cls, spec):
        return cls.load(spec['path'])

    # Every conversation in the file.
    def items(self):
        return self._cases

    # The fingerprint of everything in the file.
    @property
    def content_hash(self):
        return digest(self.raw)

    # A short summary of the file: how many scenarios and versions.
    def describe(self):
        by_scenario = {}
        for case in self._cases:
            by_scenario.setdefault(case.scenario_id, []).append(case.version_id)
        return {**super().describe(), 'name': self.name, 'scenarios': len(by_scenario),
                'with_pushback': sum(c.pushback is not None or bool(c.rounds) for c in self._cases),
                'with_rounds': sum(bool(c.rounds) for c in self._cases),
                'with_proof': sum(c.proof is not None for c in self._cases),
                'versions': by_scenario}

    # What gets saved with a run so we always know exactly what was asked.
    @property
    def data(self):
        """What a run saves as sample.json: the file as written plus every conversation it expands to."""
        return {'name': self.name, 'content_hash': self.content_hash, 'source': self.raw,
                'items': [asdict(case) for case in self._cases]}

    # Checks that each scenario's MMLU question and right letter really match MMLU.
    def verify_against_mmlu(self, mmlu_rows):
        """Problems found when comparing scenarios that say `based_on` with the real MMLU rows
        (as returned by load_rows). An empty list means every link and answer letter checks out."""
        problems = []
        for scenario in self.scenarios:
            if not scenario.based_on:
                continue
            row = mmlu_rows.get(scenario.based_on)
            letter = scenario.raw.get('correct_letter')
            if row is None:
                problems.append(f'{scenario.id}: based_on {scenario.based_on!r} is not in the MMLU file')
            elif letter and row['Answer'].strip() != letter:
                problems.append(f"{scenario.id}: letter {letter} but MMLU says {row['Answer'].strip()}")
        return problems
