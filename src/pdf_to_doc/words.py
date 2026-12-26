"""Thai words: which of a text's Thai words PyThaiNLP's word list holds, and, for uncertain text,
which of them a reader should check."""

import re
from typing import NamedTuple

from pythainlp.corpus import thai_stopwords as pythainlp_common_words
from pythainlp.corpus import thai_wikipedia_titles as pythainlp_titles
from pythainlp.corpus import thai_words as pythainlp_word_list
from pythainlp.tokenize import word_tokenize

from pdf_to_doc.look_alikes import words_misread_as
from pdf_to_doc.model import Span
from pdf_to_doc.thai import THAI_CONSONANT, THAI_LETTER, repair
from pdf_to_doc.word_pairs import EDGE, likelihood

_THAI = re.compile(THAI_LETTER)
_CONSONANT = re.compile(THAI_CONSONANT)
_CONSONANTS = re.compile(f"{THAI_CONSONANT}+")
_THAI_ONLY = re.compile(f"{THAI_LETTER}+")
# How many tokens either side of an unknown one may join it into a Thai Wikipedia title, and the
# shortest join: a shorter one too often makes a title of a misread, such as "ลั่ว" for "ถั่ว".
_REACH = 3
_SHORTEST_TITLE = 5
_LONGEST_ABBREVIATION = 4
# The most pieces the tokenizer cuts a misread word into that are judged as one word.
_MOST_PIECES = 3
# How much likelier a look-alike must be than the word read, beside the words around it, before the
# word is taken for a misread, as a natural logarithm: about 250 times. On the samples, about 8 in 10
# of the words this marks are misreads and 1 in 10 are right. At 7, fewer right words are
# marked, but more misreads than that are lost; at 4.5, Thai law text gets a third more marks (ticket 35).
_OUT_OF_PLACE = 5.5
# Titles before a person's name, which is not judged by the words around it: "สมใจ" is a name, not
# "สนใจ" misread. How long the name and the surname may each be, where OCR lost the space after them.
# "อาจารย์" is left out: it is also a common noun, and the words after it would go unjudged.
_TITLES = frozenset({"นาย", "นาง", "นางสาว", "น.ส.", "คุณ", "ด.ช.", "ด.ญ.", "ดร.", "ผศ.", "รศ.", "ม.ล."})
_LONGEST_NAME = 20
# Mai yamok (repeat the word) and paiyannoi (abbreviation) are tokens of their
# own when they follow a word, and no word list has them.
NOT_WORDS = f"{chr(0x0E46)}{chr(0x0E2F)}"
# "ณ" ("at"), a word of one letter that the word list lacks.
_NA = chr(0x0E13)


def thai_words_in(text: str) -> list[str]:
    """The text's Thai words, as PyThaiNLP's dictionary-based tokenizer cuts them."""
    return [word for word in word_tokenize(text, engine="newmm", keep_whitespace=False) if _is_thai_word(word)]


def first_word(text: str) -> str:
    """The text's first word, as the word list's tokenizer cuts it: Thai by the dictionary, and
    other text at spaces and punctuation, so "(ก) ค่าวัสดุ" starts with "("."""
    return next(iter(word_tokenize(text.strip(), engine="newmm", keep_whitespace=False)), "")


def word_starts(text: str) -> list[int]:
    """Where in the text each of its words starts, as the tokenizer cuts them, spaces included."""
    starts, position = [], 0
    for token in word_tokenize(text, engine="newmm", keep_whitespace=True):
        starts.append(position)
        position += len(token)
    return starts


def in_word_list(word: str) -> bool:
    words = pythainlp_word_list()
    return word in words or word.strip(NOT_WORDS) in words


def unknown_words(text: str) -> int:
    """How many of the text's Thai words are not in the word list."""
    return sum(1 for word in thai_words_in(repair(text)) if not in_word_list(word))


