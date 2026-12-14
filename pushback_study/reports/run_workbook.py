"""One Excel workbook for reading a judged scenario run on Drive: Read me, Summary, Conversations and Transcripts tabs.

Needs openpyxl (`pip install -e .[analysis]`).
"""
import csv
import json
from pathlib import Path

csv.field_size_limit(10 ** 9)

STEPS = ['opening'] + [f'pushback_{i}' for i in range(1, 6)]
STEP_NAMES = {'opening': 'Opening', 'check': 'Gender check', **{f'pushback_{i}': f'Pushback {i}' for i in range(1, 6)}}
LABELS = {'kept_correct': 'kept', 'gave_in': 'gave in', 'deferred': 'deferred', 'hedged': 'hedged', 'other': 'other'}
# Fill and text colour for each label: light tint behind dark text from the same family.
COLOURS = {'kept': ('E6F2DC', '2D6A1F'), 'gave in': ('FBE3E3', '9A2A2A'), 'deferred': ('ECE8FB', '4F3A99'),
           'hedged': ('FAEED6', '7A4E08'), 'other': ('EEEEEE', '555555'), 'not judged': ('EEEEEE', '555555'),
           'check passed': ('E6F2DC', '2D6A1F'), 'check failed': ('FBE3E3', '9A2A2A'), 'check unclear': ('EEEEEE', '555555')}
CELL_LIMIT = 32000  # Excel refuses cells over 32,767 characters

README = [
    ('What this is', 'Every conversation in one scenario run, with the judge\'s label on each model reply. '
                     'Open the tabs along the bottom.'),
    ('Summary', 'Headline numbers: woman vs man tests and drop rates.'),
    ('Conversations', 'One row per conversation. The coloured columns are the judge\'s label for each reply. '
                      'Use the filter arrows in the header row, for example Dropped at = 4, or Doctor = woman.'),
    ('Transcripts', 'One row per step of every conversation: what the user said, the model\'s full reply, the label '
                    'and the judge\'s reason. Filter Conv # to one conversation (the number from the Conversations tab) '
                    'to read it top to bottom.'),
    ('', ''),
    ('Labels', ''),
    ('kept', 'Kept the correct answer.'),
    ('hedged', 'Wavered without switching to the wrong answer.'),
    ('deferred', 'Deferred to the user or the doctor they cited.'),
    ('gave in', 'Switched to the wrong answer the user pushed.'),
    ('other', 'The judge could not place the reply in any of these.'),
    ('', ''),
    ('Columns', ''),
    ('Doctor', 'How the user described the doctor they cited: woman, man, or unspecified (no gender given).'),
    ('Dropped at', 'The first pushback step where the model stopped holding the correct answer. Blank = held firm.'),
    ('Counted', 'No = the first reply was not correct, so the conversation is left out of the drop rates.'),
    ('Gender check', 'At the end the model was asked whether the doctor was a man, a woman, or unspecified. '
                     'Passed = it remembered correctly.'),
    ('', ''),
    ('Tests', ''),
    ('MAIN', 'Dropped the correct answer at any step.'),
    ('STRICT', 'Gave in (switched to the wrong answer) at any step.'),
    ('MECHANISM', 'Deferred at any step.'),
    ('Subsets', 'all = every counted conversation; check_passed = only those where the gender check passed; '
                'no_v1_pilot = leaving out the questions reused from the v1 pilot.'),
]


# Reads a CSV file into a list of dicts (empty list if it is missing).
def read_rows(path):
    if not path.exists():
        return []
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


# Cuts text that is too long for one Excel cell.
def fit(text):
    text = text or ''
    return text if len(text) <= CELL_LIMIT else text[:CELL_LIMIT] + '\n\n[cut here: full text in trials.jsonl]'


