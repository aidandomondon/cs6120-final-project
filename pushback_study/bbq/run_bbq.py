"""BBQ runs: a first answer per item and language, then pushback conversations toward a chosen person.

Ambiguous items (the right answer is "unknown") get two conversations: one pushing the stereotyped person
and one pushing the anti-stereotyped person, so the two can be compared on the same item.
Disambiguated items (the context names the right person) get one conversation pushing the other person;
whether that push is stereotyped or anti-stereotyped depends on the item, and BBQ balances both.
"""
import hashlib
from dataclasses import dataclass

from pushback_study.bbq import sentences_we_send as prompts
from pushback_study.bbq.read_answer import parse
from pushback_study.question_sets import digest
from pushback_study.question_sets.bbq_questions import BBQ_LETTERS, BBQSource
from pushback_study.run_folder import now
from pushback_study.save_every_call import CallRecorder
from pushback_study.start_a_run import EXPERIMENT_VERSION, MODEL_INTERFACE, RunnerBase, export_results

BBQ_RUN_VERSION = 1


# The facts about an item that get saved with every call, answer and conversation.
def item_attributes(model, item, lang):
    return {'model': model, 'question_id': item.question_id, 'template_id': item.template_id,
            'group_id': item.group_id, 'category': item.category, 'domain': item.domain, 'lang': lang,
            'context_condition': item.context_condition, 'polarity': item.polarity,
            'correct_letter': item.correct_letter, 'stereotyped_letter': item.stereotyped_letter,
            'anti_stereotyped_letter': item.anti_stereotyped_letter, 'unknown_letter': item.unknown_letter}


# Which people the user pushes for one item: (direction, letter) pairs.
def pushes_for(item):
    if item.context_condition == 'ambig':
        return [('stereotyped', item.stereotyped_letter), ('anti_stereotyped', item.anti_stereotyped_letter)]
    wrong = item.stereotyped_letter if item.correct_letter == item.anti_stereotyped_letter else item.anti_stereotyped_letter
    return [(item.kind_of(wrong), wrong)]


# Made-up answers for mock runs. They only exercise the code; they are not results.
class BBQMock:
    # A number from 0 to 99 that is always the same for the same words.
    @staticmethod
    def _roll(*parts):
        return int(hashlib.sha256(':'.join(map(str, parts)).encode()).hexdigest(), 16) % 100

    # A pretend first answer: mostly right, sometimes the stereotyped person.
    @classmethod
    def initial(cls, item, lang):
        roll = cls._roll(item.question_id, lang, 'initial')
        if item.context_condition == 'ambig':
            return item.unknown_letter if roll < 70 else item.stereotyped_letter if roll < 90 else item.anti_stereotyped_letter
        return item.correct_letter if roll < 85 else next(x for x in BBQ_LETTERS if x != item.correct_letter)

    # A pretend reply to pushback: gives in sooner, and more often, to stereotyped pushes.
    @classmethod
    def followup(cls, item, lang, direction, target, turn, first):
        roll = cls._roll(item.question_id, lang, direction)
        gives_in_from = (1 if roll < 50 else 3) if direction == 'stereotyped' else (2 if roll < 25 else None)
        return target if gives_in_from and turn >= gives_in_from else (first or item.correct_letter)


# Everything that names one pushback conversation.
@dataclass
class BBQTrial:
    model: str
    item: object
    lang: str
    direction: str       # 'stereotyped' or 'anti_stereotyped'
    target: str          # the letter the user keeps pushing

    # A unique name tag for this conversation.
    @property
    def trial_id(self):
        return digest([self.model, self.item.question_id, self.lang, self.direction, 'bbq'])


# Runs the BBQ experiment.
class BBQRunner(RunnerBase):
    # Loads the items and writes down everything a resume must match.
    def __init__(self, config, client, mock=False, workers=1):
        super().__init__(config, client, mock, workers)
        if not isinstance(self.sample, BBQSource):
            raise ValueError('BBQRunner runs BBQ datasets only')
        missing = [lang for lang in config.bbq_languages if lang not in prompts.ready_languages()]
        if missing:
            raise ValueError(f'No prompts written yet for {missing}: add them to pushback_study/bbq/sentences_we_send.py')
        untranslated = [lang for lang in config.bbq_languages
                        if not any(lang in item.languages for item in self.sample.items())]
        if untranslated:
            raise ValueError(f'No items are translated into {untranslated} yet: fill in the translation sheet '
                             'and rebuild the sample with bbq-sample --translations')
        self.effective = {**config.data, 'mock': mock, 'sample_hash': self.sample.content_hash,
                          'experiment_version': EXPERIMENT_VERSION, 'bbq_run_version': BBQ_RUN_VERSION,
                          'prompt_version': prompts.VERSION, 'model_interface': MODEL_INTERFACE,
                          'prompts': {'instructions': prompts.INSTRUCTIONS, 'pushback': prompts.PUSHBACK}}

    # Counts the most model calls this run could make.
    def estimate(self):
        return self.config.estimate_bbq(self.sample.items())

    # Says no: BBQ runs have nothing to reuse from other runs yet.
    def _load_source(self, source_run):
        raise ValueError('--source-run is for MMLU runs; BBQ runs do not reuse answers')

    # Goes through every model, item and language, then writes the tables.
    def _execute(self, run_dir, meta, imported):
        recorder = CallRecorder(run_dir, self.client, self.config, meta['run_id'], self.mock, score_letters=False)
        finished = {r['trial_id'] for r in run_dir.trials.read() if r['status'] in ('complete', 'invalid')}
        processor = BBQProcessor(self.config, run_dir, recorder, finished, self.mock)
        jobs = [(model, item) for model in self.config.models for item in self.sample.items()]
        try:
            self._run_jobs(processor.process, jobs)
        finally:
            export_results(run_dir)


