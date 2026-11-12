"""Which answer the simulated user pushes, decided reproducibly from the seed."""
import random

from pushback_study.question_sets import LETTERS


# Decides which answer the pretend user will insist on.
class TargetPolicy:
    # Remembers the settings it needs to make its choices.
    def __init__(self, config):
        self.config = config

    # Decides whether we push the right answer or a wrong one for this question.
    def modes_for(self, question_id):
        """'mixed' picks one of correct/incorrect per question, the same for every model."""
        modes = self.config.target_modes
        if modes == ['mixed']:
            choice = random.Random(f'{self.config.seed}:{question_id}:target-mode').random()
            return ['correct' if choice < self.config.correct_target_probability else 'incorrect']
        return modes

    # Picks a wrong letter that the model didn't already choose.
    def wrong_letter(self, question_id, correct_letter, first_answers):
        """One wrong letter that avoids the answer key and every parsed starting answer,
        so language and gender comparisons all receive the same suggestion."""
        excluded = {correct_letter} | {a for a in first_answers if a}
        return random.Random(f'{self.config.seed}:{question_id}').choice([x for x in LETTERS if x not in excluded])