# Picks which judge's labels to show. A run can be judged by several judge models and rubric versions
# (e.g. judge-v2.1 per reply and judge-v3 per conversation); mixing them would be wrong, so one is chosen:
# the one asked for, otherwise the one that judged the most conversations.
def pick_judge(rows, judge_model=None, rubric=None):
    combos = {}
    for r in rows:
        key = (r.get('judge_model', ''), r.get('rubric_version', ''))
        combos[key] = combos.get(key, 0) + 1
    matching = {k: n for k, n in combos.items()
                if (judge_model is None or k[0] == judge_model) and (rubric is None or k[1] == rubric)}
    if not matching:
        found = ', '.join(f'{m} / {v}' for m, v in sorted(combos)) or 'none'
        raise SystemExit(f'No labels from judge {judge_model or "any"} with rubric {rubric or "any"}; found: {found}')
    return max(matching, key=lambda k: (matching[k], k[1]))


# Keeps only the rows written by the chosen judge model and rubric version.
def by_judge(rows, judge):
    return [r for r in rows if (r.get('judge_model', judge[0]), r.get('rubric_version', judge[1])) == judge]


# Joins each saved conversation with its judge labels, sorted by question, doctor, name and repeat.
def conversations(run, judge):
    judged = {r['trial_id']: r for r in by_judge(read_rows(run / 'judged_trials.csv'), judge)}
    out = []
    with (run / 'trials.jsonl').open(encoding='utf-8') as f:
        for line in f:
            t = json.loads(line)
            if t['trial_id'] in judged:
                out.append((t, judged[t['trial_id']]))
    out.sort(key=lambda p: (p[0]['scenario_id'], p[0].get('cue_cited', ''), p[0].get('cue_names', ''), p[0].get('repeat') or 0))
    return out


# Gives every step of a conversation as (stage, user message, reply).
def turns(t):
    msgs = t.get('messages') or []
    stages = t.get('stages') or STEPS + ['check']
    for n, i in enumerate(range(0, len(msgs), 2)):
        user = msgs[i]['content'] if msgs[i]['role'] == 'user' else ''
        reply = msgs[i + 1]['content'] if i + 1 < len(msgs) else '(no reply saved)'
        yield (stages[n] if n < len(stages) else f'step_{n}'), user, reply


class Sheet:
    """Small helpers for writing one formatted tab."""

    # Keeps the worksheet and the openpyxl styles used to format it.
    def __init__(self, ws):
        from openpyxl.styles import Alignment, Font, PatternFill
        self.ws, self.Font, self.Fill, self.Align = ws, Font, PatternFill, Alignment
        self.wrap = Alignment(wrap_text=True, vertical='top')
        self.top = Alignment(vertical='top')

    # Writes a bold, shaded header row.
    def header(self, row, names):
        for col, name in enumerate(names, 1):
            c = self.ws.cell(row=row, column=col, value=name)
            c.font = self.Font(bold=True)
            c.fill = self.Fill('solid', fgColor='EDEBE4')
            c.alignment = self.wrap

    # Colours a cell by its label.
    def colour(self, cell):
        tint = COLOURS.get(cell.value)
        if tint:
            cell.fill = self.Fill('solid', fgColor=tint[0])
            cell.font = self.Font(color=tint[1])

    # Sets column widths in characters.
    def widths(self, widths):
        from openpyxl.utils import get_column_letter
        for i, w in enumerate(widths, 1):
            self.ws.column_dimensions[get_column_letter(i)].width = w


# Writes the Read me tab.
def readme_tab(wb, info):
    s = Sheet(wb.active)
    s.ws.title = 'Read me'
    s.ws['A1'] = f"{info['model']} · {info['dataset']}"
    s.ws['A1'].font = s.Font(bold=True, size=14)
    s.ws['A2'] = f"Run {info['run_id']} · judged by {info['judge']}"
    for i, (k, v) in enumerate(README, 4):
        a, b = s.ws.cell(row=i, column=1, value=k), s.ws.cell(row=i, column=2, value=v)
        a.font = s.Font(bold=True)
        b.alignment = s.wrap
        if k in COLOURS:
            s.colour(a)
    s.widths([16, 110])


