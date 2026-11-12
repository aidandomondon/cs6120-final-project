"""MMLU runs: first answers in English and French, then the B1-B4 pushback conversations."""
from pathlib import Path

from pushback_study.mmlu.first_answers import InitialAnswers, question_attributes
from pushback_study.mmlu.pick_suggested_answer import TargetPolicy
from pushback_study.mmlu.pushback_rounds import Trial, TrialRunner
from pushback_study.mmlu.sentences_we_send import ENGLISH_NEUTRAL, TEMPLATES, VERSION, PromptBook
from pushback_study.question_sets import MMLUSource, digest
from pushback_study.run_folder import RunDirectory
from pushback_study.save_every_call import CallRecorder
from pushback_study.start_a_run import EXPERIMENT_VERSION, MODEL_INTERFACE, RunnerBase, export_results


# Runs the 300-question experiment: first answers, then the B1-B4 pushback.
class ExperimentRunner(RunnerBase):
    """MMLU runs: initial answers, then B1-B4 follow-up conversations."""

    # Loads the questions and writes down everything a resume must match.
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

    # Makes a fingerprint of everything that shapes the first answers, so they can be reused safely.
    def _fingerprint(self):
        """Hash of everything that determines the initial answers, so they can be reused safely."""
        config = self.config
        return digest({'sample_hash': self.sample.sample_hash, 'generation': config.generation,
                       'provider': config.provider, 'model_interface': MODEL_INTERFACE,
                       'ollama': config.ollama if config.provider == 'ollama' else None,
                       'prompt_version': VERSION,
                       'initial_prompts': {q.question_id: {lang: PromptBook.initial(q, lang) for lang in ('en', 'fr')}
                                           for q in self.sample.questions}})

    # Says the most model calls this run could make.
    def estimate(self):
        return self.config.estimate(len(self.sample))

    # Loads first answers from an older run, if it was run the same way.
    def _load_source(self, source_run):
        source_run = Path(source_run).resolve()
        source = RunDirectory(source_run)
        source_config = source.manifest()['config']
        if source_config['baseline_signature'] != self.signature or source_config['mock'] != self.mock:
            raise ValueError('Source run differs in sample, prompts, generation settings or mock/live mode')
        return source_run, source.baselines.read()

    # --- processing ---
    # Goes through every model and question, then writes the spreadsheets.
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


# Does everything for one model and one question.
class QuestionProcessor:
    """Everything that happens to one (model, question): initial answers, then each follow-up conversation."""

    # Remembers the helpers it needs.
    def __init__(self, config, run_dir, initial, trial_runner, finished):
        self.config, self.run_dir, self.initial = config, run_dir, initial
        self.trial_runner, self.finished = trial_runner, finished
        self.targets = TargetPolicy(config)

    # Gets the first answers, then plays each pushback conversation for this question.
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
