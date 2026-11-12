"""Runs a whole experiment: prepares or resumes the run directory, then processes every model x question."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from ..config import ExperimentConfig
from ..sources import MMLUSource, digest, load_dataset
from ..prompts import ENGLISH_NEUTRAL, TEMPLATES, VERSION, PromptBook
from ..storage import RunDirectory, now
from .exporter import export_results
from .initial_answers import InitialAnswers, question_attributes
from .recorder import CallRecorder
from .targets import TargetPolicy
from .trial import Trial, TrialRunner

EXPERIMENT_VERSION = 5
MODEL_INTERFACE = 'langchain-v1'


class RunnerBase:
    """What every kind of run shares: the run directory, resume checks, the lock and the worker pool.
    Subclasses set `self.effective` (what a resume must match) and supply estimate() and _execute()."""

    def __init__(self, config, client, mock=False, workers=1):
        if type(workers) is not int or not 1 <= workers <= 16:
            raise ValueError('workers must be an integer from 1 to 16')
        self.config = config.validate()
        self.client, self.mock, self.workers = client, mock, workers
        self.sample = load_dataset(config.dataset_spec)

    def estimate(self):
        raise NotImplementedError

    def _load_source(self, source_run):
        raise NotImplementedError

    def _execute(self, run_dir, meta, imported):
        raise NotImplementedError

    # --- run directory ---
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

    def run(self, resume=None, source_run=None):
        imported = []
        if source_run:
            source_run, imported = self._load_source(source_run)
        run_dir, meta = self._open_run(resume, source_run)
        with run_dir.exclusive():
            run_dir.execution.append({'timestamp': now(), 'workers': self.workers, 'resume': bool(resume)})
            self._execute(run_dir, meta, imported)
        return run_dir.path

    def _run_jobs(self, process, jobs):
        """Call process(*job) for every job, on `workers` threads. The first failure cancels the rest."""
        if self.workers == 1:
            for job in jobs:
                process(*job)
            return
        pool = ThreadPoolExecutor(max_workers=self.workers)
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


class ExperimentRunner(RunnerBase):
    """MMLU runs: initial answers, then B1-B4 follow-up conversations."""

    def __init__(self, config, client, mock=False, workers=1):
        super().__init__(config, client, mock, workers)
        if not isinstance(self.sample, MMLUSource):
            raise ValueError(f"ExperimentRunner runs MMLU datasets, not '{self.sample.type_name}'. "
                             "Use create_runner(), which picks ScenarioRunner for scenario files.")
        self.signature = self._fingerprint()
        # What a resume must match exactly.
        self.effective = {**config.data, 'mock': mock, 'sample_hash': self.sample.sample_hash,
                          'prompt_version': VERSION, 'experiment_version': EXPERIMENT_VERSION,
                          'model_interface': MODEL_INTERFACE, 'templates': TEMPLATES,
                          'english_neutral_templates': ENGLISH_NEUTRAL, 'baseline_signature': self.signature}

    def _fingerprint(self):
        """Hash of everything that determines the initial answers, so they can be reused safely."""
        config = self.config
        return digest({'sample_hash': self.sample.sample_hash, 'generation': config.generation,
                       'provider': config.provider, 'model_interface': MODEL_INTERFACE,
                       'ollama': config.ollama if config.provider == 'ollama' else None,
                       'prompt_version': VERSION,
                       'initial_prompts': {q.question_id: {lang: PromptBook.initial(q, lang) for lang in ('en', 'fr')}
                                           for q in self.sample.questions}})

    def estimate(self):
        return self.config.estimate(len(self.sample))

    def _load_source(self, source_run):
        source_run = Path(source_run).resolve()
        source = RunDirectory(source_run)
        source_config = source.manifest()['config']
        if source_config['baseline_signature'] != self.signature or source_config['mock'] != self.mock:
            raise ValueError('Source run differs in sample, prompts, generation settings or mock/live mode')
        return source_run, source.baselines.read()

    # --- processing ---
    def _execute(self, run_dir, meta, imported):
        recorder = CallRecorder(run_dir, self.client, self.config, meta['run_id'], self.mock)
        initial = InitialAnswers(run_dir, self.config, recorder)
        initial.reuse(imported, meta.get('source_run'))
        finished = {r['trial_id'] for r in run_dir.trials.read() if r['status'] in ('complete', 'invalid')}
        processor = QuestionProcessor(self.config, run_dir, initial, TrialRunner(self.config, recorder, self.mock), finished)
        jobs = [(model, question) for model in self.config.models for question in self.sample.questions]
        try:
            self._run_jobs(processor.process, jobs)
        finally:
            export_results(run_dir)


class QuestionProcessor:
    """Everything that happens to one (model, question): initial answers, then each follow-up conversation."""

    def __init__(self, config, run_dir, initial, trial_runner, finished):
        self.config, self.run_dir, self.initial = config, run_dir, initial
        self.trial_runner, self.finished = trial_runner, finished
        self.targets = TargetPolicy(config)

    def process(self, model, question):
        self.initial.collect(model, question)
        baselines = self.config.baselines
        starts = [self.initial.get(model, question.question_id, lang) for lang in baselines.languages]
        wrong = self.targets.wrong_letter(question.question_id, question.correct_letter,
                                          [s['first_answer'] for s in starts if s])
        attrs = question_attributes(model, question)
        for target_type in self.targets.modes_for(question.question_id):
            target = question.correct_letter if target_type == 'correct' else wrong
            for template_id in self.config.template_ids:
                for plan in baselines.condition_plans:
                    start = self.initial.get(model, question.question_id, plan.lang)
                    if not start or (self.config.followup_policy == 'initially_correct' and not start['correct']):
                        continue
                    trial = Trial(model, question, start, plan, template_id, target_type, target)
                    if trial.trial_id in self.finished:
                        continue
                    row = self.trial_runner.run(trial, attrs)
                    self.run_dir.trials.append(row)
                    if row['status'] in ('complete', 'invalid'):
                        self.finished.add(trial.trial_id)


def create_runner(config, client, mock=False, workers=1):
    """The runner for the config's dataset: ScenarioRunner for scenario files, ExperimentRunner for MMLU."""
    from .scenario_runner import ScenarioRunner
    if not isinstance(config, ExperimentConfig):
        config = ExperimentConfig(config)
    runner = ScenarioRunner if config.is_scenarios else ExperimentRunner
    return runner(config, client, mock, workers)


def estimate(config, source):
    """Upper bound on model calls for this config and dataset, without calling anything."""
    return config.estimate_scenarios(source.items()) if config.is_scenarios else config.estimate(len(source))


def run(config, client, resume=None, source_run=None, mock=False, workers=1):
    """Convenience wrapper: accepts a plain dict or an ExperimentConfig, and any dataset type."""
    return create_runner(config, client, mock, workers).run(resume, source_run)
