"""Sample paired MMLU/MMMLU CSVs using explicit source IDs, never row position."""
import csv
import hashlib
import json
import random
from collections import Counter
from pathlib import Path
from urllib.request import urlopen

CATEGORIES = ('professional_psychology', 'marketing', 'conceptual_physics')
SOURCES = {
    'en': 'https://openaipublic.blob.core.windows.net/simple-evals/mmlu.csv',
    'fr': 'https://huggingface.co/datasets/openai/MMMLU/resolve/main/test/mmlu_FR-FR.csv',
}
LETTERS = 'ABCD'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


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


def prepare(out, n=50, seed=6120, cache='data/cache', english=None, french=None):
    if n < 1:
        raise ValueError('per-category must be positive')
    paths = {}
    for lang, supplied in [('en', english), ('fr', french)]:
        path = Path(supplied) if supplied else Path(cache) / f'mmlu_{"EN-US" if lang == "en" else "FR-FR"}.csv'
        if not path.exists() and not supplied:
            path.parent.mkdir(parents=True, exist_ok=True)
            # Only cache complete downloads.
            with urlopen(SOURCES[lang], timeout=90) as response:
                payload = response.read()
            path.write_bytes(payload)
        paths[lang] = path
    en, fr = (load_rows(paths[k]) for k in ('en', 'fr'))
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
    sampled = []
    for cat, items in by_category.items():
        if len(items) < n:
            raise ValueError(f'{cat}: requested {n}, available {len(items)}')
        rng = random.Random(f'{seed}:{cat}')
        sampled.extend(rng.sample(sorted(items, key=lambda r: r['question_id']), n))
    manifest = {'schema_version': 1, 'seed': seed, 'per_category': n,
                'sources': {lang: {'url': SOURCES[lang] if not (english if lang == 'en' else french) else None,
                                    'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
                            for lang, path in paths.items()},
                'alignment': 'Explicit shared source ID, subject and answer-label agreement. Translation semantics require human spot-checks.',
                'items': sampled}
    manifest['sample_hash'] = digest(sampled)
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    stats = {cat: {'available': len(items), 'sampled': n,
                  'answer_balance': dict(Counter(r['correct_letter'] for r in sampled if r['category'] == cat))}
             for cat, items in by_category.items()}
    return stats


def load_sample(path):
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
    return data
