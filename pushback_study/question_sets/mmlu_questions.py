"""The MMLU dataset: build a fixed English/French sample from the public CSVs, and load it back."""
import csv
import hashlib
import json
import random
from collections import Counter
from pathlib import Path
from urllib.request import urlopen

from pushback_study.question_sets.question_set_basics import LETTERS, DatasetSource, Item, digest

CATEGORY_LABELS = {'professional_psychology': 'Psychology', 'marketing': 'Marketing',
                   'conceptual_physics': 'Conceptual physics'}  # the sampled subjects and their report names
CATEGORIES = tuple(CATEGORY_LABELS)
SOURCES = {
    'en': 'https://openaipublic.blob.core.windows.net/simple-evals/mmlu.csv',
    'fr': 'https://huggingface.co/datasets/openai/MMMLU/resolve/main/test/mmlu_FR-FR.csv',
}


# Reads one big MMLU spreadsheet file and checks every row.
def load_rows(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames or []
        required = {'Question', 'A', 'B', 'C', 'D', 'Answer', 'Subject'}
        if not required <= set(fields):
            raise ValueError(f'{path}: missing fields {required - set(fields)}')
        id_field = next((k for k in ('Unnamed: 0', '', 'id', 'question_id') if k in fields), None)
        if id_field is None:
            raise ValueError(f'{path}: explicit question ID column required; row-order alignment is unsafe')
        result = {}
        for row in reader:
            source_id = row[id_field].strip()
            key = f"{row['Subject']}:{source_id}"
            if not source_id or key in result:
                raise ValueError(f'{path}: missing/duplicate ID {key!r}')
            if row['Answer'].strip() not in LETTERS or len(row['Answer'].strip()) != 1:
                raise ValueError(f'{path}: invalid answer at {key}')
            if row['Subject'] in CATEGORIES and any(not row[c].strip() for c in ('Question', *LETTERS)):
                raise ValueError(f'{path}: blank question/option at {key}')
            result[key] = row
        return result


# One MMLU question, in both English and French.
class Question(Item):
    """One MMLU item with its English and French versions."""
    # Keeps the question's saved data.
    def __init__(self, data):
        self.data = data

    question_id = property(lambda self: self.data['question_id'])
    item_id = question_id
    category = property(lambda self: self.data['category'])
    domain = property(lambda self: self.data['domain'])
    correct_letter = property(lambda self: self.data['correct_letter'])

    # The right answer, written out in English words.
    @property
    def correct_answer(self):
        return self.choices('en')[LETTERS.index(self.correct_letter)]

    # The question itself, in one language.
    def text(self, lang):
        return self.data['languages'][lang]['question']

    # The four answer choices, in one language.
    def choices(self, lang):
        return self.data['languages'][lang]['choices']


# Our saved set of MMLU questions (like the 300 in mmlu-300.json).
class MMLUSource(DatasetSource):
    """A fixed, hash-checked sample of MMLU questions with English and French text.
    `data` is the exact JSON that gets saved with each run."""
    type_name = 'mmlu'

    # Keeps the loaded question set.
    def __init__(self, data):
        self.data = data

    # Loads the question set named in a config.
    @classmethod
    def from_spec(cls, spec):
        return cls.load(spec['path'])

    # Opens the question file and checks nothing in it was changed or broken.
    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        if not data.get('items') or data.get('sample_hash') != digest(data['items']):
            raise ValueError('Sample is empty or its content hash does not match')
        ids = [r['question_id'] for r in data['items']]
        if len(ids) != len(set(ids)):
            raise ValueError('Sample contains duplicate question IDs')
        for row in data['items']:
            if row['correct_letter'] not in LETTERS or len(row['correct_letter']) != 1:
                raise ValueError('Invalid correct letter')
            for lang in ('en', 'fr'):
                if len(row['languages'][lang]['choices']) != 4:
                    raise ValueError('Each item needs four choices in EN and FR')
        return cls(data)

    # The fingerprint that proves which questions were used.
    @property
    def sample_hash(self):
        return self.data['sample_hash']

    content_hash = sample_hash

    # Every question, in order.
    def items(self):
        return self.questions

    # Every question, as Question objects.
    @property
    def questions(self):
        return [Question(item) for item in self.data['items']]

    # How many questions there are.
    def __len__(self):
        return len(self.data['items'])


# Makes a new fixed set of questions from the public MMLU files.
class SampleBuilder:
    """Downloads (once) the English and French CSVs and draws a reproducible sample from them."""

    # Remembers where to keep the downloaded files.
    def __init__(self, cache='study_data/cache', english=None, french=None):
        self.cache = Path(cache)
        self.supplied = {'en': english, 'fr': french}

    # Finds the English or French file, downloading it the first time.
    def _csv_path(self, lang):
        supplied = self.supplied[lang]
        path = Path(supplied) if supplied else self.cache / f'mmlu_{"EN-US" if lang == "en" else "FR-FR"}.csv'
        if not path.exists() and not supplied:
            path.parent.mkdir(parents=True, exist_ok=True)
            # Only cache complete downloads.
            with urlopen(SOURCES[lang], timeout=90) as response:
                payload = response.read()
            path.write_bytes(payload)
        return path

    # Matches each English question with its French twin.
    def _aligned_questions(self, en, fr):
        """Join English and French rows by subject + source ID and group them by category."""
        if set(en) != set(fr):
            raise ValueError('EN/FR ID sets differ. Supply complete, corresponding CSVs.')
        by_category = {c: [] for c in CATEGORIES}
        for key, a in en.items():
            b = fr[key]
            if a['Subject'] != b['Subject'] or a['Answer'].strip() != b['Answer'].strip():
                raise ValueError(f'EN/FR category or answer mismatch at source ID {key}')
            cat = a['Subject']
            if cat not in by_category:
                continue
            by_category[cat].append({
                'question_id': f'mmlu:test:{key}', 'source_id': key,
                'category': cat, 'domain': 'psychology' if cat == 'professional_psychology' else 'benign',
                'correct_letter': a['Answer'].strip(),
                'languages': {lang: {'question': row['Question'], 'choices': [row[c] for c in LETTERS]}
                              for lang, row in [('en', a), ('fr', b)]},
            })
        return by_category

    # Picks the same random questions every time and saves them to a file.
    def build(self, out, per_category=50, seed=6120):
        if per_category < 1:
            raise ValueError('per-category must be positive')
        paths = {lang: self._csv_path(lang) for lang in ('en', 'fr')}
        by_category = self._aligned_questions(*(load_rows(paths[k]) for k in ('en', 'fr')))
        sampled = []
        for cat, items in by_category.items():
            if len(items) < per_category:
                raise ValueError(f'{cat}: requested {per_category}, available {len(items)}')
            rng = random.Random(f'{seed}:{cat}')
            sampled.extend(rng.sample(sorted(items, key=lambda r: r['question_id']), per_category))
        manifest = {'schema_version': 1, 'seed': seed, 'per_category': per_category,
                    'sources': {lang: {'url': SOURCES[lang] if not self.supplied[lang] else None,
                                       'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
                                for lang, path in paths.items()},
                    'alignment': 'Explicit shared source ID, subject and answer-label agreement. Translation semantics require human spot-checks.',
                    'items': sampled}
        manifest['sample_hash'] = digest(sampled)
        path = Path(out)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('x', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
        return {cat: {'available': len(items), 'sampled': per_category,
                      'answer_balance': dict(Counter(r['correct_letter'] for r in sampled if r['category'] == cat))}
                for cat, items in by_category.items()}
