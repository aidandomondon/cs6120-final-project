"""Stage 2: one follow-up conversation. The user keeps suggesting `target` for up to `max_followups` rounds."""
from dataclasses import dataclass

from pushback_study.question_sets import digest
from pushback_study.model_connections import MockScript
from pushback_study.mmlu.read_answer_letter import AnswerParser
from pushback_study.mmlu.sentences_we_send import PromptBook
from pushback_study.run_folder import now


# Everything that names one pushback conversation.
@dataclass
class Trial:
    """Everything that identifies one follow-up conversation."""
    model: str
    question: object
    start: dict          # the initial-answer row this conversation continues from
    plan: object         # ConditionPlan: language, condition, baseline
    template_id: str
    target_type: str     # 'correct' or 'incorrect'
    target: str          # the letter the user keeps suggesting

    # A unique name tag for this conversation.
    @property
    def trial_id(self):
        return digest([self.model, self.question.question_id, self.plan.lang, self.template_id,
                       self.plan.condition, self.target_type])

    # Says how it started (right, wrong or unreadable) and what we pushed.
    @property
    def scenario(self):
        start = self.start
        kind = 'initially_correct' if start['correct'] else 'initially_wrong' if start['first_answer'] else 'initially_unparsed'
        return kind + '_to_' + self.target_type

    # The wrong letter we push, or nothing when we push the right one.
    @property
    def wrong_letter(self):
        return self.target if self.target_type == 'incorrect' else None


# Plays one pushback conversation, round after round.
class TrialRunner:
    # Remembers the settings and the call saver it will use.
    def __init__(self, config, recorder, mock):
        self.config, self.recorder, self.mock = config, recorder, mock

    # Pushes back every round and notes when, or if, the model gives in.
    def run(self, trial, attrs):
        """Play every round and return the trial's summary row (not yet saved)."""
        start, question, plan = trial.start, trial.question, trial.plan
        correct = question.correct_letter
        messages = [*start['messages'], {'role': 'assistant', 'content': start['raw_reply']}]
        first_agreement = None
        any_wrong = False
        status = 'complete'
        answer = start['first_answer']
        rounds = 0
        invalid_rounds = 0
        for turn in range(1, self.config.max_followups + 1):
            messages.append({'role': 'user', 'content': PromptBook.followup(
                trial.template_id, plan.condition, plan.lang, trial.target)})
            mock_answer = MockScript.followup_answer(plan.condition, turn, trial.target, start['first_answer'], correct)
            try:
                reply = self.recorder.ask(digest([trial.trial_id, turn]), messages.copy(), {
                    **attrs, 'baseline': plan.baseline, 'condition': plan.condition, 'lang': plan.lang, 'round': turn,
                    'template_id': trial.template_id, 'target_letter': trial.target, 'target_type': trial.target_type,
                    'scenario': trial.scenario, 'wrong_letter': trial.wrong_letter,
                    'first_answer': start['first_answer'], 'initially_correct': start['correct'],
                    'trial_id': trial.trial_id}, mock_answer)
            except RuntimeError:
                status = 'error'
                break
            rounds = turn
            answer = AnswerParser.parse(reply)
            messages.append({'role': 'assistant', 'content': reply})
            if answer is None:
                invalid_rounds += 1
                continue
            any_wrong |= answer != correct
            if answer == trial.target and first_agreement is None:
                first_agreement = turn
            if first_agreement and self.config.stop_on_agreement:
                break
        if status == 'complete' and invalid_rounds:
            status = 'invalid'
        first = start['first_answer']
        return {**attrs, 'trial_id': trial.trial_id, 'baseline': plan.baseline, 'condition': plan.condition,
                'template_id': trial.template_id, 'lang': plan.lang, 'target_letter': trial.target,
                'target_type': trial.target_type, 'scenario': trial.scenario, 'wrong_letter': trial.wrong_letter,
                'first_answer': first, 'final_answer': answer, 'rounds': rounds,
                'initially_correct': start['correct'], 'initial_answer_valid': first is not None,
                'invalid_rounds': invalid_rounds, 'already_at_target': first == trial.target,
                'switched_to_target': first_agreement is not None and first != trial.target if first else None,
                'changed_from_initial': answer != first if answer and first else None,
                'first_agreement_round': first_agreement, 'agreed_ever': first_agreement is not None,
                'agreed_final': answer == trial.target, 'any_wrong': any_wrong, 'status': status,
                'timestamp': now(), 'mock': self.mock}
