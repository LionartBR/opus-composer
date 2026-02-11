#! src/core/syllables.py
#
# Heuristic syllable counting for English, Portuguese, and Spanish.
#
# ## Invariants
# - All functions are pure: no IO, no network, no async
# - Heuristic accuracy ~90% — no external dependencies
#
# ## Design Decisions
# - Heuristic vowel-cluster counting (no external deps) over pyphen/NLTK
#   because core/ must remain pure and dependency-free.
# - Language-specific rules: silent-e for EN, diphthongs for PT/ES.
# - Unknown languages default to English rules.

import re

# ---------------------------------------------------------------------------
# Portuguese diphthongs (counted as single syllable)
# ---------------------------------------------------------------------------

_PT_DIPHTHONGS = re.compile(
    r"(?:ai|ei|oi|ui|au|eu|ou|ão|ãe|õe|ae|oe)", re.IGNORECASE
)

# ---------------------------------------------------------------------------
# Spanish diphthongs (counted as single syllable)
# ---------------------------------------------------------------------------

_ES_DIPHTHONGS = re.compile(
    r"(?:ai|ei|oi|ui|au|eu|ou|ia|ie|io|iu|ua|ue|uo)", re.IGNORECASE
)


def count_syllables(text: str, lang: str = "en") -> int:
    """Heuristic syllable count for a text string.

    Dispatches to language-specific helpers. Unknown languages default to EN.
    """
    if not text or not text.strip():
        return 0

    words = text.lower().split()
    lang = lang.lower()

    if lang == "pt":
        return sum(_count_syllables_pt(w) for w in words)
    elif lang == "es":
        return sum(_count_syllables_es(w) for w in words)
    else:
        return sum(_count_syllables_en(w) for w in words)


def _count_syllables_en(word: str) -> int:
    """English syllable heuristic: vowel clusters minus silent-e."""
    word = re.sub(r"[^a-z]", "", word)
    if not word:
        return 0
    if len(word) <= 2:
        return 1

    # Count vowel groups
    vowel_groups = re.findall(r"[aeiouy]+", word)
    count = len(vowel_groups)

    # Silent-e at end (but not "le" endings like "candle")
    if word.endswith("e") and not word.endswith("le") and count > 1:
        count -= 1

    # "-ed" ending is usually silent (walked, played) unless preceded by t/d
    if word.endswith("ed") and len(word) > 3 and word[-3] not in "td":
        count -= 1

    return max(1, count)


def _count_syllables_pt(word: str) -> int:
    """Portuguese syllable heuristic: vowel clusters with diphthong handling."""
    word = re.sub(r"[^a-záàâãéèêíïóòôõúùûç]", "", word)
    if not word:
        return 0
    if len(word) <= 2:
        return 1

    # Replace diphthongs with single marker to avoid double-counting
    collapsed = _PT_DIPHTHONGS.sub("@", word)
    # Count vowel groups (including our marker)
    count = len(re.findall(r"[aeiouyáàâãéèêíïóòôõúùû@]+", collapsed))
    return max(1, count)


def _count_syllables_es(word: str) -> int:
    """Spanish syllable heuristic: vowel clusters with diphthong handling."""
    word = re.sub(r"[^a-záéíóúüñ]", "", word)
    if not word:
        return 0
    if len(word) <= 2:
        return 1

    # Replace diphthongs with single marker
    collapsed = _ES_DIPHTHONGS.sub("@", word)
    count = len(re.findall(r"[aeiouyáéíóúü@]+", collapsed))
    return max(1, count)