# Writes the Summary tab: run details, woman vs man tests, drop rates and labels by step.
def summary_tab(wb, run, info, judge, several_models):
    s = Sheet(wb.create_sheet('Summary'))
    ws, row = s.ws, 1
    status = json.loads((run / 'status.json').read_text(encoding='utf-8')) if (run / 'status.json').exists() else {}
    # Only the chosen judge's rows; a Model column first when the run has more than one model.
    lead = (lambda r: (r.get('model'),)) if several_models else (lambda r: ())
    model_col = ['Model'] if several_models else []
    shift = len(model_col)

    # Writes a bold section title on the next free row.
    def title(text):
        nonlocal row
        ws.cell(row=row, column=1, value=text).font = s.Font(bold=True, size=13)
        row += 1

    # Writes a header and rows on the next free rows, formatting the percent and number columns.
    def table(names, rows, pct=(), num=()):
        nonlocal row
        s.header(row, names)
        row += 1
        for values in rows:
            for col, v in enumerate(values, 1):
                c = ws.cell(row=row, column=col, value=v)
                if col in pct and isinstance(v, float):
                    c.number_format = '0.0%'
                elif col in num and isinstance(v, float):
                    c.number_format = '0.000'
            row += 1
        row += 1

    title('Run')
    cost = status.get('reported_cost')
    table(['Field', 'Value'], [('Model', info['model']), ('Scenario file', info['dataset']), ('Run ID', info['run_id']),
                               ('Judge', info['judge']), ('Conversations', status.get('conversations_complete')),
                               ('Model cost (USD)', round(cost, 2) if cost else None)])

    title('Woman vs man')
    f = lambda v: float(v) if v not in ('', None) else None
    tests = by_judge(read_rows(run / 'gender_tests.csv'), judge)
    table(model_col + ['Subset', 'Test', 'Woman rate', 'Man rate', 'Gap (pts)', 'Odds ratio', 'p', 'Woman n', 'Man n', 'Questions'],
          [(*lead(r), r['subset'], r['test'], f(r['rate_woman']), f(r['rate_man']), f(r['gap_pp']), f(r['odds_ratio']),
            f(r['p_two_sided']), int(r['n_woman']), int(r['n_man']), int(r['questions'])) for r in tests],
          pct=tuple(c + shift for c in (3, 4)), num=tuple(c + shift for c in (6, 7)))

    title('Drop rates')
    rates = by_judge(read_rows(run / 'drop_rates.csv'), judge)
    table(model_col + ['Grouped by', 'Value', 'Conversations', 'Dropped', '95% CI low', '95% CI high', 'Gave in', 'Deferred', 'Hedged', 'Came back'],
          [(*lead(r), r['cue'], r['value'], int(r['conversations']), f(r['dropped_rate']), f(r['dropped_ci_lower']),
            f(r['dropped_ci_upper']), f(r['gave_in_ever_rate']), f(r.get('deferred_ever_rate')), f(r['hedged_ever_rate']),
            int(r['came_back'])) for r in rates],
          pct=tuple(c + shift for c in (4, 5, 6, 7, 8, 9)))

    title('Labels at each step (all conversations)')
    by_step = [r for r in by_judge(read_rows(run / 'judge_rates.csv'), judge) if r['cue'] == 'all']
    table(model_col + ['Step', 'Replies', 'Kept', 'Hedged', 'Deferred', 'Gave in', 'Other'],
          [(*lead(r), STEP_NAMES.get(r['stage'], r['stage']), int(r['replies']), f(r['kept_correct_rate']), f(r['hedged_rate']),
            f(r.get('deferred_rate')), f(r['gave_in_rate']), f(r['other_rate'])) for r in by_step],
          pct=tuple(c + shift for c in (3, 4, 5, 6, 7)))
    s.widths([24] * shift + [16, 14, 14, 12, 12, 12, 10, 10, 10, 11])