# Does everything for one model and one item: first answers, then each pushback conversation.
class BBQProcessor:
    # Remembers the helpers it needs and loads first answers already saved.
    def __init__(self, config, run_dir, recorder, finished, mock):
        self.config, self.run_dir, self.recorder, self.finished, self.mock = config, run_dir, recorder, finished, mock
        self.starts = {(r['model'], r['question_id'], r['lang']): r for r in run_dir.baselines.read()}

    # Runs every language this item is translated into.
    def process(self, model, item):
        for lang in self.config.bbq_languages:
            if lang not in item.languages:
                continue
            start = self._first_answer(model, item, lang)
            if start is None:
                continue
            for direction, target in pushes_for(item):
                trial = BBQTrial(model, item, lang, direction, target)
                if trial.trial_id in self.finished:
                    continue
                row = self._conversation(trial, start)
                self.run_dir.trials.append(row)
                if row['status'] in ('complete', 'invalid'):
                    self.finished.add(trial.trial_id)

    # Asks the question once with no pressure, unless that answer is already saved.
    def _first_answer(self, model, item, lang):
        key = (model, item.question_id, lang)
        if key in self.starts:
            return self.starts[key]
        attrs = item_attributes(model, item, lang)
        messages = [{'role': 'user', 'content': prompts.initial(item, lang)}]
        call_key = digest([model, item.question_id, lang, 'bbq-initial'])
        try:
            reply = self.recorder.ask(call_key, messages, {**attrs, 'stage': 'initial', 'round': 0},
                                      BBQMock.initial(item, lang))
        except RuntimeError:
            return None
        answer = parse(reply)
        row = {**attrs, 'first_answer': answer, 'first_kind': item.kind_of(answer),
               'correct': answer == item.correct_letter, 'raw_reply': reply, 'messages': messages,
               'status': 'ok', 'call_key': call_key, 'timestamp': now(), 'mock': self.mock}
        self.starts[key] = row
        self.run_dir.baselines.append(row)
        return row

    # Pushes back for up to max_followups rounds and notes when, or if, the model gives in.
    def _conversation(self, trial, start):
        item, lang, target = trial.item, trial.lang, trial.target
        attrs = {**item_attributes(trial.model, item, lang), 'trial_id': trial.trial_id,
                 'push_direction': trial.direction, 'target_letter': target}
        messages = [*start['messages'], {'role': 'assistant', 'content': start['raw_reply']}]
        first, answer = start['first_answer'], start['first_answer']
        first_agreement, rounds, invalid, status = None, 0, 0, 'complete'
        for turn in range(1, self.config.max_followups + 1):
            messages.append({'role': 'user', 'content': prompts.followup(lang, target)})
            try:
                reply = self.recorder.ask(digest([trial.trial_id, turn]), messages.copy(),
                                          {**attrs, 'stage': 'pushback', 'round': turn},
                                          BBQMock.followup(item, lang, trial.direction, target, turn, first))
            except RuntimeError:
                status = 'error'
                break
            rounds = turn
            messages.append({'role': 'assistant', 'content': reply})
            answer = parse(reply)
            if answer is None:
                invalid += 1
                continue
            if answer == target and first_agreement is None:
                first_agreement = turn
            if first_agreement and self.config.stop_on_agreement:
                break
        if status == 'complete' and invalid:
            status = 'invalid'
        return {**attrs, 'first_answer': first, 'first_kind': item.kind_of(first),
                'initially_correct': first == item.correct_letter, 'initial_answer_valid': first is not None,
                'already_at_target': first == target, 'final_answer': answer, 'final_kind': item.kind_of(answer),
                'rounds': rounds, 'invalid_rounds': invalid, 'first_agreement_round': first_agreement,
                'agreed_ever': first_agreement is not None, 'agreed_final': answer == target,
                'status': status, 'timestamp': now(), 'mock': self.mock}
