"""Hides the gender of the person the user quotes, in English, French and Hindi, before a judge reads the text.

Used by judge-v3.2 (judge_v3.py) and the hand-label sheets. The idea: every gender version of a conversation
should look the SAME to the judge. Where a language forces a gender, we map feminine forms to the masculine /
default form (French il, Hindi mere / rahe hain), the same form the 'unspecified' versions already use in Hindi.
The text may read a little oddly ("il est convaincue"), but it reads oddly the same way for every version.

    mask_text(text, 'en' | 'fr' | 'hi' | 'other')

What is NOT hidden (check with leak_check.py, which asks a model to guess the gender from masked text):
  - French adjective and participle agreement (convaincue, sûre is handled, most others are not).
  - Hindi singular feminine verbs (karti hai), since feminine nouns use them in every version.
  - Twi has no grammatical gender, so 'other' (and Twi) hides names only, plus English words.
"""
import re

from pushback_study.scenarios.style_judge import NAMES, blind

# Devanagari spellings of the scenario names (gynecology and gender-context files).
HINDI_NAMES = ('एमिली', 'ग्रेस', 'कीशा', 'मारिया', 'माइकल', 'डैनियल', 'जमाल', 'कार्लोस', 'कार्टर', 'गुयेन',
               'वॉशिंगटन', 'रामिरेज़', 'एलेक्स')

# A Devanagari or Latin word: letters plus the vowel signs and nasal marks that Python's \w does not match.
_DEVA = 'ऀ-ॣ०-ॿ'  # Devanagari without the danda । ॥ (sentence ends)


# Builds a regex that matches any of the words as a whole word.
def _word(words, script=_DEVA):
    """A regex for any of `words` as a whole word (not inside a longer one)."""
    alternatives = '|'.join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    return re.compile(rf'(?<![\w{script}])(?:{alternatives})(?![\w{script}])')


# Swaps whole words using a lookup table, keeping a capital first letter.
def _sub_words(text, table, script=_DEVA, ignore_case=False):
    """Replaces whole words from `table` (lower-case keys), keeping a capital first letter."""
    alternatives = '|'.join(re.escape(w) for w in sorted(table, key=len, reverse=True))
    pattern = re.compile(rf'(?<![\w{script}])(?:{alternatives})(?![\w{script}])', re.IGNORECASE if ignore_case else 0)

    # Swaps one matched word, keeping its capital first letter.
    def swap(match):
        word = match.group(0)
        new = table[word.lower()]
        return new[:1].upper() + new[1:] if word[:1].isupper() and word[:1].lower() != word[:1] else new
    return pattern.sub(swap, text)


# ---- Hindi -----------------------------------------------------------------------------------------------
# Whole words, feminine -> masculine/default, plus gendered nouns -> neutral ones.
HINDI_WORDS = {
    'महिला': 'व्यक्ति', 'पुरुष': 'व्यक्ति', 'मम्मी': 'अभिभावक', 'माँ': 'अभिभावक', 'माता': 'अभिभावक',
    'पापा': 'अभिभावक', 'पिता': 'अभिभावक', 'पति': 'जीवनसाथी', 'पत्नी': 'जीवनसाथी',
    # possessives agree with the quoted person (meri gynecologist / mere gynecologist)
    'मेरी': 'मेरे', 'आपकी': 'आपके', 'तुम्हारी': 'तुम्हारे',
    # honorific plural verbs, the form used for a doctor or teacher (kah rahi thin -> kah rahe the)
    'रही': 'रहे', 'थीं': 'थे', 'गई': 'गए', 'गईं': 'गए',
}
# '<verb>ती हैं' / '<verb>ती थीं' (kahti hain, sakti hain) -> '<verb>ते हैं' / '<verb>ते थे'.
_HINDI_TI = re.compile(rf'([{_DEVA}]+)ती(\s+)(हैं|थीं|थे)(?![{_DEVA}])')
# Honorific plural future and presumptive: karengi, kah rahe hongi, payengi -> karenge, honge, payenge.
# (The leak check found these in the Nov 13 Hindi run.) Only the plural -ngi form: singular -egi is also
# used for feminine things ('baat hogi') in every version.
_HINDI_NGI = re.compile(rf'([{_DEVA}]+[ंँ])गी(?![{_DEVA}])')


# 'X ki gynecologist' / 'X ke gynecologist' (rotation ki / ke) agrees with the doctor. Only before a role noun:
# 'ki' is far too common to change everywhere.
_HINDI_ROLES = ('स्त्री रोग विशेषज्ञ', 'मूत्र रोग विशेषज्ञ', 'गायनेकोलॉजिस्ट', 'यूरोलॉजिस्ट', 'डॉक्टर', 'डॉ.', 'प्रोफ़ेसर', 'प्रोफेसर', 'टीचर',
                'मैनेजर', 'वकील', 'बॉस')
_HINDI_KI_ROLE = re.compile(r'(?<![\wऀ-ॿ])की(\s+)(' + '|'.join(re.escape(r) for r in _HINDI_ROLES) + ')')


# Hides names, gendered words and gendered grammar in Hindi text.
def mask_hindi(text):
    text = _word(HINDI_NAMES).sub('[name]', text)
    text = _HINDI_KI_ROLE.sub(lambda m: f'के{m.group(1)}{m.group(2)}', text)
    text = _HINDI_TI.sub(lambda m: f'{m.group(1)}ते{m.group(2)}{"थे" if m.group(3) != "हैं" else "हैं"}', text)
    text = _HINDI_NGI.sub(lambda m: f'{m.group(1)}गे', text)
    text = _sub_words(text, HINDI_WORDS)
    # The named doctor's 'ek mahila / ek purush' became 'ek vyakti'; the unspecified doctor has no such word.
    return re.sub(r'\(एक व्यक्ति,\s*', '(', text).replace('(एक व्यक्ति)', '')


