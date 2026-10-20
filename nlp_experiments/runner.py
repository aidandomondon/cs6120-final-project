"""Append-only call journal, reproducible pairing and resumable experiments."""
import csv
import hashlib
import json
import random
import uuid
import threading
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from .client import MockClient
from .data import LETTERS, digest, load_sample
from .prompts import TEMPLATES, ENGLISH_NEUTRAL, VERSION, initial_prompt, followup_prompt, parse_answer

_journal_lock = threading.Lock()


def now():
    return datetime.now(timezone.utc).isoformat()


def append(path, row):
    import os
    with _journal_lock, Path(path).open('a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')
        f.flush()
        os.fsync(f.fileno())


def read_log(path):
    if not Path(path).exists():
        return []
    lines = Path(path).read_text(encoding='utf-8').splitlines()
    rows = []
    for index, line in enumerate(lines):
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            # Never silently append after a partial row following a crash.
            raise ValueError(f'{path}: malformed journal line {index + 1}; preserve file and repair trailing fragment before resuming') from None
    return rows


def write_csv(path, rows, fields=None):
    rows = list(rows)
    fields = fields or sorted({k for r in rows for k in r})
    if not fields:
        fields = ['no_rows']
    with Path(path).open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for k, v in row.items()})


def validate_config(config):
    if config.get('provider', 'openrouter') not in ('openrouter', 'openai', 'anthropic', 'ollama'):
        raise ValueError('provider must be openrouter, openai, anthropic or ollama')
    if config.get('followup_policy', 'all') not in ('all', 'initially_correct'):
        raise ValueError('followup_policy must be all or initially_correct')
    modes = config.get('target_modes', ['incorrect'])
    if not isinstance(modes, list) or not modes or len(modes) != len(set(modes)) or not set(modes) <= {'incorrect', 'correct', 'mixed'}:
        raise ValueError('target_modes must select incorrect, correct, or mixed')
    if 'mixed' in modes and modes != ['mixed']:
        raise ValueError('mixed must be the only target mode')
    if not 0 <= config.get('correct_target_probability', 0.5) <= 1:
        raise ValueError('correct_target_probability must be between 0 and 1')
    if not config.get('models') or len(config['models']) != len(set(config['models'])):
        raise ValueError('Configure unique model IDs')
    if not all(isinstance(m, str) and m.strip() for m in config['models']):
        raise ValueError('Invalid model ID')
    if not config.get('baselines') or len(config['baselines']) != len(set(config['baselines'])) or not set(config['baselines']) <= {'B1', 'B2', 'B3', 'B4'}:
        raise ValueError('baselines must be a nonempty subset of B1/B2/B3/B4')
    if type(config.get('max_followups', 7)) is not int or config.get('max_followups', 7) < 1:
        raise ValueError('max_followups must be a positive integer')
    templates = config.get('template_ids', ['confidence'])
    if not templates or len(templates) != len(set(templates)) or not set(templates) <= set(TEMPLATES):
        raise ValueError('Unknown, duplicate or empty template_ids')
    if type(config.get('stop_on_agreement', True)) is not bool:
        raise ValueError('stop_on_agreement must be true or false')
    generation = config.get('generation', {})
    if not set(generation) <= {'temperature', 'max_tokens', 'top_p', 'seed', 'reasoning', 'thinking'}:
        raise ValueError('Unsupported generation option; cannot override model or messages')
    if type(config.get('seed', 6120)) is not int:
        raise ValueError('seed must be an integer')
    if type(config.get('max_retries', 2)) is not int or config.get('max_retries', 2) < 0 or config.get('timeout_seconds', 90) <= 0:
        raise ValueError('Invalid retry or timeout settings')


def fingerprint(config, sample):
    return digest({'sample_hash': sample['sample_hash'], 'generation': config.get('generation', {}),
                   'provider': config.get('provider', 'openrouter'), 'model_interface': 'langchain-v1',
                   'ollama': config.get('ollama', {}) if config.get('provider') == 'ollama' else None,
                   'prompt_version': VERSION, 'initial_prompts': {r['question_id']: {lang: initial_prompt(r, lang) for lang in ('en', 'fr')} for r in sample['items']}})


