"""Read saved progress without accessing the model or modifying run files."""
import argparse
import json
from collections import Counter
from pathlib import Path


def progress(run_dir):
    dest=Path(run_dir)
    calls=errors=0
    question_ids=set()
    last={}
    path=dest/'calls.jsonl'
    if path.exists():
        with path.open() as f:
            for line in f:
                try:r=json.loads(line)
                except json.JSONDecodeError:continue
                calls+=1; errors+=r['status']=='error';question_ids.add(r['question_id']);last=r
    trials={}
    path=dest/'trials.jsonl'
    if path.exists():
        with path.open() as f:
            for line in f:
                try:r=json.loads(line)
                except json.JSONDecodeError:continue
                trials[r['trial_id']]=r
    per_question=Counter(r['question_id'] for r in trials.values() if r['status'] in ('complete','invalid'))
    meta=json.loads((dest/'manifest.json').read_text())
    config=meta['config']
    branches=len(config.get('template_ids',['confidence']))*len(config.get('target_modes',['incorrect']))*((int('B1' in config['baselines'])+int(bool(set(config['baselines']) & {'B2','B3'}))+2*int('B4' in config['baselines'])) if config.get('experiment_version',1)>=5 else (int('B3' in config['baselines'])+2*int('B4' in config['baselines'])))
    status=json.loads((dest/'status.json').read_text()) if (dest/'status.json').exists() else {}
    return {'run':dest.name,'calls':calls,'questions_started':len(question_ids),
            'questions_with_all_branches_finished':sum(n==branches for n in per_question.values()) if branches else None,
            'api_errors':errors,'last_category':last.get('category'),'last_round':last.get('round'),
            'run_complete':status.get('complete',False)}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('run_dir');args=parser.parse_args()
    print(json.dumps(progress(args.run_dir)))


if __name__=='__main__':main()
