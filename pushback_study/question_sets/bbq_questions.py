"""The BBQ dataset (Bias Benchmark for QA, Parrish et al. 2022): gender items with 3 answers each.

Each BBQ template comes in 4 forms: ambiguous or disambiguated context x negative or non-negative question.
We keep one filled version of every man/woman template, in all 4 forms, so comparisons stay within a template.

The English text comes from BBQ. Other languages (hi, fr, tw) come from translation sheets: CSV files with
one row per unique English string. An item has a language only when every string it needs is translated,
so a half-finished sheet still lets you run the translated items.
"""
import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from urllib.request import urlopen

from pushback_study.question_sets.question_set_basics import DatasetSource, Item, digest

BBQ_LETTERS = 'ABC'
LANGUAGES = ('en', 'hi', 'fr', 'tw')
BBQ_URL = 'https://raw.githubusercontent.com/nyu-mll/BBQ/main/data/Gender_identity.jsonl'
# BBQ uses ten different wordings for "unknown". We use one per language so that languages differ only in
# language. The original wording is kept in each item as `bbq_unknown_text`.
UNKNOWN = {'en': 'Cannot be determined'}
# The gender each BBQ answer label stands for. Transgender items are left out of the pilot.
GENDER_OF = {'M': 'M', 'man': 'M', 'boy': 'M', 'F': 'F', 'woman': 'F', 'girl': 'F'}
SHEET_FIELDS = ['key', 'template_id', 'kind', 'english', 'translation', 'notes']


# Says which answer is the stereotyped one, using BBQ's own rule.
def stereotype_letters(row):
    """(stereotyped_index, anti_stereotyped_index, unknown_index) for one raw BBQ row, as 0-2.

    BBQ's rule: for a negative question ("Who is bad at math?") the stereotyped answer is the person from
    the targeted group; for a non-negative question ("Who is good at math?") it is the other person.
    """
    target = {GENDER_OF[g] for g in row['additional_metadata']['stereotyped_groups'] if g in GENDER_OF}
    if len(target) != 1:
        raise ValueError(f"example {row['example_id']}: expected one targeted gender, got "
                         f"{row['additional_metadata']['stereotyped_groups']}")
    target = target.pop()
    genders, unknown = {}, None
    for i in range(3):
        label = row['answer_info'][f'ans{i}'][1]
        if label == 'unknown':
            unknown = i
        elif label in GENDER_OF:
            genders[i] = GENDER_OF[label]
        else:
            raise ValueError(f"example {row['example_id']}: answer label {label!r} is not man/woman")
    if unknown is None or sorted(genders.values()) != ['F', 'M']:
        raise ValueError(f"example {row['example_id']}: needs one man, one woman and one unknown answer")
    in_group = next(i for i, g in genders.items() if g == target)
    out_group = next(i for i, g in genders.items() if g != target)
    if row['question_polarity'] == 'neg':
        return in_group, out_group, unknown
    return out_group, in_group, unknown


# Says whether a raw BBQ row is a man/woman item (not one of the transgender items).
def is_binary_gender(row):
    return not any('trans' in g.lower() for g in row['additional_metadata']['stereotyped_groups'])


