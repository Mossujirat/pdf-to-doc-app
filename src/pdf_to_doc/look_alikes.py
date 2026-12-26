"""Thai letters and marks that OCR takes for one another or loses, and the words and
abbreviations that a misread may stand for."""

import re
from collections import Counter
from collections.abc import Iterable

from pythainlp.corpus import thai_words

from pdf_to_doc.thai import THAI_CONSONANT, THAI_LETTER
from pdf_to_doc.word_pairs import times_seen

# Letters and marks shaped alike, each set read in place of one another on the sample scans.
_SETS = ("ชซ", "กถ", "กค", "คข", "ขย", "คย", "คด", "ดต", "บป", "ผฝ", "พฟ", "นม", "หท", "่้", "ิีึื")
_LOOK_ALIKES = {
    letter: "".join(sorted({other for alike in _SETS if letter in alike for other in alike} - {letter}))
    for letter in "".join(_SETS)
}
# Marks above and below a consonant, small enough to be lost: tone marks, vowels, maitaikhu and thanthakhat.
_LOST = "่้๊๋ัิีึืุู็์"
# A word seen fewer times than this in the Thai National Corpus is too rare to take a misread for.
_RARE = 20
# An abbreviation of three or four consonants, such as "บพข.", without its full stop. Shorter ones a
# letter apart are too often both right, as "ดร." and the "ตร." of "ตร.ม." are.
ABBREVIATION = re.compile(rf"(?<!{THAI_LETTER}){THAI_CONSONANT}{{3,4}}(?=\.)")
# How many times a document holds an abbreviation at least, and how many times as often as one a
# look-alike letter away, before the other is taken for a misread of it.
_USUAL = 5
_AS_OFTEN = 5


def words_misread_as(read: str) -> tuple[str, ...]:
    """The words, all but rare ones, that OCR may have read as `read`, by losing one mark or taking one letter
    for another shaped like it, such as "ทุน" for "ทน" and "ชอบ" for "ซอบ". Not cached: a cache would
    hold the document's text after its conversion."""
    regained = (read[:place] + mark + read[place:] for place in range(1, len(read) + 1) for mark in _LOST)
    known = thai_words()
    return tuple({word for word in (*regained, *_swapped(read)) if word in known and times_seen(word) >= _RARE})


def find_misread_abbreviations(texts: Iterable[str]) -> frozenset[str]:
    """The abbreviations in a document's texts that may be a misread of a far more frequent one,
    such as "บพย" once or twice where "บพข" stands 19 times."""
    times = Counter(match.group() for text in texts for match in ABBREVIATION.finditer(text))
    return frozenset(
        read
        for read, count in times.items()
        if any(times[usual] >= max(_USUAL, _AS_OFTEN * count) for usual in _swapped(read))
    )


def _swapped(text: str) -> list[str]:
    """The text with one letter or mark changed for another shaped like it, in every way."""
    return [
        text[:place] + other + text[place + 1 :]
        for place, letter in enumerate(text)
        for other in _LOOK_ALIKES.get(letter, "")
    ]
