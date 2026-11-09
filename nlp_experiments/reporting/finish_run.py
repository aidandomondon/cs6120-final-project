"""Wait for one local run to finish, then generate its analysis and transcripts."""
import argparse
import fcntl
import json
import time

from ..storage import RunDirectory
from .analyze import analyze
from .evaluation import build_bundle
from .transcripts import export_transcripts


class RunFinisher:
    """Waits until no process is writing the run, then builds its final deliverables."""
    POLL_SECONDS = 15

    def __init__(self, run_dir):
        self.run = RunDirectory(run_dir)

    def finish(self):
        with (self.run.path / '.lock').open('a') as lock:
            while True:
                try:
                    fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
                except BlockingIOError:
                    time.sleep(self.POLL_SECONDS)
                    continue
                if not self.run.status().get('complete'):
                    raise ValueError('The run stopped before completion. Resume it before final analysis.')
                if self.run.manifest()['config'].get('experiment_version', 0) >= 5:
                    bundle = build_bundle(self.run.path)
                    return {'status': 'complete', 'evaluation_bundle': str(bundle.resolve()), 'source_run': self.run.name}
                return self._legacy_deliverables()

    def _legacy_deliverables(self):
        report = analyze(self.run.path)
        transcripts = export_transcripts(self.run.path)
        outputs = {'analysis': str(report.resolve()), 'transcripts': str(transcripts.resolve()),
                   'status': 'complete', 'source_run': self.run.name}
        (self.run.path / 'deliverables.json').write_text(json.dumps(outputs, indent=2))
        return outputs


def finish(run_dir):
    return RunFinisher(run_dir).finish()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_dir')
    args = parser.parse_args()
    try:
        print(json.dumps(finish(args.run_dir), indent=2))
    except (ValueError, OSError) as exc:
        parser.exit(1, f'Error: {exc}\n')


if __name__ == '__main__':
    main()
