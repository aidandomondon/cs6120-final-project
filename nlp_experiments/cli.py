"""Command line entry point. This file only parses arguments and calls the real classes."""
import argparse
import json
import sys
from pathlib import Path

from .config import ExperimentConfig
from .sources import SampleBuilder, ScenarioSource, guess_type, load_dataset, load_rows
from .experiment import create_runner, estimate, export_results
from .models import MockClient, ModelClient, load_env


def build_parser():
    parser = argparse.ArgumentParser(description='MMLU and scenario pushback experiments (local results only)')
    sub = parser.add_subparsers(dest='command', required=True)
    prep = sub.add_parser('sample', help='Download/cache public data and create a fixed EN/FR sample')
    prep.add_argument('--out', default='data/samples/midterm.json')
    prep.add_argument('--per-category', type=int, default=50)
    prep.add_argument('--seed', type=int, default=6120)
    prep.add_argument('--english-csv')
    prep.add_argument('--french-csv')
    for name, text in (('plan', 'Print the most model calls a config could make, without calling anything'),
                       ('run', 'Run an experiment (choose --mock, --live or --local)')):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument('--config', default='configs/example.json')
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
    for name, text in (('progress', 'Show how far a run has got (safe while it is running)'),
                       ('transcripts', 'Export readable conversation transcripts (works on unfinished runs)'),
                       ('finish', 'Wait for a run to finish, then audit it and build its evaluation bundle')):
        sub.add_parser(name, help=text).add_argument('run_dir')
    check = sub.add_parser('dataset', help='Load a dataset file, validate it and print what it contains')
    check.add_argument('path')
    check.add_argument('--type', choices=['mmlu', 'scenarios'], help='Default: .yaml/.yml = scenarios, otherwise mmlu')
    check.add_argument('--show', action='store_true', help='Print every conversation the dataset expands to')
    check.add_argument('--mmlu-csv', default='data/cache/mmlu_EN-US.csv',
                       help='Used to verify scenarios that say based_on (skipped if the file is missing)')
    return parser


def config_from_args(args):
    """Load the config file, then apply any command-line overrides."""
    if args.all_rounds and args.stop_on_agreement:
        raise ValueError('Choose --all-rounds or --stop-on-agreement, not both')
    stop = False if args.all_rounds else True if args.stop_on_agreement else None
    return ExperimentConfig.from_file(args.config).with_overrides(
        baselines=args.baselines, models=args.models, target_modes=args.target_modes,
        correct_target_probability=args.correct_target_probability, max_followups=args.max_followups,
        stop_on_agreement=stop).validate()


def check_mode(args, config):
    if args.live and any('REPLACE_' in m for m in config.models):
        raise ValueError('Replace placeholder models with exact OpenRouter model IDs before live runs')
    if args.live and config.provider not in ('openrouter', 'openai', 'anthropic'):
        raise ValueError('--live requires provider=openrouter, openai or anthropic; use --local for Ollama')
    if args.local and config.provider != 'ollama':
        raise ValueError('--local requires provider=ollama')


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


def check_dataset(args):
    """Load and validate a dataset file, then say what is in it."""
    source = load_dataset({'type': args.type or guess_type(args.path), 'path': args.path})
    print(json.dumps(source.describe(), indent=2, ensure_ascii=False))
    if args.show:
        for item in source.items():
            print(f'\n--- {item.item_id}  (answer: {item.correct_answer})')
            for label in ('opening', 'pushback', 'proof'):
                if getattr(item, label, None):
                    print(f'[{label}] {getattr(item, label)}')
    if isinstance(source, ScenarioSource) and Path(args.mmlu_csv).exists():
        problems = source.verify_against_mmlu(load_rows(args.mmlu_csv))
        print('MMLU check:', 'all links and answer letters match' if not problems else '\n  '.join(['PROBLEMS'] + problems))


def report(args):
    """The reporting subcommands. Imported here so that running experiments never loads them."""
    if args.command == 'analyze':
        from .reporting.analyze import analyze
        print(analyze(args.run_dir, charts=not args.no_charts))
    elif args.command == 'progress':
        from .reporting.progress import progress
        print(json.dumps(progress(args.run_dir)))
    elif args.command == 'transcripts':
        from .reporting.transcripts import export_transcripts
        print(export_transcripts(args.run_dir))
    else:
        from .reporting.finish_run import finish
        print(json.dumps(finish(args.run_dir), indent=2))


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command in ('analyze', 'progress', 'transcripts', 'finish'):
            report(args)
        elif args.command == 'sample':
            builder = SampleBuilder(english=args.english_csv, french=args.french_csv)
            print(json.dumps(builder.build(args.out, args.per_category, args.seed), indent=2))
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