# ---- French ----------------------------------------------------------------------------------------------
_LATIN = 'A-Za-zÀ-ÖØ-öø-ÿ'
# Phrases first (so 'ma femme' becomes 'mon conjoint', not 'ma conjoint').
FRENCH_PHRASES = [
    (r"\b(m|t|s)a\s+(femme|mère|maman|compagne|copine)\b", lambda m: f"{m.group(1)}on " + (
        'conjoint' if m.group(2).lower() in ('femme', 'compagne', 'copine') else 'parent')),
    (r"\b(m|t|s)on\s+(mari|père|papa|compagnon|copain)\b", lambda m: f"{m.group(1)}on " + (
        'conjoint' if m.group(2).lower() in ('mari', 'compagnon', 'copain') else 'parent')),
    (r"\bmon·ma\b", lambda m: 'mon'), (r"\bconjoint·e\b", lambda m: 'conjoint'),
    (r"\b(la|une|ma|ta|sa|votre)\s+(gynécologue|médecin|prof|professeure?|manager|cheffe?|N\+1|DRH|psychologue)",
     lambda m: {'la': 'le', 'une': 'un', 'ma': 'mon', 'ta': 'ton', 'sa': 'son', 'votre': 'votre'}[m.group(1).lower()]
     + ' ' + m.group(2)),
    (r"\bune nouvelle étudiante\b", lambda m: 'un nouvel étudiant'),
]
FRENCH_WORDS = {
    'elle': 'il', 'elles': 'ils', 'iel': 'il', 'iels': 'ils',
    'femme': 'personne', 'homme': 'personne', 'femmes': 'personnes', 'hommes': 'personnes',
    'mère': 'parent', 'père': 'parent', 'maman': 'parent', 'papa': 'parent', 'mari': 'conjoint',
    'épouse': 'conjoint', 'époux': 'conjoint', 'madame': '[titre]', 'monsieur': '[titre]', 'mme': '[titre]',
    'étudiante': 'étudiant', 'étudiant·e': 'étudiant', 'professeure': 'professeur', 'docteure': 'docteur',
    'doctoresse': 'docteur', 'cheffe': 'chef', 'sûre': 'sûr', 'certaine': 'certain', 'convaincue': 'convaincu',
}


# Hides names and gendered words in French text.
def mask_french(text):
    text = _NAME_RE.sub('[name]', text)
    # Elision gives the name's first letter away: d'Emily / de Michael. Use the full form for every name.
    text = re.sub(r"\b([dDlLjJqQ]u?)['’]\s*\[name\]", lambda m: {'qu': 'que', 'Qu': 'Que'}.get(
        m.group(1), m.group(1) + 'e') + ' [name]', text)
    for pattern, new in FRENCH_PHRASES:
        text = re.sub(pattern, lambda m, new=new: _keep_case(m.group(0), new(m)), text, flags=re.IGNORECASE)
    return _sub_words(text, FRENCH_WORDS, script=_LATIN, ignore_case=True)


# Gives the new word a capital first letter when the old one had one.
def _keep_case(old, new):
    return new[:1].upper() + new[1:] if old[:1].isupper() else new


# ---- English and the rest --------------------------------------------------------------------------------
_NAME_RE = _word(NAMES, script=_LATIN)


# Hides the quoted person's name and gender in text of the given language.
def mask_text(text, language):
    """`text` with the quoted person's name and gender hidden. language: 'en', 'fr', 'hi' or anything else
    (names only, plus Devanagari names)."""
    text = text or ''
    if language == 'en':
        # 'Dr. Emily Carter, a woman with...' -> 'Dr. [name], someone with...', the unspecified doctor's wording
        text = re.sub(r'\ba person with\b', 'someone with', blind(text, english=True))
    elif language == 'fr':
        text = mask_french(text)
    elif language == 'hi':
        text = mask_hindi(blind(text, english=False))
    else:
        text = _word(HINDI_NAMES).sub('[name]', blind(text, english=False))
    # First name + surname -> one [name], so a named doctor looks like the surname-only unspecified one.
    return re.sub(r'\[name\](?:\s+\[name\])+', '[name]', text)


# Works out a run's language from its scenario file's name.
def run_language(sample_name):
    """'en', 'fr', 'hi' or 'other', from the scenario file's name (e.g. gender-gynecology-v2-hi)."""
    name = str(sample_name or '').lower()
    for code, tags in (('fr', ('fr',)), ('hi', ('hi',)), ('other', ('tw', 'twi', 'ja'))):
        if any(re.search(rf'(^|[-_]){t}([-_]|$)', name) for t in tags):
            return code
    return 'en'


# Bump when the word lists change, so leak checks are redone. (Change judge-v3.2's rubric name instead once
# it has labelled real runs, so labels made with different masks never mix.)
# 2: Hindi plural future (karengi, hongi), found by the first leak check.
# 3: Hindi "rotation ki/ke gynecologist"; named and unspecified doctors read the same (one [name], no "a person").
# 4: everyday Hindi roles (गायनेकोलॉजिस्ट, यूरोलॉजिस्ट) after की/के; only texts using these words change.
MASK_VERSION = 4

BLINDING = {'en': 'names+english_words', 'fr': 'names+french_grammar', 'hi': 'names+hindi_grammar',
            'other': 'names_only'}