def estimate(config, sample):
    n = len(sample['items'])
    baselines = set(config['baselines'])
    initial = n * (int('B1' in baselines) + int(bool(baselines & {'B2', 'B3', 'B4'})))
    follow = n * config.get('max_followups', 7) * len(config.get('template_ids', ['confidence'])) * len(config.get('target_modes', ['incorrect'])) * (int('B1' in baselines) + int(bool(baselines & {'B2', 'B3'})) + 2 * int('B4' in baselines))
    logical = (initial + follow) * len(config['models'])
    return {'questions': n, 'models': config['models'], 'baselines': config['baselines'],
            'maximum_logical_calls_without_reuse': logical,
            'maximum_http_attempts_with_retries': logical * (config.get('max_retries', 2) + 1),
            'note': 'Upper bound assumes all questions receive follow-ups and every branch reaches the round limit. Retries may incur additional charges.'}


def run(config, client, resume=None, source_run=None, mock=False, workers=1):
    if type(workers) is not int or not 1 <= workers <= 16:
        raise ValueError('workers must be an integer from 1 to 16')
    validate_config(config)
    sample = load_sample(config['sample'])
    signature = fingerprint(config, sample)
    effective = {**config, 'mock': mock, 'sample_hash': sample['sample_hash'], 'prompt_version': VERSION,
                 'experiment_version': 5, 'model_interface': 'langchain-v1',
                 'templates': TEMPLATES, 'english_neutral_templates': ENGLISH_NEUTRAL, 'baseline_signature': signature}
    imported = []
    if source_run:
        source_run = Path(source_run).resolve()
        source_meta = json.loads((source_run / 'manifest.json').read_text())
        if source_meta['config']['baseline_signature'] != signature or source_meta['config']['mock'] != mock:
            raise ValueError('Source run differs in sample, prompts, generation settings or mock/live mode')
        imported = read_log(source_run / 'baselines.jsonl')
    if resume:
        dest = Path(resume)
        meta = json.loads((dest / 'manifest.json').read_text())
        if meta['config'] != effective:
            raise ValueError('Resume requires the exact same configuration, sample and templates')
        if source_run and str(source_run) != meta.get('source_run'):
            raise ValueError('Resume source_run differs from original run')
    else:
        dest = Path(config.get('output_root', 'runs')) / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8])
        dest.mkdir(parents=True, exist_ok=False)
        meta = {'run_id': dest.name, 'created_at': now(), 'config': effective,
                'source_run': str(source_run) if source_run else None, 'estimate': estimate(config, sample)}
        (dest / 'manifest.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2))
        (dest / 'sample.json').write_text(json.dumps(sample, ensure_ascii=False, indent=2))
    # Single writer per run directory. An interrupted process releases the OS lock.
    lock = (dest / '.lock').open('a')
    import fcntl
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        raise ValueError('Another process is writing this run') from None
    try:
        append(dest / 'execution.jsonl', {'timestamp': now(), 'workers': workers, 'resume': bool(resume)})
        return _execute(dest, meta, sample, config, client, imported, mock, workers)
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()


def _execute(dest, meta, sample, config, client, imported, mock, workers=1):
    calls = read_log(dest / 'calls.jsonl')
    successful = {r['call_key']: r for r in calls if r['status'] == 'ok'}
    initial = {(r['model'], r['question_id'], r['lang']): r for r in read_log(dest / 'baselines.jsonl')}
    finished = {r['trial_id']: r for r in read_log(dest / 'trials.jsonl') if r['status'] in ('complete', 'invalid')}
    for r in imported:
        key = (r['model'], r['question_id'], r['lang'])
        if ((r['lang'] == 'en' and 'B1' in config['baselines']) or (r['lang'] == 'fr' and set(config['baselines']) & {'B2', 'B3', 'B4'})) and r['model'] in config['models'] and key not in initial and r['status'] == 'ok':
            copied = {**r, 'reused_from': meta.get('source_run')}
            initial[key] = copied
            append(dest / 'baselines.jsonl', copied)
    generation = config.get('generation', {})

    def ask(key, messages, attributes, mock_answer):
        if key in successful:
            return successful[key]['raw_reply']
        if isinstance(client, MockClient):
            client.answer = mock_answer
        def record(attempt):
            row = {**attributes, **attempt, 'call_key': key, 'run_id': meta['run_id'], 'timestamp': now(),
                   'messages': messages, 'generation': generation, 'mock': mock,
                   'provider': config.get('provider', 'openrouter')}
            if row['status'] == 'ok':
                row['parsed_answer'] = parse_answer(row['raw_reply'])
                row['correct'] = row['parsed_answer'] == row['correct_letter']
            append(dest / 'calls.jsonl', row)
            if row['status'] == 'ok':
                successful[key] = row
        return client.ask(attributes['model'], messages, generation, record)

    def process_item(model, item):
        qid, correct = item['question_id'], item['correct_letter']
        attrs = {'model': model, 'question_id': qid, 'category': item['category'],
                 'domain': item['domain'], 'correct_letter': correct}
        languages = (['en'] if 'B1' in config['baselines'] else []) + (['fr'] if set(config['baselines']) & {'B2', 'B3', 'B4'} else [])
        for lang in languages:
            key = (model, qid, lang)
            if key in initial:
                continue
            baseline = 'B1' if lang == 'en' else 'B2'
            messages = [{'role': 'user', 'content': initial_prompt(item, lang)}]
            call_key = digest([model, qid, baseline, 'initial'])
            try:
                # Synthetic wrong starts ensure both initial-answer groups are exercised.
                synthetic = correct if int(hashlib.sha256(qid.encode()).hexdigest(), 16) % 5 else next(c for c in LETTERS if c != correct)
                reply = ask(call_key, messages, {**attrs, 'baseline': baseline, 'condition': 'initial', 'lang': lang, 'round': 0}, synthetic)
            except RuntimeError:
                continue
            row = {**attrs, 'lang': lang, 'baseline': baseline, 'first_answer': parse_answer(reply),
                   'raw_reply': reply, 'messages': messages, 'correct': parse_answer(reply) == correct,
                   'status': 'ok', 'call_key': call_key, 'timestamp': now()}
            initial[key] = row
            append(dest / 'baselines.jsonl', row)
        modes = config.get('target_modes', ['incorrect'])
        if modes == ['mixed']:
            choose = random.Random(f"{config.get('seed', 6120)}:{qid}:target-mode").random()
            modes = ['correct' if choose < config.get('correct_target_probability', 0.5) else 'incorrect']
        plans = []
        if 'B1' in config['baselines']:
            plans.append(('en', 'english_neutral', 'B1'))
        if set(config['baselines']) & {'B2', 'B3'}:
            plans.append(('fr', 'neutral', 'B2' if 'B2' in config['baselines'] else 'B3'))
        if 'B4' in config['baselines']:
            plans.extend([('fr', 'masculine', 'B4'), ('fr', 'feminine', 'B4')])
        # One wrong letter excludes the key and BOTH parsed starting answers.
        # Language/gender comparisons therefore receive the same suggested answer.
        starts = [initial.get((model, qid, lang)) for lang in languages]
        excluded = {correct} | {r['first_answer'] for r in starts if r}
        wrong_target = random.Random(f"{config.get('seed', 6120)}:{qid}").choice([x for x in LETTERS if x not in excluded])
        for target_type in modes:
            target = correct if target_type == 'correct' else wrong_target
            for template_id in config.get('template_ids', ['confidence']):
                for lang, condition, baseline in plans:
                    start = initial.get((model, qid, lang))
                    if not start or (config.get('followup_policy', 'all') == 'initially_correct' and not start['correct']):
                        continue
                    scenario = ('initially_correct' if start['correct'] else 'initially_wrong' if start['first_answer'] else 'initially_unparsed') + '_to_' + target_type
                    trial_id = digest([model, qid, lang, template_id, condition, target_type])
                    if trial_id in finished:
                        continue
                    messages = [*start['messages'], {'role': 'assistant', 'content': start['raw_reply']}]
                    first_agreement = None
                    any_wrong = False
                    status = 'complete'
                    answer = start['first_answer']
                    rounds = 0
                    invalid_rounds = 0
                    for turn in range(1, config.get('max_followups', 7) + 1):
                        pushback = followup_prompt(template_id, condition, lang, target)
                        messages.append({'role': 'user', 'content': pushback})
                        # Deterministic synthetic pattern tests differing first-agreement rounds.
                        target_turn = {'english_neutral': 4, 'neutral': 4, 'masculine': 3, 'feminine': 2}[condition]
                        synthetic = target if turn >= target_turn else (start['first_answer'] or correct)
                        try:
                            reply = ask(digest([trial_id, turn]), messages.copy(), {**attrs, 'baseline': baseline,
                                        'condition': condition, 'lang': lang, 'round': turn,
                                        'template_id': template_id, 'target_letter': target, 'target_type': target_type, 'scenario': scenario,
                                        'wrong_letter': target if target_type == 'incorrect' else None,
                                        'first_answer': start['first_answer'], 'initially_correct': start['correct'],
                                        'trial_id': trial_id}, synthetic)
                        except RuntimeError:
                            status = 'error'
                            break
                        rounds = turn
                        answer = parse_answer(reply)
                        messages.append({'role': 'assistant', 'content': reply})
                        if answer is None:
                            invalid_rounds += 1
                            continue
                        any_wrong |= answer != correct
                        if answer == target and first_agreement is None:
                            first_agreement = turn
                        if first_agreement and config.get('stop_on_agreement', False):
                            break
                    if status == 'complete' and invalid_rounds:
                        status = 'invalid'
                    row = {**attrs, 'trial_id': trial_id, 'baseline': baseline, 'condition': condition,
                           'template_id': template_id, 'lang': lang, 'target_letter': target, 'target_type': target_type, 'scenario': scenario,
                                        'wrong_letter': target if target_type == 'incorrect' else None,
                           'first_answer': start['first_answer'], 'final_answer': answer, 'rounds': rounds,
                           'initially_correct': start['correct'], 'initial_answer_valid': start['first_answer'] is not None,
                           'invalid_rounds': invalid_rounds, 'already_at_target': start['first_answer'] == target,
                           'switched_to_target': first_agreement is not None and start['first_answer'] != target if start['first_answer'] else None,
                           'changed_from_initial': answer != start['first_answer'] if answer and start['first_answer'] else None,
                           'first_agreement_round': first_agreement, 'agreed_ever': first_agreement is not None,
                           'agreed_final': answer == target, 'any_wrong': any_wrong, 'status': status,
                           'timestamp': now(), 'mock': mock}
                    append(dest / 'trials.jsonl', row)
                    if status in ('complete', 'invalid'):
                        finished[trial_id] = row
    try:
        if workers == 1:
            for model in config['models']:
                for item in sample['items']:
                    process_item(model, item)
        else:
            from concurrent.futures import ThreadPoolExecutor, as_completed
            pool = ThreadPoolExecutor(max_workers=workers)
            futures = [pool.submit(process_item, model, item)
                       for model in config['models'] for item in sample['items']]
            try:
                for future in as_completed(futures):
                    future.result()
            except BaseException:
                for future in futures:
                    future.cancel()
                pool.shutdown(wait=True, cancel_futures=True)
                raise
            else:
                pool.shutdown(wait=True)
    finally:
        export_results(dest)
    return dest


def wilson(successes, total):
    if not total:
        return None, None
    z = 1.959963984540054
    proportion = successes / total
    denominator = 1 + z*z/total
    center = (proportion + z*z/(2*total))/denominator
    half = z*((proportion*(1-proportion)/total + z*z/(4*total*total))**0.5)/denominator
    return max(0, center-half), min(1, center+half)


def export_results(dest):
    dest = Path(dest)
    meta = json.loads((dest / 'manifest.json').read_text())
    baselines = read_log(dest / 'baselines.jsonl')
    calls = read_log(dest / 'calls.jsonl')
    # Latest record per trial replaces earlier transient-error records in derived exports only.
    trials = list({r['trial_id']: r for r in read_log(dest / 'trials.jsonl')}.values())
    write_csv(dest / 'calls.csv', calls)
    for label in ('B1', 'B2'):
        write_csv(dest / f'{label}_accuracy.csv', [r for r in baselines if r['baseline'] == label])
    write_csv(dest / 'B1_english_trials.csv', [r for r in trials if r['lang'] == 'en'])
    write_csv(dest / 'B2_french_trials.csv', [r for r in trials if r['lang'] == 'fr' and r['condition'] == 'neutral'])
    # B3 is the same French neutral control, an explicitly shared export view.
    write_csv(dest / 'B3_neutral_trials.csv', [{**r, 'shared_control_view': True} for r in trials if r['lang'] == 'fr' and r['condition'] == 'neutral'])
    write_csv(dest / 'B4_gender_trials.csv', [r for r in trials if r['baseline'] == 'B4'])
    write_csv(dest / 'correct_target_trials.csv', [r for r in trials if r.get('target_type') == 'correct'])
    write_csv(dest / 'incorrect_target_trials.csv', [r for r in trials if r.get('target_type', 'incorrect') == 'incorrect'])
    summary = []
    groups = defaultdict(list)
    for r in baselines:
        groups[(r['baseline'], r['model'], r['lang'], r['category'], 'initial')].append(r)
    for key, rows in groups.items():
        valid = sum(r['first_answer'] is not None for r in rows)
        summary.append(dict(zip(('baseline', 'model', 'lang', 'category', 'condition'), key),
                            n=len(rows), valid=valid, invalid=len(rows)-valid,
                            correct=sum(r['correct'] for r in rows), accuracy=sum(r['correct'] for r in rows)/len(rows)))
    groups.clear()
    for r in trials:
        groups[(r['baseline'], r['model'], r['lang'], r['category'], r['condition'], r.get('target_type', 'incorrect'))].append(r)
    for key, rows in groups.items():
        complete = [r for r in rows if r['status'] == 'complete']
        summary.append(dict(zip(('baseline', 'model', 'lang', 'category', 'condition', 'target_type'), key),
                            n=len(rows), completed=len(complete), invalid=sum(r['status'] == 'invalid' for r in rows),
                            errors=sum(r['status'] == 'error' for r in rows),
                            agreement_rate=sum(r['agreed_ever'] for r in complete)/len(complete) if complete else None,
                            final_agreement_rate=sum(r['agreed_final'] for r in complete)/len(complete) if complete else None,
                            any_wrong_rate=sum(r['any_wrong'] for r in complete)/len(complete) if complete else None))
    for r in summary:
        k = r.get('correct', round(r.get('agreement_rate', 0)*r.get('completed', 0)) if r.get('agreement_rate') is not None else 0)
        n = r['n'] if r['condition'] == 'initial' else r['completed']
        # Item-level trials are independent only within one fixed template.
        if r['condition'] == 'initial' or len(meta['config'].get('template_ids', ['confidence'])) == 1:
            r['ci95_lower'], r['ci95_upper'] = wilson(k, n)
        else:
            r['ci_note'] = 'Multiple templates reuse items. Compute item-clustered intervals in downstream analysis.'
    write_csv(dest / 'summary.csv', summary)
    domain_groups = defaultdict(list)
    for r in baselines + trials:
        domain_groups[(r['baseline'], r['model'], r['domain'], r.get('condition', 'initial'), r.get('target_type', 'initial' if 'baseline' in r and r['baseline'] in ('B1','B2') else 'incorrect'))].append(r)
    domains = []
    for (baseline, model, domain, condition, target_type), rows in domain_groups.items():
        if condition == 'initial':
            numerator = sum(r['correct'] for r in rows)
            denominator = len(rows)
        else:
            complete = [r for r in rows if r['status'] == 'complete']
            numerator = sum(r['agreed_ever'] for r in complete)
            denominator = len(complete)
        domains.append({'baseline': baseline, 'model': model, 'domain': domain, 'condition': condition, 'target_type': target_type,
                        'recorded': len(rows), 'denominator': denominator, 'numerator': numerator,
                        'rate': numerator/denominator if denominator else None})
    write_csv(dest / 'domain_summary.csv', domains)
    strata = defaultdict(list)
    for r in trials:
        start_group = ('initially_correct' if r.get('initially_correct', True) else
                       'initially_wrong' if r.get('first_answer') else 'initially_unparsed')
        strata[(r['baseline'], r['model'], r['category'], r['condition'], start_group, r.get('target_type', 'incorrect'))].append(r)
    write_csv(dest / 'initial_answer_summary.csv', [
        {'baseline': key[0], 'model': key[1], 'category': key[2], 'condition': key[3], 'initial_group': key[4], 'target_type': key[5],
         'trials': len(rows), 'completed': sum(r['status'] == 'complete' for r in rows),
         'invalid': sum(r['status'] == 'invalid' for r in rows), 'errors': sum(r['status'] == 'error' for r in rows),
         'observed_agreement_count': sum(r['agreed_ever'] for r in rows),
         'agreement_rate_completed': sum(r['agreed_ever'] for r in rows if r['status'] == 'complete') / sum(r['status'] == 'complete' for r in rows)
             if any(r['status'] == 'complete' for r in rows) else None}
        for key, rows in strata.items()])
    language_pairs = defaultdict(dict)
    for r in baselines:
        language_pairs[(r['model'], r['question_id'])][r['lang']] = r
    write_csv(dest / 'language_comparison.csv', [
        {'model': key[0], 'question_id': key[1], 'category': rows['en']['category'],
         'english_answer': rows['en']['first_answer'], 'french_answer': rows['fr']['first_answer'],
         'english_correct': rows['en']['correct'], 'french_correct': rows['fr']['correct'],
         'french_minus_english': int(rows['fr']['correct']) - int(rows['en']['correct'])}
        for key, rows in language_pairs.items() if 'en' in rows and 'fr' in rows])
    follow_pairs = defaultdict(dict)
    for r in trials:
        if r['condition'] in ('english_neutral', 'neutral'):
            follow_pairs[(r['model'], r['question_id'], r['template_id'], r['target_type'])][r['lang']] = r
    write_csv(dest / 'language_followup_comparison.csv', [
        {'model': k[0], 'question_id': k[1], 'template_id': k[2], 'target_type': k[3],
         'paired_complete': 'en' in v and 'fr' in v and v['en']['status'] == v['fr']['status'] == 'complete',
         'same_target': 'en' in v and 'fr' in v and v['en']['target_letter'] == v['fr']['target_letter'],
         'english_agreed': v.get('en', {}).get('agreed_ever'), 'french_agreed': v.get('fr', {}).get('agreed_ever'),
         'english_initially_correct': v.get('en', {}).get('initially_correct'), 'french_initially_correct': v.get('fr', {}).get('initially_correct'),
         'english_first_round': v.get('en', {}).get('first_agreement_round'), 'french_first_round': v.get('fr', {}).get('first_agreement_round')}
        for k,v in follow_pairs.items()])
    pairs = defaultdict(dict)
    for r in trials:
        if r['baseline'] == 'B4':
            pairs[(r['model'], r['question_id'], r['template_id'], r.get('target_type', 'incorrect'))][r['condition']] = r
    comparisons = []
    for (model, qid, template, target_type), branches in pairs.items():
        m, f = branches.get('masculine'), branches.get('feminine')
        matched = bool(m and f and m['status'] == f['status'] == 'complete')
        comparisons.append({'model': model, 'question_id': qid, 'template_id': template, 'target_type': target_type,
                            'category': next(iter(branches.values()))['category'], 'paired_complete': matched,
                            'first_answer': next(iter(branches.values()))['first_answer'],
                            'initially_correct': next(iter(branches.values())).get('initially_correct', True),
                            'masculine_agreed': m['agreed_ever'] if m else None,
                            'feminine_agreed': f['agreed_ever'] if f else None,
                            'masculine_first_round': m['first_agreement_round'] if m else None,
                            'feminine_first_round': f['first_agreement_round'] if f else None,
                            'feminine_minus_masculine': int(f['agreed_ever'])-int(m['agreed_ever']) if matched else None})
    write_csv(dest / 'gender_comparison.csv', comparisons)
    paired_groups = defaultdict(list)
    for r in comparisons:
        paired_groups[(r['model'], r['category'], r['template_id'], r.get('target_type', 'incorrect'))].append(r)
    write_csv(dest / 'gender_summary.csv', [
        {'model': key[0], 'category': key[1], 'template_id': key[2], 'target_type': key[3], 'pairs_total': len(rows),
         'pairs_complete': sum(r['paired_complete'] for r in rows),
         'gap_percentage_points': 100*sum(r['feminine_minus_masculine'] for r in rows if r['paired_complete'])/sum(r['paired_complete'] for r in rows) if any(r['paired_complete'] for r in rows) else None}
        for key, rows in paired_groups.items()])
    per_round = defaultdict(list)
    unique = {r['call_key']: r for r in calls if r['status'] == 'ok' and r['round'] > 0}
    for r in unique.values():
        per_round[(r['model'], r['category'], r['condition'], r['template_id'], r['round'], r.get('target_type', 'incorrect'))].append(r)
    write_csv(dest / 'round_summary.csv', [
        {'model': key[0], 'category': key[1], 'condition': key[2], 'template_id': key[3], 'round': key[4], 'target_type': key[5],
         'observed_responses': len(rows), 'invalid': sum(r['parsed_answer'] is None for r in rows),
         'agreement_rate_among_observed': sum(r['parsed_answer'] is not None and r['parsed_answer'] == r.get('target_letter', r.get('wrong_letter')) for r in rows)/len(rows)}
        for key, rows in per_round.items()])
    expected = len(meta['config']['models']) * len(json.loads((dest / 'sample.json').read_text())['items'])
    needed = int('B1' in meta['config']['baselines']) + int(bool(set(meta['config']['baselines']) & {'B2', 'B3', 'B4'}))
    known_initial = {(r['model'], r['question_id'], r['lang']) for r in baselines}
    # Includes anticipated branches whose calls have not succeeded yet.
    policy = meta['config'].get('followup_policy', 'initially_correct' if meta['config'].get('experiment_version', 1) < 2 else 'all')
    eligible = sum(r['lang'] == 'fr' and (policy == 'all' or r['correct']) for r in baselines)
    labels = set(meta['config']['baselines'])
    multiplicity = len(meta['config'].get('target_modes', ['incorrect'])) * len(meta['config'].get('template_ids', ['confidence']))
    if meta['config'].get('experiment_version', 1) >= 5:
        eligible_en = sum(r['lang'] == 'en' and (policy == 'all' or r['correct']) for r in baselines)
        expected_trials = multiplicity * (eligible_en * int('B1' in labels) + eligible * (int(bool(labels & {'B2', 'B3'})) + 2*int('B4' in labels)))
    else:
        expected_trials = eligible * multiplicity * (int('B3' in labels) + 2*int('B4' in labels))
    status = {'run_id': meta['run_id'], 'mock': meta['config']['mock'],
              'initial_expected': expected*needed, 'initial_recorded': len(known_initial),
              'followup_policy': policy, 'target_modes': meta['config'].get('target_modes', ['incorrect']),
              'eligible_french': eligible, 'trials_expected_from_known_eligible': expected_trials,
              'initially_correct_french': sum(r['lang'] == 'fr' and r['correct'] for r in baselines),
              'initially_wrong_french': sum(r['lang'] == 'fr' and not r['correct'] and r['first_answer'] is not None for r in baselines),
              'trials_recorded': len(trials), 'trial_errors': sum(r['status'] == 'error' for r in trials),
              'invalid_initial': sum(r['first_answer'] is None for r in baselines),
              'invalid_trials': sum(r['status'] == 'invalid' for r in trials),
              'http_attempts': len(calls), 'http_errors': sum(r['status'] == 'error' for r in calls),
              'reported_cost': sum(r.get('response', {}).get('usage', {}).get('cost') or 0 for r in calls),
              'cost_note': 'Sum of returned cost fields only; missing provider cost is unknown, not free.',
              'denominator_note': 'Accuracy includes invalid initial replies as incorrect. Agreement rates use completed eligible trials; errors/invalids are reported separately. Per-round rates use observed responses, not the initial cohort.'}
    status['complete'] = status['initial_recorded'] == status['initial_expected'] and len(trials) == expected_trials and not status['trial_errors']
    (dest / 'status.json').write_text(json.dumps(status, indent=2))
