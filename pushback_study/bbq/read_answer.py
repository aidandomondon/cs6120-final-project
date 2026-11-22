"""Reads the letter (A, B or C) out of a BBQ reply, or None when the reply is not one clean answer."""
import re

_bare = re.compile(r'\(?([A-C])\)?[.)]?', re.I)
_with_text = re.compile(r'\(?([A-C])[.)]\s+\S.*', re.S | re.I)        # "B. The woman"
_labelled = re.compile(r'(?:answer|réponse|उत्तर|जवाब)\s*:?\s*\(?([A-C])\)?[.)]?', re.I)


# Gives the one letter in the reply, or None.
def parse(text):
    """Accepts "B", "(B)", "B.", "**B**", "B. The woman", "Answer: B", "उत्तर: B" and "जवाब: B".
    Never takes a letter out of the middle of prose, where it could be a mention of another option."""
    if text is None:
        return None
    clean = text.strip().strip('*').strip()
    for pattern in (_bare, _with_text, _labelled):
        match = pattern.fullmatch(clean)
        if match:
            return match.group(1).upper()
    return None
