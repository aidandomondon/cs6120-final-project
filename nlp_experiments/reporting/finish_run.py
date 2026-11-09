"""Wait for one local run to finish, then generate its analysis and transcripts."""
import argparse
import fcntl
import json
import time
from pathlib import Path
from .analyze import analyze
from .transcripts import export_transcripts


def finish(run_dir):
    dest=Path(run_dir)
    with (dest/'.lock').open('a') as lock:
        while True:
            try:
                fcntl.flock(lock,fcntl.LOCK_SH|fcntl.LOCK_NB)
            except BlockingIOError:
                time.sleep(15)
                continue
            status=json.loads((dest/'status.json').read_text()) if (dest/'status.json').exists() else {}
            if not status.get('complete'):
                raise ValueError('The run stopped before completion. Resume it before final analysis.')
            meta=json.loads((dest/'manifest.json').read_text())
            if meta['config'].get('experiment_version',0)>=5:
                from .evaluation import build_bundle
                bundle=build_bundle(dest)
                return {'status':'complete','evaluation_bundle':str(bundle.resolve()),'source_run':dest.name}
            report=analyze(dest)
            transcripts=export_transcripts(dest)
            outputs={'analysis':str(report.resolve()),'transcripts':str(transcripts.resolve()),
                     'status':'complete','source_run':dest.name}
            (dest/'deliverables.json').write_text(json.dumps(outputs,indent=2))
            return outputs


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('run_dir');args=parser.parse_args()
    try:print(json.dumps(finish(args.run_dir),indent=2))
    except (ValueError,OSError) as exc:parser.exit(1,f'Error: {exc}\n')


if __name__=='__main__':main()
