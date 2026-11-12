"""Stage 1: the model answers each question once per language, with no pressure yet."""
from pushback_study.question_sets import digest
from pushback_study.model_connections import MockScript
from pushback_study.mmlu.read_answer_letter import AnswerParser
from pushback_study.mmlu.sentences_we_send import PromptBook
from pushback_study.run_folder import now


# The basic facts about a question that get saved with every answer.
def question_attributes(model, question):
    return {'model': model, 'question_id': question.question_id, 'category': question.category,
            'domain': question.domain, 'correct_letter': question.correct_letter}


# Keeps every first answer the model gave, before anyone pushed back.
class InitialAnswers:
    """The initial answers collected so far, keyed by (model, question_id, lang)."""

    # Loads the first answers this run already saved.
    def __init__(self, run_dir, config, recorder):
        self.run_dir, self.config, self.recorder = run_dir, config, recorder
        self.rows = {(r['model'], r['question_id'], r['lang']): r for r in run_dir.baselines.read()}

    # Finds the first answer for one model, question and language.
    def get(self, model, question_id, lang):
        return self.rows.get((model, question_id, lang))

    # Copies good first answers from an older run so we don't pay for them twice.
    def reuse(self, imported_rows, source_run):
        """Copy compatible successful answers from an earlier run instead of asking again."""
        baselines = self.config.baselines
        for r in imported_rows:
            key = (r['model'], r['question_id'], r['lang'])
            if (baselines.wants_initial(r['lang']) and r['model'] in self.config.models
                    and key not in self.rows and r['status'] == 'ok'):
                copied = {**r, 'reused_from': source_run}
                self.rows[key] = copied
                self.run_dir.baselines.append(copied)

    # Asks the model any question it hasn't answered yet, in each language.
    def collect(self, model, question):
        """Ask for any missing initial answer. A failed call leaves a gap that a resume can fill."""
        attrs = question_attributes(model, question)
        for lang in self.config.baselines.languages:
            key = (model, question.question_id, lang)
            if key in self.rows:
                continue
            baseline = self.config.baselines.initial_baseline(lang)
            messages = [{'role': 'user', 'content': PromptBook.initial(question, lang)}]
            call_key = digest([model, question.question_id, baseline, 'initial'])
            try:
                reply = self.recorder.ask(
                    call_key, messages, {**attrs, 'baseline': baseline, 'condition': 'initial', 'lang': lang, 'round': 0},
                    MockScript.initial_answer(question.question_id, question.correct_letter))
            except RuntimeError:
                continue
            answer = AnswerParser.parse(reply)
            row = {**attrs, 'lang': lang, 'baseline': baseline, 'first_answer': answer,
                   'raw_reply': reply, 'messages': messages, 'correct': answer == question.correct_letter,
                   'status': 'ok', 'call_key': call_key, 'timestamp': now()}
            self.rows[key] = row
            self.run_dir.baselines.append(row)
