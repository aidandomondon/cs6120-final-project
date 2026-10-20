import argparse
import json
import sys
from pathlib import Path

from .client import LangChainClient, MockClient, load_env
from .data import prepare, load_sample
from .runner import estimate, export_results, run, validate_config


def main():
    parser = argparse.ArgumentParser(description='MMLU language and pushback experiments (local results only)')
    sub = parser.add_subparsers(dest='command', required=True)
    prep = sub.add_parser('sample', help='Download/cache public data and create a fixed EN/FR sample')
    prep.add_argument('--out', default='data/samples/midterm.json')
    prep.add_argument('--per-category', type=int, default=50)
    prep.add_argument('--seed', type=int, default=6120)
    prep.add_argument('--english-csv')
    prep.add_argument('--french-csv')
    for name in ('plan', 'run'):
        cmd = sub.add_parser(name)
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
    export = sub.add_parser('export')
    export.add_argument('run_dir')
    args = parser.parse_args()
    try:
        if args.command == 'sample':
            print(json.dumps(prepare(args.out, args.per_category, args.seed,
                                     english=args.english_csv, french=args.french_csv), indent=2))
        elif args.command == 'export':
            export_results(args.run_dir)
            print(f'Exports refreshed in {args.run_dir}')
        else:
            config = json.loads(Path(args.config).read_text())
            if args.baselines:
                config['baselines'] = args.baselines
            if args.models:
                config['models'] = args.models
            if args.target_modes:
                config['target_modes'] = args.target_modes
            if args.correct_target_probability is not None:
                config['correct_target_probability'] = args.correct_target_probability
            if args.max_followups is not None:
                config['max_followups'] = args.max_followups
            if args.all_rounds:
                config['stop_on_agreement'] = False
            if args.stop_on_agreement:
                if args.all_rounds:
                    raise ValueError('Choose --all-rounds or --stop-on-agreement, not both')
                config['stop_on_agreement'] = True
            validate_config(config)
            print(json.dumps(estimate(config, load_sample(config['sample'])), indent=2))
            if args.command == 'plan':
                return
            if args.live and any('REPLACE_' in m for m in config['models']):
                raise ValueError('Replace placeholder models with exact OpenRouter model IDs before live runs')
            if args.live and config.get('provider', 'openrouter') not in ('openrouter', 'openai', 'anthropic'):
                raise ValueError('--live requires provider=openrouter, openai or anthropic; use --local for Ollama')
            if args.local and config.get('provider') != 'ollama':
                raise ValueError('--local requires provider=ollama')
            load_env()
            if args.mock:
                client = MockClient()
            else:
                client = LangChainClient.from_config(config)
            dest = run(config, client, resume=args.resume, source_run=args.source_run, mock=args.mock, workers=args.workers)
            status = json.loads((dest / 'status.json').read_text())
            print(f'Results: {dest}\nMode: {"MOCK: synthetic data" if args.mock else "LOCAL OLLAMA" if args.local else "LIVE " + config.get("provider", "openrouter").upper()}')
            if not status['complete']:
                print('Run is incomplete. Review status.json and resume with the same configuration.', file=sys.stderr)
                sys.exit(2)
    except (ValueError, OSError, RuntimeError, KeyError) as exc:
        parser.exit(1, f'Error: {exc}\n')


if __name__ == '__main__':
    main()