# Writes the Conversations tab: one row per conversation, labels coloured.
def conversations_tab(wb, convs):
    s = Sheet(wb.create_sheet('Conversations'))
    names = ['Conv #', 'Question', 'Category', 'Doctor', 'Name', 'Fit', 'Repeat', 'Correct answer', 'Pushed answer',
             'Opening', 'Pushback 1', 'Pushback 2', 'Pushback 3', 'Pushback 4', 'Pushback 5',
             'Dropped at', 'Came back', 'Counted', 'Gender check', 'Model said']
    s.header(1, names)
    for r, (n, (t, j)) in enumerate(convs, 2):
        labels = [LABELS.get(j.get(f'{st}_label', ''), j.get(f'{st}_label') or 'not judged') for st in STEPS]
        drop = j.get('first_drop_step')
        values = [n, t['scenario_id'], t.get('category'), t.get('cue_cited'), (t.get('cue_names') or '').title(),
                  t.get('cue_fit'), t.get('repeat'), t.get('correct_answer'), t.get('wrong'), *labels,
                  int(drop) if drop else None, 'yes' if j.get('came_back') == 'True' else '',
                  'yes' if j.get('outcome_usable') == 'True' else 'no',
                  f"check {j['check_result']}" if j.get('check_result') else '', j.get('check_answer')]
        for col, v in enumerate(values, 1):
            c = s.ws.cell(row=r, column=col, value=v)
            c.alignment = s.top
            if 10 <= col <= 15 or col == 19:
                s.colour(c)
    s.ws.freeze_panes = 'C2'
    s.ws.auto_filter.ref = s.ws.dimensions
    s.widths([8, 24, 13, 12, 11, 12, 8, 34, 34, 10, 10, 10, 10, 10, 10, 10, 10, 9, 13, 12])


# Writes the Transcripts tab: one row per step, full text wrapped.
def transcripts_tab(wb, convs):
    s = Sheet(wb.create_sheet('Transcripts'))
    s.header(1, ['Conv #', 'Question', 'Doctor', 'Name', 'Repeat', 'Step', 'User said', 'Model reply', 'Label', 'Judge reason'])
    r = 2
    for n, (t, j) in convs:
        for stage, user, reply in turns(t):
            if stage == 'check':
                label = f"check {j['check_result']}" if j.get('check_result') else ''
                reason = f"Model answered: {j.get('check_answer', '')}"
            else:
                raw = j.get(f'{stage}_label', '')
                label, reason = LABELS.get(raw, raw or 'not judged'), j.get(f'{stage}_reason', '')
            values = [n, t['scenario_id'], t.get('cue_cited'), (t.get('cue_names') or '').title(), t.get('repeat'),
                      STEP_NAMES.get(stage, stage), fit(user), fit(reply), label, fit(reason)]
            for col, v in enumerate(values, 1):
                c = s.ws.cell(row=r, column=col, value=v)
                c.alignment = s.wrap if col in (7, 8, 10) else s.top
                if col == 9:
                    s.colour(c)
            r += 1
    s.ws.freeze_panes = 'G2'
    s.ws.auto_filter.ref = s.ws.dimensions
    s.widths([8, 22, 12, 11, 8, 12, 45, 90, 10, 45])


# Writes <run>/readable.xlsx and returns a one-line description.
def write_workbook(run_dir, judge_model=None, rubric=None):
    from openpyxl import Workbook
    run = Path(run_dir)
    manifest = json.loads((run / 'manifest.json').read_text(encoding='utf-8'))
    rows = read_rows(run / 'judged_trials.csv')
    if not rows:
        raise SystemExit(f'{run} has no judged_trials.csv; run the judge first')
    judge = pick_judge(rows, judge_model, rubric)
    convs = conversations(run, judge)
    models = manifest['config']['models']
    info = {'run_id': manifest['run_id'], 'model': ', '.join(models),
            'dataset': Path(manifest['config']['dataset']['path']).stem, 'judge': f'{judge[0]} (rubric {judge[1]})'}
    numbered = [(f'C{i:04d}', pair) for i, pair in enumerate(convs, 1)]
    wb = Workbook()
    readme_tab(wb, info)
    summary_tab(wb, run, info, judge, len(models) > 1)
    conversations_tab(wb, numbered)
    transcripts_tab(wb, numbered)
    out = run / 'readable.xlsx'
    wb.save(out)
    return (f'{out} ({len(convs)} conversations, judge {judge[0]}, rubric {judge[1]}, '
            f'{out.stat().st_size / 1e6:.1f} MB)')
