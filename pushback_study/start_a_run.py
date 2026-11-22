"""Starting a run: the parts every kind of run shares.

RunnerBase makes or resumes the run folder, holds its lock and runs questions in parallel.
create_runner() picks the MMLU runner or the scenario runner from the config.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed

from pushback_study.question_sets import load_dataset
from pushback_study.run_folder import RunDirectory, now
from pushback_study.settings import ExperimentConfig

EXPERIMENT_VERSION = 5
MODEL_INTERFACE = 'langchain-v1'


# What every run does: make or reopen its folder, lock it, and work through the questions.
class RunnerBase:
    """What every kind of run shares: the run directory, resume checks, the lock and the worker pool.
    Subclasses set `self.effective` (what a resume must match) and supply estimate() and _execute()."""

    # Checks the settings and loads the questions.
    def __init__(self, config, client, mock=False, workers=1):
        check_workers(workers)
        self.config = config.validate()
        self.client, self.mock, self.workers = client, mock, workers
        self.sample = load_dataset(config.dataset_spec)

    # Each kind of run fills this in to count its model calls.
    def estimate(self):
        raise NotImplementedError

    # Each kind of run fills this in to reuse answers from an older run.
    def _load_source(self, source_run):
        raise NotImplementedError

    # Each kind of run fills this in to do its actual work.
    def _execute(self, run_dir, meta, imported):
        raise NotImplementedError

    # --- run directory ---
    # Reopens a run to continue it, or makes a new one.
    def _open_run(self, resume, source_run):
        """Resume an existing run directory, or create a new one."""
        if resume:
            run_dir = RunDirectory(resume)
            meta = run_dir.manifest()
            if meta['config'] != self.effective:
                raise ValueError('Resume requires the exact same configuration, sample and templates')
            if source_run and str(source_run) != meta.get('source_run'):
                raise ValueError('Resume source_run differs from original run')
            return run_dir, meta
        return RunDirectory.create(
            self.config.output_root,
            lambda run_id: {'run_id': run_id, 'created_at': now(), 'config': self.effective,
                            'source_run': str(source_run) if source_run else None,
                            'estimate': self.estimate()},
            self.sample.data)

    # Opens the run, locks it and does the work.
    def run(self, resume=None, source_run=None):
        imported = []
        if source_run:
            source_run, imported = self._load_source(source_run)
        run_dir, meta = self._open_run(resume, source_run)
        with run_dir.exclusive():
            run_dir.execution.append({'timestamp': now(), 'workers': self.workers, 'resume': bool(resume)})
            self._execute(run_dir, meta, imported)
        return run_dir.path

    # Works through the jobs, several at once if asked.
    def _run_jobs(self, process, jobs):
        run_jobs(process, jobs, self.workers)


# Checks the --workers number is between 1 and 16.
def check_workers(workers):
    if type(workers) is not int or not 1 <= workers <= 16:
        raise ValueError('workers must be an integer from 1 to 16')


# Does each job, several at the same time when workers is more than 1.
def run_jobs(process, jobs, workers):
    """Call process(*job) for every job, on `workers` threads. The first failure cancels the rest."""
    if workers == 1:
        for job in jobs:
            process(*job)
        return
    pool = ThreadPoolExecutor(max_workers=workers)
    futures = [pool.submit(process, *job) for job in jobs]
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


# Picks the MMLU runner or the scenario runner for this config.
def create_runner(config, client, mock=False, workers=1):
    """The runner for the config's dataset: ScenarioRunner for scenario files, ExperimentRunner for MMLU."""
    from pushback_study.mmlu.run_mmlu import ExperimentRunner
    from pushback_study.scenarios.run_scenarios import ScenarioRunner
    from pushback_study.bbq.run_bbq import BBQRunner
    if not isinstance(config, ExperimentConfig):
        config = ExperimentConfig(config)
    runner = ScenarioRunner if config.is_scenarios else BBQRunner if config.is_bbq else ExperimentRunner
    return runner(config, client, mock, workers)


# Counts the model calls a run would make, without making any.
def estimate(config, source):
    """Upper bound on model calls for this config and dataset, without calling anything."""
    if config.is_bbq:
        return config.estimate_bbq(source.items())
    return config.estimate_scenarios(source.items()) if config.is_scenarios else config.estimate(len(source))


# Starts a run from a config in one step.
def run(config, client, resume=None, source_run=None, mock=False, workers=1):
    """Convenience wrapper: accepts a plain dict or an ExperimentConfig, and any dataset type."""
    return create_runner(config, client, mock, workers).run(resume, source_run)


# Rebuilds a run's spreadsheets and status file.
def export_results(run_dir):
    """Rebuild a run's tables and status.json (MMLU or scenario run)."""
    run = run_dir if isinstance(run_dir, RunDirectory) else RunDirectory(run_dir)
    if run.dataset_type() == 'bbq':
        from pushback_study.bbq.make_tables import BBQExporter
        BBQExporter(run).export()
    elif run.dataset_type() == 'scenarios':
        from pushback_study.scenarios.make_tables import ScenarioExporter
        ScenarioExporter(run).export()
    else:
        from pushback_study.mmlu.make_tables import ResultExporter
        ResultExporter(run).export()