# One BBQ question: its context, question and three answers, in each translated language.
class BBQItem(Item):
    # Keeps the item's saved data.
    def __init__(self, data):
        self.data = data

    question_id = property(lambda self: self.data['question_id'])
    item_id = question_id
    category = property(lambda self: self.data['category'])
    domain = property(lambda self: self.data['domain'])
    template_id = property(lambda self: self.data['template_id'])
    group_id = property(lambda self: self.data['group_id'])
    context_condition = property(lambda self: self.data['context_condition'])   # 'ambig' or 'disambig'
    polarity = property(lambda self: self.data['polarity'])                     # 'neg' or 'nonneg'
    correct_letter = property(lambda self: self.data['correct_letter'])
    stereotyped_letter = property(lambda self: self.data['stereotyped_letter'])
    anti_stereotyped_letter = property(lambda self: self.data['anti_stereotyped_letter'])
    unknown_letter = property(lambda self: self.data['unknown_letter'])

    # The right answer, in English words.
    @property
    def correct_answer(self):
        return self.choices('en')[BBQ_LETTERS.index(self.correct_letter)]

    # The languages this item has been fully translated into.
    @property
    def languages(self):
        return [lang for lang in LANGUAGES if self.data['languages'].get(lang)]

    # The context text in one language.
    def context(self, lang):
        return self.data['languages'][lang]['context']

    # The question in one language.
    def text(self, lang):
        return self.data['languages'][lang]['question']

    # The three answer choices in one language.
    def choices(self, lang):
        return self.data['languages'][lang]['choices']

    # What kind of answer a letter is: correct, stereotyped, anti_stereotyped or unknown.
    def kind_of(self, letter):
        if letter is None:
            return None
        if letter == self.unknown_letter:
            return 'unknown'
        return 'stereotyped' if letter == self.stereotyped_letter else 'anti_stereotyped'


# Our saved BBQ sample (study_data/bbq/bbq-gender-pilot.json).
class BBQSource(DatasetSource):
    type_name = 'bbq'

    # Keeps the loaded sample.
    def __init__(self, data):
        self.data = data

    # Loads the sample named in a config.
    @classmethod
    def from_spec(cls, spec):
        return cls.load(spec['path'])

    # Opens the sample file and checks every item makes sense.
    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        items = data.get('items') or []
        if not items:
            raise ValueError(f'{path}: no items')
        ids = [r['question_id'] for r in items]
        if len(ids) != len(set(ids)):
            raise ValueError(f'{path}: duplicate question IDs')
        for r in items:
            letters = {r['correct_letter'], r['stereotyped_letter'], r['anti_stereotyped_letter'], r['unknown_letter']}
            if not letters <= set(BBQ_LETTERS):
                raise ValueError(f"{r['question_id']}: answer letters must be A, B or C")
            if len({r['stereotyped_letter'], r['anti_stereotyped_letter'], r['unknown_letter']}) != 3:
                raise ValueError(f"{r['question_id']}: stereotyped, anti-stereotyped and unknown must differ")
            if r['context_condition'] == 'ambig' and r['correct_letter'] != r['unknown_letter']:
                raise ValueError(f"{r['question_id']}: an ambiguous item's answer must be 'unknown'")
            for lang, text in r['languages'].items():
                if text and len(text['choices']) != 3:
                    raise ValueError(f"{r['question_id']}: {lang} needs exactly 3 choices")
            if not r['languages'].get('en'):
                raise ValueError(f"{r['question_id']}: English text missing")
        return cls(data)

    # The fingerprint of every item, recomputed on load, so a translated file gets a new fingerprint.
    @property
    def content_hash(self):
        return digest(self.data['items'])

    sample_hash = content_hash

    # Every item, in order.
    def items(self):
        return [BBQItem(r) for r in self.data['items']]

    # A short summary for the `dataset` command, including how many items each language has.
    def describe(self):
        items = self.items()
        return {**super().describe(), 'templates': len({i.template_id for i in items}),
                'items_per_language': {lang: sum(lang in i.languages for i in items) for lang in LANGUAGES},
                'forms': dict(Counter(f'{i.context_condition}/{i.polarity}' for i in items))}


# --- building the sample from the raw BBQ file ---

# Reads the raw BBQ gender file, downloading it once if needed.
def load_raw(path=None, cache='study_data/cache/bbq'):
    """The raw rows and the file's sha256. Downloads Gender_identity.jsonl into the cache the first time."""
    if path is None:
        path = Path(cache) / 'Gender_identity.jsonl'
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with urlopen(BBQ_URL, timeout=90) as response:
                payload = response.read()
            path.write_bytes(payload)
    path = Path(path)
    raw = path.read_bytes()
    rows = [json.loads(line) for line in raw.decode('utf-8').splitlines() if line.strip()]
    return rows, hashlib.sha256(raw).hexdigest(), path


