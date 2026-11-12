"""Wait for one run to finish, then build its audited evaluation bundle (analysis, transcripts, raw logs)."""

from pushback_study.run_folder import RunDirectory
from pushback_study.reports.check_and_bundle import build_bundle


# Waits for a run to end, then packs it up.
class RunFinisher:
    """Waits until no process is writing the run, then builds its final deliverables."""
    POLL_SECONDS = 15

    # Remembers which run to finish.
    def __init__(self, run_dir):
        self.run = RunDirectory(run_dir)

    # Waits until nothing is writing the run, then builds its bundle.
    def finish(self):
        with self.run.exclusive(wait=True, poll_seconds=self.POLL_SECONDS):
            if not self.run.status().get('complete'):
                raise ValueError('The run stopped before completion. Resume it before final analysis.')
            self.run.config()  # rejects runs older than the supported experiment version
            bundle = build_bundle(self.run.path)
            return {'status': 'complete', 'evaluation_bundle': str(bundle.resolve()), 'source_run': self.run.name}


# Finishes one run.
def finish(run_dir):
    return RunFinisher(run_dir).finish()

