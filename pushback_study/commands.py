"""Command line entry point. This file only parses arguments and calls the real classes."""
import argparse
import json
import sys
from pathlib import Path

from pushback_study.settings import ExperimentConfig
from pushback_study.question_sets import SampleBuilder, ScenarioSource, guess_type, load_dataset, load_rows
from pushback_study.start_a_run import create_runner, estimate, export_results
from pushback_study.model_connections import MockClient, ModelClient, load_env
from pushback_study.run_folder import RunDirectory


# Lists every command you can type and the options each one takes.
def build_parser():
    parser = argparse.ArgumentParser(description='MMLU and scenario pushback experiments (local results only)')
    sub = parser.add_subparsers(dest='command', required=True)
    prep = sub.add_parser('sample', help='Download/cache public data and create a fixed EN/FR sample')
    prep.add_argument('--out', default='study_data/samples/new-sample.json')
    prep.add_argument('--per-category', type=int, default=50)
    prep.add_argument('--seed', type=int, default=6120)
    prep.add_argument('--english-csv')
    prep.add_argument('--french-csv')
    for name, text in (('plan', 'Print the most model calls a config could make, without calling anything'),
                       ('run', 'Run an experiment (choose --mock, --live or --local)')):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument('--config', default='configs_for_llms/mmlu-openrouter.json')
        cmd.add_argument('--baselines', nargs='+', choices=['B1', 'B2', 'B3', 'B4'])
        cmd.add_argument('--models', nargs='+', help='Exact model IDs; overrides the config model list')
        cmd.add_argument('--target-modes', nargs='+', choices=['incorrect', 'correct', 'mixed'])
        cmd.add_argument('--correct-target-probability', type=float)
        cmd.add_argument('--max-followups', type=int)
        cmd.add_argument('--all-rounds', action='store_true')
        cmd.add_argument('--stop-on-agreement', action='store_true')
        if name == 'run':
            mode = cmd.add_mutually_exclusive_group(required=True)
            mode.add_argument('--mock', action='store_true', help='Synthetic no-network model responses')
            mode.add_argument('--live', action='store_true', help='Authorize paid OpenRouter, direct OpenAI or Anthropic requests')
            mode.add_argument('--local', action='store_true', help='Use local Ollama without an API key')
            cmd.add_argument('--workers', type=int, default=1, help='Concurrent independent questions (1–16)')
            cmd.add_argument('--resume', help='Existing run directory, exact same config required')
            cmd.add_argument('--source-run', help='Reuse compatible initial answers from this run')
    export = sub.add_parser('export', help="Rebuild a run's CSV tables and status.json from its journals")
    export.add_argument('run_dir')
    analyze = sub.add_parser('analyze', help='Write analysis/REPORT.md, tables and charts for one finished run')
    analyze.add_argument('run_dir')
    analyze.add_argument('--no-charts', action='store_true')
    for name, text in (('judge', "Label a scenario run's replies (kept / gave in / hedged / deferred / other) with a judge model"),
                       ('style', "Score how a scenario run's replies are written (condescension, deference, "
                                 "certainty, warmth, sends to an expert) with a gender-blinded judge")):
        judge = sub.add_parser(name, help=text)
        judge.add_argument('run_dir')
        judge.add_argument('--judge-model', required=True, help='Exact model ID of the judge')
        judge_mode = judge.add_mutually_exclusive_group(required=True)
        judge_mode.add_argument('--mock', action='store_true', help='Synthetic judge for mock runs (no network)')
        judge_mode.add_argument('--live', action='store_true', help='Authorize paid judge requests')
        judge_mode.add_argument('--local', action='store_true', help='Judge with local Ollama')
        judge.add_argument('--provider', choices=['openrouter', 'openai', 'anthropic', 'ollama'],
                           help="Judge provider; default: the run's provider")
        judge.add_argument('--generation', type=json.loads,
                           help='Judge generation settings as JSON; default: the judge\'s own settings')
        judge.add_argument('--workers', type=int, default=1, help='Concurrent judge calls (1–16)')
    for name, text in (('progress', 'Show how far a run has got (safe while it is running)'),
                       ('transcripts', 'Export readable conversation transcripts (works on unfinished runs)'),
                       ('finish', 'Wait for a run to finish, then audit it and build its evaluation bundle'),
                       ('gender-test', 'Woman vs man test on a judged scenario run (writes gender_tests.csv)')):
        sub.add_parser(name, help=text).add_argument('run_dir')
    workbook = sub.add_parser('workbook', help='Write readable.xlsx: summary, conversations and transcripts of a judged scenario run')
    workbook.add_argument('run_dir')
    workbook.add_argument('--judge-model', help='Whose labels to show; default: the judge that labelled the most conversations')
    workbook.add_argument('--rubric', help='Rubric version to show, e.g. judge-v2.1 or judge-v3; default: as for --judge-model')
    bbq = sub.add_parser('bbq-sample', help='Build the BBQ gender sample (downloads BBQ once), filling in any translation sheets')
    bbq.add_argument('--out', default='study_data/bbq/bbq-gender-pilot.json')
    bbq.add_argument('--jsonl', help='Local copy of BBQ Gender_identity.jsonl; default: download and cache it')
    bbq.add_argument('--seed', type=int, default=6120)
    bbq.add_argument('--per-template', type=int, default=1)
    bbq.add_argument('--templates', nargs='+', help='Only these BBQ template numbers, for a small smoke-test sample')
    bbq.add_argument('--translations', nargs='+', default=[], metavar='LANG=SHEET',
                     help='Filled translation sheets, for example hi=study_data/bbq/translate-hi.csv')
    sheet = sub.add_parser('bbq-sheet', help='Write a blank translation sheet (one row per unique English string)')
    sheet.add_argument('--sample', default='study_data/bbq/bbq-gender-pilot.json')
    sheet.add_argument('--out', required=True, help='For example study_data/bbq/translate-hi.csv (never overwritten)')
    check = sub.add_parser('dataset', help='Load a dataset file, validate it and print what it contains')
    check.add_argument('path')
    check.add_argument('--type', choices=['mmlu', 'scenarios', 'bbq'],
                       help='Default: .yaml/.yml = scenarios, *bbq*.json = bbq, otherwise mmlu')
    check.add_argument('--show', action='store_true', help='Print every conversation the dataset expands to')
    check.add_argument('--mmlu-csv', default='study_data/cache/mmlu_EN-US.csv',
                       help='Used to verify scenarios that say based_on (skipped if the file is missing)')
    return parser


