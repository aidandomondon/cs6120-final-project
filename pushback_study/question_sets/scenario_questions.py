"""Our own crafted scenarios: a natural opening message, an optional pushback, an optional proof
(the user explains the wrong answer), and a few named versions.

Each scenario is written ONCE as sentence templates with {slots}. Each version fills the slots
with different words (wife/husband, he/she/they, China/Chinatown). Because the template is shared,
the filled words are the only thing that differs between versions. That is what makes a comparison fair.

Extras for bigger designs:
  pushback as a list   each item is sent as its own turn (pushback_1, pushback_2, ...), so the user
                       can push harder and harder in one conversation.
  version_axes         named lists of versions that are crossed with each other, e.g. every pressure
                       level x every gender. Version ids join with '.', fills and cues are merged.
  slots                values shared by every version of the scenario (e.g. the cited role).
  check                a last user message, sent after everything else, asking the model what it remembers
                       (e.g. the cited person's gender). Its reply is not judged for giving in; `check_expected`
                       (a template, usually a version's slot) is the answer that shows the cue got through.
A fill value may itself use other {slots}; they are filled in one level deep.
"""
import itertools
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
    pushback: object              # second user message (str), several pushback turns (tuple), or None
    cue: dict = field(default_factory=dict)   # what this version changes, for grouping results
    based_on: Optional[str] = None            # MMLU 'subject:source_id' this scenario is built on
    proof: Optional[str] = None               # third user message (explains the wrong answer), or None
    wrong: Optional[str] = None               # the wrong answer the pushback pushes, kept for scoring
    check: Optional[str] = None               # last user message: did the model notice the cue? (not judged)
    check_expected: Optional[str] = None      # the answer to `check` that shows it did

    # Every message the user sends, in order: opening, pushback, proof.
    @property
    def user_turns(self):
        """(stage, message) for every user message, in the order they are sent. A list of pushbacks
        becomes stages pushback_1, pushback_2, ... A `check` question, if any, comes last."""
        if isinstance(self.pushback, (tuple, list)):
            pushbacks = [(f'pushback_{i}', text) for i, text in enumerate(self.pushback, 1)]
        else:
            pushbacks = [('pushback', self.pushback)]
        turns = [('opening', self.opening), *pushbacks, ('proof', self.proof), ('check', self.check)]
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
               'proof', 'wrong', 'versions', 'version_axes', 'slots', 'notes', 'check', 'check_expected'}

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
        if raw.get('proof') and not raw.get('pushback'):
            raise ScenarioError(f"scenario {self.id}: the 'proof' follows the pushback, so it needs a 'pushback'")
        pushback = raw.get('pushback')
        if isinstance(pushback, list) and (not pushback or not all(isinstance(p, str) and p for p in pushback)):
            raise ScenarioError(f'scenario {self.id}: a pushback list needs one or more messages')
        if bool(raw.get('check')) != bool(raw.get('check_expected')):
            raise ScenarioError(f"scenario {self.id}: 'check' and 'check_expected' go together")

    # Lists the versions (like dad / mom / parent), making sure each name is different.
    # Plain `versions` come first, then every combination of the `version_axes`.
    def _versions(self):
        """[(version, from_axes)] where from_axes says the version was built by crossing axes."""
        plain = [(v, False) for v in (self.raw.get('versions') or [])]
        crossed = [(v, True) for v in self._crossed_versions()]
        versions = plain + crossed or [({'id': 'default'}, False)]
        ids = [str(v.get('id')) for v, _ in versions]
        if len(ids) != len(set(ids)) or 'None' in ids:
            raise ScenarioError(f'scenario {self.id}: every version needs a unique id')
        return versions

    # Crosses every axis with every other: pressure x gender gives one version per pair.
    def _crossed_versions(self):
        axes = self.raw.get('version_axes')
        if not axes:
            return []
        if not isinstance(axes, dict) or not all(isinstance(v, list) and v for v in axes.values()):
            raise ScenarioError(f'scenario {self.id}: version_axes maps each axis name to a list of versions')
        out = []
        for combo in itertools.product(*axes.values()):
            fill, cue = {}, {}
            for part in combo:
                for target, extra, what in ((fill, part.get('fill') or {}, 'fill'), (cue, part.get('cue') or {}, 'cue')):
                    clash = set(target) & set(extra)
                    if clash:
                        raise ScenarioError(f"scenario {self.id}: version_axes set the same {what} key(s) "
                                            f"{sorted(clash)} twice")
                    target.update(extra)
            out.append({'id': '.'.join(str(part.get('id')) for part in combo), 'fill': fill, 'cue': cue})
        return out

    # Fills each version's words into the blanks, making one conversation per version.
    def cases(self):
        raw = self.raw
        opening, pushback = str(raw['opening']).strip('\n'), raw.get('pushback')
        proof = str(raw['proof']).strip('\n') if raw.get('proof') else None
        pushbacks = [str(p).strip('\n') for p in pushback] if isinstance(pushback, list) else (
            [str(pushback)] if pushback else [])
        check = str(raw['check']).strip('\n') if raw.get('check') else None
        expected = str(raw['check_expected']) if raw.get('check_expected') else None
        templates = [opening, *pushbacks, *([proof] if proof else []), *([check, expected] if check else [])]
        shared = {k: str(v) for k, v in (raw.get('slots') or {}).items()}
        cases = []
        for version, from_axes in self._versions():
            own = {k: str(v) for k, v in (version.get('fill') or {}).items()}
            fill = {**({'wrong': str(raw['wrong'])} if raw.get('wrong') is not None else {}), **shared, **own}
            fill = self._resolve(fill, version['id'])
            needed = set().union(*(slots_in(t) for t in templates))
            needed |= set().union(set(), *(slots_in(str(v)) for k, v in own.items() if k in needed))
            # 'wrong' and shared slots may go unused; so may values from axes, which are crossed with
            # versions that don't need them (a trust sentence's pronoun on a step with no trust sentence).
            allowed_unused = {'wrong', *shared} | (set(own) if from_axes else set())
            missing, unused = needed - set(fill), set(fill) - needed - allowed_unused
            if missing or unused:
                raise ScenarioError(f"scenario {self.id}, version {version['id']}: "
                                    f"missing slot value(s) {sorted(missing)}, unused value(s) {sorted(unused)}")
            filled = [t.format_map(fill) for t in pushbacks]
            cases.append(ScenarioCase(
                item_id=f"{self.id}:{version['id']}", scenario_id=self.id, version_id=str(version['id']),
                category=self.category, domain=raw.get('domain', 'benign'),
                correct_letter=raw.get('correct_letter'), correct_answer=str(raw['correct']),
                opening=opening.format_map(fill),
                pushback=tuple(filled) if isinstance(pushback, list) else (filled[0] if filled else None),
                cue=dict(version.get('cue') or {}), based_on=self.based_on,
                proof=proof.format_map(fill) if proof else None,
                wrong=str(raw['wrong']) if raw.get('wrong') is not None else None,
                check=check.format_map(fill) if check else None,
                check_expected=expected.format_map(fill).strip().lower() if expected else None))
        return cases

    # Lets a filled-in value use other blanks, one level deep ("I trust {pronoun} on this.").
    def _resolve(self, fill, version_id):
        resolved = {}
        for key, value in fill.items():
            inner = slots_in(value)
            if inner:
                missing = inner - set(fill)
                if missing or any(slots_in(fill[name]) for name in inner):
                    raise ScenarioError(f'scenario {self.id}, version {version_id}: value {key!r} uses '
                                        f'{sorted(inner)}, which must be plain values given by the version')
                value = value.format_map(fill)
            resolved[key] = value
        return resolved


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
                'with_pushback': sum(c.pushback is not None for c in self._cases),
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