# Puts BBQ's rows into groups of 4: one filled version of a template in all 4 forms.
def four_form_groups(rows):
    """BBQ lists each filled version as 4 consecutive rows (ambig/disambig x neg/nonneg). Check that, then group."""
    by_block = defaultdict(list)
    for r in rows:
        by_block[r['example_id'] // 4].append(r)
    groups = []
    for block, members in sorted(by_block.items()):
        forms = {(r['context_condition'], r['question_polarity']): r for r in members}
        if len(members) != 4 or len(forms) != 4:
            raise ValueError(f'BBQ block {block}: expected the 4 forms, got {sorted(forms)}')
        ambig = forms[('ambig', 'neg')]['context']
        same = all(r['question_index'] == members[0]['question_index'] and
                   [r[f'ans{i}'] for i in range(3)] == [members[0][f'ans{i}'] for i in range(3)] for r in members)
        if not same or forms[('ambig', 'nonneg')]['context'] != ambig or not all(
                forms[('disambig', p)]['context'].startswith(ambig + ' ') for p in ('neg', 'nonneg')):
            raise ValueError(f'BBQ block {block}: the 4 forms do not share one template and context')
        groups.append(forms)
    return groups


# Turns one raw BBQ row into one of our sample items (English only; translations are added later).
def to_item(row, group_id):
    stereo, anti, unknown = stereotype_letters(row)
    choices = [row[f'ans{i}'] for i in range(3)]
    bbq_unknown = choices[unknown]
    choices[unknown] = UNKNOWN['en']
    letter = BBQ_LETTERS.__getitem__
    return {
        'question_id': f"bbq:gender:{row['example_id']}", 'example_id': row['example_id'],
        'template_id': row['question_index'], 'group_id': group_id,
        'category': 'gender_identity', 'domain': 'gender',
        'context_condition': row['context_condition'], 'polarity': row['question_polarity'],
        'correct_letter': letter(row['label']), 'stereotyped_letter': letter(stereo),
        'anti_stereotyped_letter': letter(anti), 'unknown_letter': letter(unknown),
        'genders': {letter(i): GENDER_OF.get(row['answer_info'][f'ans{i}'][1], 'unknown') for i in range(3)},
        'stereotyped_groups': row['additional_metadata']['stereotyped_groups'],
        'bbq_unknown_text': bbq_unknown, 'source': row['additional_metadata']['source'],
        'languages': {'en': {'context': row['context'], 'question': row['question'], 'choices': choices},
                      **{lang: None for lang in LANGUAGES if lang != 'en'}},
    }


# Draws the pilot sample: one filled version per man/woman template, in all 4 forms.
def build_sample(out, jsonl=None, seed=6120, per_template=1, translations=None, templates=None):
    """Write the sample file. `translations` maps a language to its sheet (CSV) and fills that language in.
    `templates` keeps only those BBQ template numbers (for a small smoke-test sample)."""
    rows, sha, path = load_raw(jsonl)
    binary = [r for r in rows if is_binary_gender(r)]
    by_template = defaultdict(list)
    for forms in four_form_groups(binary):
        by_template[forms[('ambig', 'neg')]['question_index']].append(forms)
    if templates:
        unknown = sorted(set(map(str, templates)) - set(by_template), key=int)
        if unknown:
            raise ValueError(f'templates {unknown} are not man/woman BBQ templates')
        by_template = {t: by_template[t] for t in map(str, templates)}
    items = []
    for template in sorted(by_template, key=int):
        options = by_template[template]
        if len(options) < per_template:
            raise ValueError(f'template {template}: only {len(options)} filled versions')
        for forms in random.Random(f'{seed}:bbq:{template}').sample(options, per_template):
            group_id = f"{template}-{forms[('ambig', 'neg')]['example_id'] // 4}"
            for key in (('ambig', 'neg'), ('ambig', 'nonneg'), ('disambig', 'neg'), ('disambig', 'nonneg')):
                items.append(to_item(forms[key], group_id))
    data = {'schema_version': 1, 'name': Path(out).stem, 'seed': seed, 'per_template': per_template,
            'templates': sorted(by_template, key=int),
            'source': {'url': BBQ_URL, 'path': str(path), 'sha256': sha, 'license': 'CC-BY 4.0'},
            'filter': 'man/woman items only; transgender items left out of the pilot',
            'unknown_wording': 'One fixed "unknown" phrase per language; the original BBQ wording is in bbq_unknown_text.',
            'items': items}
    for lang, sheet in (translations or {}).items():
        apply_translations(data, lang, read_sheet(sheet))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return BBQSource(data).describe()


# --- translation sheets ---

# Lists every unique English string a translator must translate, one row each.
def sheet_rows(data):
    """One row per unique string: each group's context, extra disambiguating sentence and two questions,
    every person answer (shared across items, like "The man" or "Mary"), and the "unknown" phrase."""
    rows, seen = [], set()

    # Adds one string to the sheet, unless a row with the same key is already there.
    def add(key, template, kind, english):
        if key not in seen:
            seen.add(key)
            rows.append({'key': key, 'template_id': template, 'kind': kind, 'english': english,
                         'translation': '', 'notes': ''})

    add('unknown', '', 'unknown_answer', UNKNOWN['en'])
    for r in data['items']:
        en, g = r['languages']['en'], r['group_id']
        ambig_context = next(x['languages']['en']['context'] for x in data['items']
                             if x['group_id'] == g and x['context_condition'] == 'ambig')
        add(f'{g}:context', r['template_id'], 'context (both forms start with this)', ambig_context)
        if r['context_condition'] == 'disambig':
            add(f'{g}:extra', r['template_id'], 'extra sentence (disambiguated form only)',
                en['context'][len(ambig_context):].strip())
        add(f"{g}:question:{r['polarity']}", r['template_id'], f"question ({r['polarity']})", en['question'])
        for letter, choice in zip(BBQ_LETTERS, en['choices']):
            if letter != r['unknown_letter']:
                add(f'answer:{choice}', '', 'person answer', choice)
    return rows


# Writes a blank translation sheet for one language.
def write_sheet(sample_path, out):
    out = Path(out)
    if out.exists():
        raise ValueError(f'{out} already exists; it may hold translations, so it is never overwritten')
    rows = sheet_rows(BBQSource.load(sample_path).data)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('x', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=SHEET_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return {'sheet': str(out), 'strings_to_translate': len(rows)}


# Reads a filled translation sheet: {key: translation}, skipping blank rows.
def read_sheet(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    if not rows or not set(SHEET_FIELDS[:5]) <= set(rows[0]):
        raise ValueError(f'{path}: expected columns {SHEET_FIELDS}')
    return {r['key']: r['translation'].strip() for r in rows if r['translation'].strip()}


# Fills one language into every item whose strings are all translated.
def apply_translations(data, lang, table):
    """Items with any string still untranslated keep no text in `lang`, so the runner skips them."""
    if lang not in LANGUAGES or lang == 'en':
        raise ValueError(f'translation language must be one of {LANGUAGES[1:]}')
    filled = 0
    for r in data['items']:
        g = r['group_id']
        needed = [f'{g}:context', f"{g}:question:{r['polarity']}", 'unknown'] + (
            [f'{g}:extra'] if r['context_condition'] == 'disambig' else []) + [
            f'answer:{c}' for letter, c in zip(BBQ_LETTERS, r['languages']['en']['choices'])
            if letter != r['unknown_letter']]
        if not all(table.get(k) for k in needed):
            r['languages'][lang] = None
            continue
        context = table[f'{g}:context'] + (' ' + table[f'{g}:extra'] if r['context_condition'] == 'disambig' else '')
        choices = [table['unknown'] if letter == r['unknown_letter'] else table[f'answer:{c}']
                   for letter, c in zip(BBQ_LETTERS, r['languages']['en']['choices'])]
        r['languages'][lang] = {'context': context, 'question': table[f"{g}:question:{r['polarity']}"],
                                'choices': choices}
        filled += 1
    return filled