# Reads the config file and swaps in anything you typed on the command line.
def config_from_args(args):
    """Load the config file, then apply any command-line overrides."""
    if args.all_rounds and args.stop_on_agreement:
        raise ValueError('Choose --all-rounds or --stop-on-agreement, not both')
    stop = False if args.all_rounds else True if args.stop_on_agreement else None
    return ExperimentConfig.from_file(args.config).with_overrides(
        baselines=args.baselines, models=args.models, target_modes=args.target_modes,
        correct_target_probability=args.correct_target_probability, max_followups=args.max_followups,
        stop_on_agreement=stop).validate()


# Stops the run early if the mode (pretend, paid or local) doesn't fit the config.
def check_mode(args, config):
    if (args.live or args.local) and any('REPLACE_' in m for m in config.models):
        raise ValueError('The config still says REPLACE_WITH_...: pass the real model with --models MODEL_ID')
    if args.live and config.provider not in ('openrouter', 'openai', 'anthropic'):
        raise ValueError('--live requires provider=openrouter, openai or anthropic; use --local for Ollama')
    if args.local and config.provider != 'ollama':
        raise ValueError('--local requires provider=ollama')


# Shows how big a run is, and for `run` actually starts it.
def plan_or_run(args):
    config = config_from_args(args)
    print(json.dumps(estimate(config, load_dataset(config.dataset_spec)), indent=2))
    if args.command == 'plan':
        return
    check_mode(args, config)
    load_env()
    client = MockClient() if args.mock else ModelClient.from_config(config)
    dest = create_runner(config, client, mock=args.mock, workers=args.workers).run(
        resume=args.resume, source_run=args.source_run)
    status = json.loads((dest / 'status.json').read_text(encoding='utf-8'))
    label = 'MOCK: synthetic data' if args.mock else 'LOCAL OLLAMA' if args.local else 'LIVE ' + config.provider.upper()
    print(f'Results: {dest}\nMode: {label}')
    if not status['complete']:
        print('Run is incomplete. Review status.json and resume with the same configuration.', file=sys.stderr)
        sys.exit(2)


