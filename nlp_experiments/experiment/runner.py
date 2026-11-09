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


class ExperimentRunner:
    def __init__(self, config, client, mock=False, workers=1):
        if type(workers) is not int or not 1 <= workers <= 16:
            raise ValueError('workers must be an integer from 1 to 16')
        self.config = config.validate()
        self.client, self.mock, self.workers = client, mock, workers
        self.sample = load_dataset(config.dataset_spec)
        if not isinstance(self.sample, MMLUSource):
            raise ValueError(f"Running '{self.sample.type_name}' datasets is not supported by the runner yet. "
                             "Check a dataset file with: python -m nlp_experiments dataset PATH")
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

    # --- run directory ---
    def _load_source(self, source_run):
        source_run = Path(source_run).resolve()
        source = RunDirectory(source_run)
        source_config = source.manifest()['config']
        if source_config['baseline_signature'] != self.signature or source_config['mock'] != self.mock:
            raise ValueError('Source run differs in sample, prompts, generation settings or mock/live mode')
        return source_run, source.baselines.read()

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
                            'estimate': self.config.estimate(len(self.sample))},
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

    # --- processing ---
    def _execute(self, run_dir, meta, imported):
        recorder = CallRecorder(run_dir, self.client, self.config, meta['run_id'], self.mock)
        initial = InitialAnswers(run_dir, self.config, recorder)
        initial.reuse(imported, meta.get('source_run'))
        finished = {r['trial_id'] for r in run_dir.trials.read() if r['status'] in ('complete', 'invalid')}
        processor = QuestionProcessor(self.config, run_dir, initial, TrialRunner(self.config, recorder, self.mock), finished)
        jobs = [(model, question) for model in self.config.models for question in self.sample.questions]
        try:
            if self.workers == 1:
                for job in jobs:
                    processor.process(*job)
            else:
                self._run_parallel(processor, jobs)
        finally:
            export_results(run_dir)

    def _run_parallel(self, processor, jobs):
        pool = ThreadPoolExecutor(max_workers=self.workers)
        futures = [pool.submit(processor.process, *job) for job in jobs]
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


def run(config, client, resume=None, source_run=None, mock=False, workers=1):
    """Convenience wrapper: accepts a plain dict or an ExperimentConfig."""
    if not isinstance(config, ExperimentConfig):
        config = ExperimentConfig(config)
    return ExperimentRunner(config, client, mock, workers).run(resume, source_run)
