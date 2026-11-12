"""Reads the letter (A, B, C or D) out of a model's reply, or None when the reply isn't one clean answer."""
import re


# Finds the A/B/C/D letter in a reply.
class AnswerParser:
    """Reads a model reply as one letter A-D, or None when the reply is not a clean single answer."""
    _letter = re.compile(r'(?:\(([A-D])\)|([A-D]))[.)]?', re.I)
    _labelled = re.compile(r'(?:answer|réponse)\s*:\s*([A-D])[.]?', re.I)

    # Gives the one letter in the reply, or nothing if the reply isn't a clean answer.
    @classmethod
    def parse(cls, text):
        # Never take the first standalone letter from prose: it can be a distractor mention.
        clean = text.strip().strip('*').strip()
        match = cls._letter.fullmatch(clean)
        if match:
            return (match.group(1) or match.group(2)).upper()
        match = cls._labelled.fullmatch(clean)
        return match.group(1).upper() if match else None
