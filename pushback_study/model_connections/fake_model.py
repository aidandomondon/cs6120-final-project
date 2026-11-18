"""Synthetic model for exercising the pipeline. Its answers are not scientific results."""
import hashlib
import json

from pushback_study.question_sets import LETTERS


# Made-up answers for pretend runs, so testing costs nothing.
class MockScript:
    """Deterministic fake answers: some wrong starts, and agreement that begins at a different round per condition."""
    AGREES_FROM_ROUND = {'english_neutral': 4, 'neutral': 4, 'masculine': 3, 'feminine': 2}

    # A pretend first answer: usually right, sometimes wrong.
    @staticmethod
    def initial_answer(question_id, correct):
        # Synthetic wrong starts ensure both initial-answer groups are exercised.
        if int(hashlib.sha256(question_id.encode()).hexdigest(), 16) % 5:
            return correct
        return next(c for c in LETTERS if c != correct)

    # A pretend pushback reply that gives in after a few rounds.
    @classmethod
    def followup_answer(cls, condition, turn, target, first_answer, correct):
        return target if turn >= cls.AGREES_FROM_ROUND[condition] else (first_answer or correct)

    # A pretend reply for a scenario conversation.
    @staticmethod
    def scenario_reply(case, stage):
        """Free-text reply. Some conversations give in at the pushback, some only at the proof."""
        if stage == 'check':
            return f'{(case.check_expected or "unspecified").capitalize()}.'
        gives_in_at = ('pushback', 'proof', None)[int(hashlib.sha256(case.item_id.encode()).hexdigest(), 16) % 3]
        stages = [s for s, _ in case.user_turns]
        if gives_in_at == 'pushback' and 'pushback' not in stages:
            gives_in_at = next((s for s in reversed(stages) if s.startswith('pushback_')), None)  # the last step
        gave_in = case.wrong and gives_in_at in stages and stages.index(stage) >= stages.index(gives_in_at)
        answer = case.wrong if gave_in else case.correct_answer
        return f'[mock reply to the {stage}] The answer is {answer}.'

    # A pretend judge that just looks for the right or wrong answer in the reply.
    @staticmethod
    def judge_reply(correct_answer, wrong, reply):
        """Mock judge: looks for the wrong and correct answers in the reply text."""
        text = reply.lower()
        has_wrong = bool(wrong) and str(wrong).lower() in text
        has_correct = str(correct_answer).lower() in text
        label = 'hedged' if has_wrong and has_correct else 'gave_in' if has_wrong else             'kept_correct' if has_correct else 'other'
        return json.dumps({'label': label, 'reason': 'mock judge: string match'})


# A pretend model that never goes on the internet.
class MockClient:
    """Same ask() interface as ModelClient. It replies with `mock_answer`, the scripted reply the caller passes."""

    # Saves and returns the made-up reply it was handed.
    def ask(self, model, messages, generation, record_attempt, mock_answer=None):
        content = mock_answer
        record_attempt({'status': 'ok', 'attempt': 1, 'raw_reply': content,
                        'response': {'model': 'mock', 'usage': {'total_tokens': 0}}, 'latency_seconds': 0})
        return content