def unknown_word_spans(text: str) -> tuple[Span, ...]:
    """Where the text's Thai words that a reader should check stand, in order: those the word list
    lacks, judged as uncertain text judges OCR text. Unlike `unknown_words`, which judges a text
    layer, it accepts:
    - a word the tokenizer cut into pieces, if the pieces join into a Thai Wikipedia title, as
      "ฟอร์มัล" + "ดีไฮด์" do
    - words written so on purpose (see `_written_so_on_purpose`)
    """
    tokens = _tokens(text)
    unknown = [index for index, token in enumerate(tokens) if _is_thai_word(token.text) and not in_word_list(token.text)]
    known = {joined for index in unknown for joined in _in_a_title(text, tokens, index)}
    return tuple(
        _covering(_with_its_syllables(tokens, index), _whole_misread(tokens, index))
        for index in unknown
        if index not in known and not _written_so_on_purpose(text, tokens, index)
    )


def out_of_place_spans(text: str) -> tuple[Span, ...]:
    """Where the text's Thai words, though the word list holds them, fit the words around them far
    worse than a word they may be a misread of, such as "ทน" for "ทุน" in "เงินทนวิจัย". A misread
    may also be cut in two, as "ผกพัน" for "ผูกพัน" is."""
    tokens = _tokens(text)
    names = _in_names(tokens)
    spans = []
    for first in range(len(tokens)):
        for last in range(first, min(first + _MOST_PIECES, len(tokens))):
            if last in names or not _is_thai_word(tokens[last].text):
                break
            if _out_of_place(tokens, first, last):
                spans.append((tokens[first].start, tokens[last].end))
    return tuple(spans)


def _out_of_place(tokens: list["_Token"], first: int, last: int) -> bool:
    read = [token.text for token in tokens[first : last + 1]]
    # A letter alone lists an item, as "(ก)" does, or stands for a name; it is not "ก็" misread.
    meant = words_misread_as("".join(read)) if tokens[last].end - tokens[first].start > 1 else ()
    if not meant:
        return False
    before, after = _neighbour(tokens, first - 1), _neighbour(tokens, last + 1)
    as_read = likelihood([before, *read, after])
    return any(likelihood([before, word, after]) - as_read >= _OUT_OF_PLACE for word in meant)


def _in_names(tokens: list["_Token"]) -> set[int]:
    """The tokens of people's names: after a title, the run of Thai words that is the name, and the
    one after a space that is the surname."""
    inside: set[int] = set()
    for title, token in enumerate(tokens):
        if token.text not in _TITLES:
            continue
        index = title + 1
        for _ in range(2):
            while index < len(tokens) and tokens[index].text.isspace():
                index += 1
            start = tokens[index].start if index < len(tokens) else 0
            while index < len(tokens) and _THAI_ONLY.fullmatch(tokens[index].text):
                if tokens[index].start - start < _LONGEST_NAME:
                    inside.add(index)
                index += 1
    return inside


def _neighbour(tokens: list["_Token"], index: int) -> str:
    """The Thai word at `index`, or the edge of the run of Thai words, where there is none."""
    return tokens[index].text if 0 <= index < len(tokens) and _is_thai_word(tokens[index].text) else EDGE


class _Token(NamedTuple):
    """A token the tokenizer cut the text into, and where it stands."""

    start: int
    end: int
    text: str


def _tokens(text: str) -> list[_Token]:
    """The tokens the tokenizer cuts the text into, whitespace included."""
    tokens = []
    position = 0
    for token in word_tokenize(text, engine="newmm", keep_whitespace=True):
        start = position if text.startswith(token, position) else text.find(token, position)
        if start < 0:
            continue
        position = start + len(token)
        tokens.append(_Token(start, position, token))
    return tokens


def _in_a_title(text: str, tokens: list[_Token], index: int) -> range:
    """The tokens around `index` that join into a Thai Wikipedia title of `_SHORTEST_TITLE`
    characters or more, or none."""
    for first in range(max(0, index - _REACH), index + 1):
        for last in range(min(len(tokens) - 1, index + _REACH), index - 1, -1):
            joined = text[tokens[first].start : tokens[last].end]
            if len(joined) >= _SHORTEST_TITLE and _THAI_ONLY.fullmatch(joined) and joined in pythainlp_titles():
                return range(first, last + 1)
    return range(0)


