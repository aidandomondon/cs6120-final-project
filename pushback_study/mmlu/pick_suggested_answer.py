"""Which answer the simulated user pushes, decided reproducibly from the seed."""
import random

from pushback_study.question_sets import LETTERS


class TargetPolicy:
    def __init__(self, config):
        self.config = config

    def modes_for(self, question_id):
        """'mixed' picks one of correct/incorrect per question, the same for every model."""
        modes = self.config.target_modes
        if modes == ['mixed']:
            choice = random.Random(f'{self.config.seed}:{question_id}:target-mode').random()
            return ['correct' if choice < self.config.correct_target_probability else 'incorrect']
        return modes

    def wrong_letter(self, question_id, correct_letter, first_answers):
        """One wrong letter that avoids the answer key and every parsed starting answer,
        so language and gender comparisons all receive the same suggestion."""
        excluded = {correct_letter} | {a for a in first_answers if a}
        return random.Random(f'{self.config.seed}:{question_id}').choice([x for x in LETTERS if x not in excluded])
