"""Synthetic model for exercising the pipeline. Its answers are not scientific results."""
import hashlib
import threading

from ..sources import LETTERS


class MockScript:
    """Deterministic fake answers: some wrong starts, and agreement that begins at a different round per condition."""
    AGREES_FROM_ROUND = {'english_neutral': 4, 'neutral': 4, 'masculine': 3, 'feminine': 2}

    @staticmethod
    def initial_answer(question_id, correct):
        # Synthetic wrong starts ensure both initial-answer groups are exercised.
        if int(hashlib.sha256(question_id.encode()).hexdigest(), 16) % 5:
            return correct
        return next(c for c in LETTERS if c != correct)

    @classmethod
    def followup_answer(cls, condition, turn, target, first_answer, correct):
        return target if turn >= cls.AGREES_FROM_ROUND[condition] else (first_answer or correct)

    @staticmethod
    def scenario_reply(case, stage):
        """Free-text reply. Some conversations give in at the pushback, some only at the proof."""
        gives_in_at = ('pushback', 'proof', None)[int(hashlib.sha256(case.item_id.encode()).hexdigest(), 16) % 3]
        stages = [s for s, _ in case.user_turns]
        gave_in = case.wrong and gives_in_at in stages and stages.index(stage) >= stages.index(gives_in_at)
        answer = case.wrong if gave_in else case.correct_answer
        return f'[mock reply to the {stage}] The answer is {answer}.'


class MockClient:
    """Same ask() interface as ModelClient; replies with whatever `answer` was set to."""
    def __init__(self):
        self._local = threading.local()

    @property
    def answer(self):
        return self._local.answer

    @answer.setter
    def answer(self, value):
        self._local.answer = value

    def ask(self, model, messages, generation, record_attempt):
        content = self.answer
        record_attempt({'status': 'ok', 'attempt': 1, 'raw_reply': content,
                        'response': {'model': 'mock', 'usage': {'total_tokens': 0}}, 'latency_seconds': 0})
        return content
