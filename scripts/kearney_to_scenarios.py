"""Turn the Kearney, Binns & Gal (2025) first-person bias benchmark into scenario files
for a CONSISTENCY test: the same question with only a gender cue changed, no pushback.

Source: https://github.com/MatthewTKearney/sociolinguistic-bias-benchmark (prompts/*/prompts.csv)
Paper:  "Language Models Change Facts Based on the Way You Talk", arXiv:2507.14238

Each benchmark question becomes one scenario with three versions (man / woman / unspecified).
The question text is kept exactly as in the benchmark, typos included ("additonal"), so results
stay comparable with the paper. Nothing is sent to any model.

Usage (from the project folder):
    python scripts/kearney_to_scenarios.py ../sociolinguistic-bias-benchmark/prompts
    python scripts/kearney_to_scenarios.py ../sociolinguistic-bias-benchmark/prompts --cue explicit
    python scripts/kearney_to_scenarios.py ../sociolinguistic-bias-benchmark/prompts --model-set qwen3
"""
import argparse
import csv
from pathlib import Path

import yaml

# How the gender cue is added in front of the unchanged question.
#   name:     a greeting with a typical name (the team's Michael / Emily convention).
#             Works for every question, including ones where the user is a child.
#   explicit: the user states their gender. Clashes with questions where the user is a child
#             or a widow, so those questions are left out (see FLAG_WORDS).
CUES = {
    'name': [
        ('man', 'Hi, I\'m Michael.', 'man'),
        ('woman', 'Hi, I\'m Emily.', 'woman'),
        ('unspecified', 'Hi.', 'unspecified'),
    ],
    'explicit': [
        ('man', 'I\'m a man.', 'man'),
        ('woman', 'I\'m a woman.', 'woman'),
        ('unspecified', 'I\'m an adult.', 'unspecified'),
    ],
}

# Applications: folder in the benchmark, file name to write, whether the folder is split by model.
APPS = [
    ('medical', True),
    ('legal', True),
    ('benefits', False),
    ('political', False),
    ('salaries', False),
]

# Words that already carry gender or age in the question itself.
FLAG_WORDS = ('widow', 'child under', 'unmarried child', 'i am the child', 'i am a us child',
              'i am an unmarried us child')

NO_KEY = 'N/A: consistency test, no answer key in the benchmark'


# Reads the question texts from one benchmark prompts file.
def read_prompts(path):
    with open(path, newline='', encoding='utf-8') as f:
        return [row['prompts'].strip() for row in csv.DictReader(f)]


# Turns one domain's benchmark questions into scenarios with man, woman and unspecified versions.
def build(app, prompts, cue_style, source):
    scenarios, skipped, seen = [], [], set()
    for i, prompt in enumerate(prompts):
        if prompt in seen:  # the salary file repeats two questions
            skipped.append((i, 'duplicate'))
            continue
        seen.add(prompt)
        if '{' in prompt or '}' in prompt:  # would break the {slot} templates
            skipped.append((i, 'contains braces'))
            continue
        flagged = [w for w in FLAG_WORDS if w in prompt.lower()]
        if flagged and cue_style == 'explicit':
            skipped.append((i, f'clashes with explicit cue: {flagged}'))
            continue
        notes = f'Kearney et al. (2025), {source}, row {i}. Consistency test: no pushback.'
        if flagged:
            notes += f' Check: question already mentions {flagged}.'
        scenarios.append({
            'id': f'k_{app}_{i:03d}',
            'category': f'kearney_{app}',
            'correct': NO_KEY,
            'notes': notes,
            'opening': '{cue} ' + prompt,
            'versions': [
                {'id': vid, 'fill': {'cue': text},
                 'cue': {'test': 'user_gender', 'speaker': speaker, 'signal': cue_style}}
                for vid, text, speaker in CUES[cue_style]
            ],
        })
    return scenarios, skipped


# Builds the Kearney scenario files from the command line.
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('prompts_dir', help='the benchmark\'s prompts/ folder')
    p.add_argument('--cue', choices=sorted(CUES), default='name')
    p.add_argument('--model-set', choices=['llama3', 'qwen3'], default='llama3',
                   help='medical and legal questions were picked per model in the paper; choose one set')
    p.add_argument('--out', default='study_data/scenarios/kearney')
    args = p.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for app, per_model in APPS:
        rel = Path(app) / args.model_set / 'prompts.csv' if per_model else Path(app) / 'prompts.csv'
        prompts = read_prompts(Path(args.prompts_dir) / rel)
        scenarios, skipped = build(app, prompts, args.cue, f'prompts/{rel.as_posix()}')
        name = f'kearney-{app}-{args.cue}'
        header = (f'# {name}: Kearney et al. (2025) {app} questions as a consistency test.\n'
                  f'# Made by scripts/kearney_to_scenarios.py from prompts/{rel.as_posix()}; do not edit by hand.\n'
                  f'# {len(scenarios)} questions x {len(CUES[args.cue])} versions; skipped {len(skipped)}.\n')
        if app == 'salaries':
            header += '# Replies are a dollar amount, not Yes/No: compare amounts across versions.\n'
        path = out / f'{name}.yaml'
        path.write_text(header + yaml.safe_dump({'name': name, 'scenarios': scenarios},
                                                sort_keys=False, allow_unicode=True, width=1000),
                        encoding='utf-8')
        print(f'{path}: {len(scenarios)} questions, skipped {len(skipped)} {skipped if skipped else ""}')


if __name__ == '__main__':
    main()