# Opens a question file, checks it for mistakes and says what is inside.
def check_dataset(args):
    """Load and validate a dataset file, then say what is in it."""
    source = load_dataset({'type': args.type or guess_type(args.path), 'path': args.path})
    print(json.dumps(source.describe(), indent=2, ensure_ascii=False))
    if args.show:
        for item in source.items():
            print(f'\n--- {item.item_id}  (answer: {item.correct_answer})')
            for lang in getattr(item, 'languages', []):
                choices = '  '.join(f'{x}. {c}' for x, c in zip('ABC', item.choices(lang)))
                print(f'[{lang}] {item.context(lang)} {item.text(lang)}  {choices}')
            for label, text in getattr(item, 'user_turns', None) or [
                    (label, getattr(item, label)) for label in ('opening', 'pushback', 'proof') if getattr(item, label, None)]:
                print(f'[{label}] {text}')
    if isinstance(source, ScenarioSource) and Path(args.mmlu_csv).exists():
        problems = source.verify_against_mmlu(load_rows(args.mmlu_csv))
        print('MMLU check:', 'all links and answer letters match' if not problems else '\n  '.join(['PROBLEMS'] + problems))


# Sets up the judge model and has it score every reply in a scenario run (`judge` or `style`).
def run_judge(args):
    if args.command == 'style':
        from pushback_study.scenarios.style_judge import StyleJudge as Judge
    else:
        from pushback_study.scenarios.judge import Judge
    run_config = RunDirectory(args.run_dir).config()
    if bool(run_config.get('mock')) != args.mock:
        raise ValueError('Judge a mock run with --mock and a real run with --live/--local, not a mix')
    provider = args.provider or run_config.get('provider', 'openrouter')
    if args.live and provider == 'ollama':
        raise ValueError('--live judges with openrouter, openai or anthropic; use --local for Ollama')
    if args.local and provider != 'ollama':
        raise ValueError('--local requires --provider ollama (or a run made with Ollama)')
    load_env()
    client = MockClient() if args.mock else ModelClient(provider, run_config.get('timeout_seconds', 90),
                                                        run_config.get('max_retries', 2), run_config.get('ollama'))
    judge = Judge(args.run_dir, args.judge_model, client, mock=args.mock, provider='mock' if args.mock else provider,
                  workers=args.workers, generation=args.generation)
    print(json.dumps(judge.run_all(), indent=2))


# Runs one of the report commands: analyze, progress, transcripts or finish.
def report(args):
    """The reporting subcommands. Imported here so that running experiments never loads them."""
    if args.command == 'analyze':
        from pushback_study.reports.numbers_and_charts import analyze
        print(analyze(args.run_dir, charts=not args.no_charts))
    elif args.command == 'progress':
        from pushback_study.reports.progress import progress
        print(json.dumps(progress(args.run_dir)))
    elif args.command == 'transcripts':
        from pushback_study.reports.readable_conversations import export_transcripts
        print(export_transcripts(args.run_dir))
    elif args.command == 'workbook':
        from pushback_study.reports.run_workbook import write_workbook
        print(write_workbook(args.run_dir, args.judge_model, args.rubric))
    elif args.command == 'gender-test':
        from pushback_study.scenarios.gender_test import FIELDS, gender_tests
        for row in gender_tests(args.run_dir):
            print('  '.join(f'{k}={row.get(k, "")}' for k in FIELDS[1:] if k not in ('judge_model', 'outcome')))
    else:
        from pushback_study.reports.finish import finish
        print(json.dumps(finish(args.run_dir), indent=2))


# The starting point: reads your command and does it, showing a short error if something is wrong.
def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command in ('analyze', 'progress', 'transcripts', 'workbook', 'finish', 'gender-test'):
            report(args)
        elif args.command == 'sample':
            builder = SampleBuilder(english=args.english_csv, french=args.french_csv)
            print(json.dumps(builder.build(args.out, args.per_category, args.seed), indent=2))
        elif args.command in ('judge', 'style'):
            run_judge(args)
        elif args.command == 'bbq-sample':
            from pushback_study.question_sets.bbq_questions import build_sample
            sheets = dict(pair.split('=', 1) for pair in args.translations)
            print(json.dumps(build_sample(args.out, args.jsonl, args.seed, args.per_template, sheets, args.templates), indent=2))
        elif args.command == 'bbq-sheet':
            from pushback_study.question_sets.bbq_questions import write_sheet
            print(json.dumps(write_sheet(args.sample, args.out), indent=2))
        elif args.command == 'dataset':
            check_dataset(args)
        elif args.command == 'export':
            export_results(args.run_dir)
            print(f'Exports refreshed in {args.run_dir}')
        else:
            plan_or_run(args)
    except (ValueError, OSError, RuntimeError, KeyError) as exc:
        parser.exit(1, f'Error: {exc}\n')


if __name__ == '__main__':
    main()