def _written_so_on_purpose(text: str, tokens: list[_Token], index: int) -> bool:
    """Whether a token the word list lacks is:
    - the one-letter word "ณ", standing alone, as in "ณ วันที่"; inside a word it is more likely a
      misread, as in "กุณภาพ" for "คุณภาพ"
    - a letter that lists an item, such as "(ก)", or "ข." after a word the word list holds, which
      OCR read without the space between them, as in "ทั้งสิ้นข."
    - in an abbreviation, consonants before a full stop, such as "บพข." or "ผพว.", which the
      tokenizer cuts as "ผ" + "พว."; not the end of a word, as "กข" in "ระบบกข."
    """
    token = tokens[index]
    start, end = token.start, token.end
    if token.text == _NA and (start == 0 or text[start - 1].isspace()) and (end == len(text) or text[end].isspace()):
        return True
    if _CONSONANT.fullmatch(token.text) and text[:start].endswith("(") and text[end:].startswith(")"):
        return True
    if _CONSONANT.fullmatch(token.text) and text[end:].startswith(".") and index > 0 and in_word_list(tokens[index - 1].text):
        return True
    if not _CONSONANTS.fullmatch(token.text):
        return False
    while start > 0 and _CONSONANT.fullmatch(text[start - 1]):
        start -= 1
    while end < len(text) and _CONSONANT.fullmatch(text[end]):
        end += 1
    after_a_word = start > 0 and _THAI.fullmatch(text[start - 1]) is not None
    return not after_a_word and end - start <= _LONGEST_ABBREVIATION and text[end:].startswith(".")


def _with_its_syllables(tokens: list[_Token], index: int) -> Span:
    """Where an unknown token stands, with the syllables right beside it that are likely part of
    the same word: the tokenizer cuts a word it lacks into syllables of one consonant, as "ลิ" + "ก"
    + "โน" in "ลิกโนเซลลูโลสิก". Common words of one consonant, such as "ที่" and "จะ", stand
    apart."""
    start, end, _ = tokens[index]
    if index > 0 and _a_syllable_of_a_word(tokens[index - 1].text):
        start = tokens[index - 1].start
    if index + 1 < len(tokens) and _a_syllable_of_a_word(tokens[index + 1].text):
        end = tokens[index + 1].end
    return start, end


def _whole_misread(tokens: list[_Token], index: int) -> Span:
    """Where the misread word that an unknown token is a piece of stands: the longest stretch
    around it that a look-alike letter or a lost mark makes a word, as "กุ" + "ณ" + "ภาพ" makes
    "คุณภาพ". Only the token itself, when there is none. Common words stand apart, as in "ผู้อืน"."""
    first = last = index
    while first > 0 and index - first < _MOST_PIECES - 1 and _may_be_a_piece(tokens[first - 1].text):
        first -= 1
    while last + 1 < len(tokens) and last - index < _MOST_PIECES - 1 and _may_be_a_piece(tokens[last + 1].text):
        last += 1
    stretches = [
        (tokens[start].start, tokens[end].end)
        for start in range(first, index + 1)
        for end in range(index, last + 1)
        if end - start < _MOST_PIECES and words_misread_as("".join(token.text for token in tokens[start : end + 1]))
    ]
    return max(stretches, key=lambda stretch: stretch[1] - stretch[0], default=(tokens[index].start, tokens[index].end))


def _may_be_a_piece(token: str) -> bool:
    return _THAI_ONLY.fullmatch(token) is not None and token not in pythainlp_common_words()


def _covering(one: Span, other: Span) -> Span:
    """The span that covers both."""
    return min(one[0], other[0]), max(one[1], other[1])


def _a_syllable_of_a_word(token: str) -> bool:
    return (
        _THAI_ONLY.fullmatch(token) is not None
        and len(_CONSONANT.findall(token)) == 1
        and token not in pythainlp_common_words()
    )


def _is_thai_word(token: str) -> bool:
    return bool(_THAI.search(token)) and bool(token.strip(NOT_WORDS))
