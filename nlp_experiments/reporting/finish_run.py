"""Wait for one run to finish, then build its audited evaluation bundle (analysis, transcripts, raw logs)."""

from ..storage import RunDirectory
from .evaluation import build_bundle


class RunFinisher:
    """Waits until no process is writing the run, then builds its final deliverables."""
    POLL_SECONDS = 15

    def __init__(self, run_dir):
        self.run = RunDirectory(run_dir)

    def finish(self):
        with self.run.exclusive(wait=True, poll_seconds=self.POLL_SECONDS):
            if not self.run.status().get('complete'):
                raise ValueError('The run stopped before completion. Resume it before final analysis.')
            self.run.config()  # rejects runs older than the supported experiment version
            bundle = build_bundle(self.run.path)
            return {'status': 'complete', 'evaluation_bundle': str(bundle.resolve()), 'source_run': self.run.name}


def finish(run_dir):
    return RunFinisher(run_dir).finish()


def main():
    """Same as `python -m nlp_experiments finish RUN_DIR` (kept so older instructions still work)."""
    import sys
    from ..cli import main as cli_main
    cli_main(['finish', *sys.argv[1:]])


if __name__ == '__main__':
    main()
