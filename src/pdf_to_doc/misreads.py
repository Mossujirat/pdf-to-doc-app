"""Misread shapes: words and numbers whose shape shows a typical OCR misread, though the engine
read them with confidence, such as letters among a number's digits, an amount whose commas do not
part it in threes or that differs from its own words, or a date that cannot be. English words and
numbers are not looked up in a word list, since a contract's names, codes and abbreviations would
fill it with false alarms."""

import re
from decimal import Decimal, InvalidOperation

from pythainlp.util import thaiword_to_num

from pdf_to_doc.model import Span
from pdf_to_doc.thai import DIGIT, DIGITS, THAI_DIGIT, THAI_LETTER
from pdf_to_doc.words import NOT_WORDS

# Letters OCR reads in place of a digit, and the digit each stands for. o, O, l and I count
# anywhere in a number; S, B and Z only between two digits, so that codes such as "S1" pass.
_LOOK_ALIKE_DIGITS = {"o": "0", "O": "0", "l": "1", "I": "1"}
_LOOK_ALIKE_BETWEEN_DIGITS = {"S": "5", "B": "8", "Z": "2"}
_LOOK_ALIKE_LETTERS = "".join(_LOOK_ALIKE_DIGITS | _LOOK_ALIKE_BETWEEN_DIGITS)
_NUMBER_CHARACTER = rf"(?:{DIGIT}|[{_LOOK_ALIKE_LETTERS}])"
# Digits and the letters above, with the separators between them, as a whole: a match never stops
# short of the end of a longer word or code, such as "1O1A".
_NUMBER_LIKE = re.compile(
    rf"(?<![A-Za-z]|{DIGIT})(?>{_NUMBER_CHARACTER}+(?:[.,]{_NUMBER_CHARACTER}+)*)%?(?![A-Za-z]|{DIGIT})"
)
# Look-alike letters before a separator lead a clause's number, as the Roman numerals of "I.2" do.
_ROMAN_NUMERAL_BEFORE_A_NUMBER = re.compile(rf"[{_LOOK_ALIKE_LETTERS}]+[.,]")
_NUMBER = re.compile(rf"{DIGITS}(?:[.,]{DIGITS})*")
_LATIN_WORD = re.compile(r"[A-Za-z]+")
# Small letters shaped like their capitals, and l, which OCR reads in place of I.
_LOOK_ALIKE_SMALL = frozenset("cosuvwxzkpl")
_O_FOR_OF = re.compile(r"(?<=[A-Z])o(?=[A-Z])")
# Runs of Latin letters, and of Thai letters, marks and digits.
_SCRIPT_RUN = re.compile(rf"[A-Za-z]+|(?:{THAI_LETTER}|{THAI_DIGIT})+")
# Thai consonants the Thai recogniser reads in place of Latin letters: ร for s, ท and ก for n, น for
# u, อ for o, ล for a, ฐ and ย for g, พ for w. Two or three of them joined to a Latin word are its own
# letters misread, as in "Verรอน" or "E-ทล". Thai words joined to one on purpose, such as "ของABC" or
# "ไม้MDF", nearly always hold another letter. The search starts only where a word does: from each letter
# of a very long run, it would take seconds.
_LATIN_READ_AS_THAI = "[รทกนอลฐยพ]{2,3}"
_LATIN_WORD_PART_THAI = re.compile(
    rf"(?<![A-Za-z])[A-Za-z]+-?{_LATIN_READ_AS_THAI}(?!{THAI_LETTER}|{THAI_DIGIT})[A-Za-z]*"
    rf"|(?<!{THAI_LETTER})(?<!{THAI_DIGIT}){_LATIN_READ_AS_THAI}-?[A-Za-z]+"
)
# Each month's names, full in Thai and English, and abbreviated in Thai, with the most days it has.
_MONTHS = (
    ("มกราคม", "January", "ม.ค.", 31),
    ("กุมภาพันธ์", "February", "ก.พ.", 29),
    ("มีนาคม", "March", "มี.ค.", 31),
    ("เมษายน", "April", "เม.ย.", 30),
    ("พฤษภาคม", "May", "พ.ค.", 31),
    ("มิถุนายน", "June", "มิ.ย.", 30),
    ("กรกฎาคม", "July", "ก.ค.", 31),
    ("สิงหาคม", "August", "ส.ค.", 31),
    ("กันยายน", "September", "ก.ย.", 30),
    ("ตุลาคม", "October", "ต.ค.", 31),
    ("พฤศจิกายน", "November", "พ.ย.", 30),
    ("ธันวาคม", "December", "ธ.ค.", 31),
)
_DAYS_IN = {name: days for *names, days in _MONTHS for name in names}
_MONTH = "|".join(name for thai, english, _, _ in _MONTHS for name in (thai, english))
_SHORT_MONTH = "|".join(re.escape(short) for _, _, short, _ in _MONTHS)
_ERA = r"(?:พ\.\s?ศ\.|ค\.\s?ศ\.|ปีงบประมาณ)"
# A day and its month. A budget sheet sets amounts after full months, so a month counts as part of
# a date only after a day. Abbreviated months also name agencies, as in "หนังสือที่ 45 ก.พ." or
# "ก.พ.ร.", so one counts only with a year after it.
_DAY_AND_MONTH_PATTERN = (
    rf"(?<!{DIGIT})(?<![.,])(?P<day>{DIGIT}{{1,2}})\s*(?:เดือน\s*)?"
    rf"(?P<month>(?:{_MONTH})(?![A-Za-z])|(?:{_SHORT_MONTH})(?=\s*(?:{_ERA}\s*)?{DIGIT}))"
)
_DAY_AND_MONTH = re.compile(_DAY_AND_MONTH_PATTERN)
# A year: after an era, or a day and its month, or "March 15,".
_YEAR = re.compile(
    rf"(?:(?:{_ERA}|{_DAY_AND_MONTH_PATTERN})\s*(?:{_ERA}\s*)?|(?:{_MONTH})\s+{DIGIT}{{1,2}},\s*)"
    rf"(?P<year>{DIGITS})(?!{DIGIT}|[.,]{DIGIT})"
)

# The year in a document's number, as in "ที่ ๗๓/๒๕๕๑", a digit short or over: one that still starts as
# a Buddhist year does. Numbers of the same shape are left: a house's, as in "เลขที่ 99/256" or before
# "หมู่ 5", and a ministry's letter's, as in "ที่ ศธ 0512/256", whose second number counts its letters.
_DOCUMENT_YEAR = re.compile(
    rf"(?:(?<!{THAI_LETTER})ที่|(?:สัญญา|หนังสือ|คำสั่ง|ประกาศ)(?:เลข)?ที่|ฉบับที่)\s*{DIGIT}{{1,4}}/"
    rf"(?P<year>[2๒][5๕](?:{DIGIT}|{DIGIT}{{3,}}))(?!{DIGIT}|/|\s*(?:หมู่|ม\.|ซอย|ซ\.|ถนน|ถ\.|แขวง|ตำบล|ต\.))"
)
_NUMBER_WORDS = r"(?:(?:ศูนย์|หนึ่ง|เอ็ด|สอง|ยี่|สาม|สี่|ห้า|หก|เจ็ด|แปด|เก้า|สิบ|ร้อย|พัน|หมื่น|แสน|ล้าน)\s*)+"
# An amount in baht in digits, then in words in parentheses, as contracts write it twice. The digits start
# where the number does, for speed as above, and not after a comma and a space, as in "235, 400.00", which
# is one number with a space read into it.
_AMOUNT_TWICE = re.compile(
    rf"(?<!{DIGIT})(?<!{DIGIT}[.,])(?<!{DIGIT},\s)(?P<digits>{DIGITS}(?:[.,]{DIGITS})*)[.\-\s]*บาท\s*(?:ถ้วน\s*)?\(\s*(?:จำนวน)?(?:เงิน)?(?:เป็น)?(?:ตัวอักษร)?\s*"
    rf"(?P<words>(?P<baht>{_NUMBER_WORDS})บาท(?:\s*(?P<satang>{_NUMBER_WORDS})สตางค์)?)"
)


def misread_spans(text: str) -> tuple[Span, ...]:
    """Where the text's words and numbers are shaped like a misread, in order."""
    numbers = [match.span() for match in _NUMBER_LIKE.finditer(text) if _letters_in_a_number(match.group())]
    numbers += [
        match.span()
        for match in _NUMBER.finditer(text)
        if _thai_and_arabic_digits(match.group()) or _commas_out_of_place(match.group())
    ]
    numbers += [match.span("year") for match in _YEAR.finditer(text) if _year_lost_or_gained_a_digit(match["year"])]
    numbers += [match.span("day") for match in _DAY_AND_MONTH.finditer(text) if _day_the_month_lacks(match)]
    numbers += [match.span("year") for match in _DOCUMENT_YEAR.finditer(text)]
    numbers += [
        match.span(part)
        for match in _AMOUNT_TWICE.finditer(text)
        if _digits_and_words_differ(match)
        for part in ("digits", "words")
    ]
    words = [
        match.span()
        for match in _LATIN_WORD.finditer(text)
        if _l_read_for_i(match.group()) or _small_letter_among_capitals(match.group())
    ]
    words += [match.span() for match in _LATIN_WORD_PART_THAI.finditer(text)]
    return tuple(sorted(numbers + words + _thai_letters_in_latin_words(text)))


def _thai_letters_in_latin_words(text: str) -> list[Span]:
    """Latin words that hold a single Thai letter or digit, or are joined to one, such as "Teamร":
    the Thai recogniser reads s as ร, n as ท, u as น and o as Thai zero. Thai text joined to a
    Latin word on purpose, such as "บริษัทABC", is longer than one letter; `_LATIN_WORD_PART_THAI`
    finds the misreads of two or three."""
    runs = list(_SCRIPT_RUN.finditer(text))
    spans = []
    for before, run, after in zip([None, *runs], runs, [*runs[1:], None]):
        if run.group().isascii() or len(run.group()) != 1 or run.group() in NOT_WORDS:
            continue
        latin_before = before if before and before.end() == run.start() and before.group().isascii() else None
        latin_after = after if after and after.start() == run.end() and after.group().isascii() else None
        if latin_before or latin_after:
            spans.append(((latin_before or run).start(), (latin_after or run).end()))
    return spans


def _letters_in_a_number(candidate: str) -> bool:
    """Whether the candidate holds a digit, and becomes a number when its look-alike letters are read as digits."""
    if not re.search(DIGIT, candidate) or _ROMAN_NUMERAL_BEFORE_A_NUMBER.match(candidate):
        return False
    read = "".join(
        _LOOK_ALIKE_DIGITS.get(character)
        or (
            _LOOK_ALIKE_BETWEEN_DIGITS.get(character)
            if 0 < index < len(candidate) - 1 and candidate[index - 1].isdigit() and candidate[index + 1].isdigit()
            else None
        )
        or character
        for index, character in enumerate(candidate)
    )
    return read != candidate and _NUMBER.fullmatch(read.removesuffix("%")) is not None


def _thai_and_arabic_digits(number: str) -> bool:
    """Whether a number is written in both Thai and Arabic digits, as when one digit was misread."""
    return len({digit.isascii() for digit in number if digit.isdigit()}) == 2


def _commas_out_of_place(number: str) -> bool:
    """Whether an amount's commas do not part its digits in threes, as when a digit was lost or
    gained: "1,2345.00" or "12,50.00". A group of four digits or more after a comma is never
    right; one of one or two is wrong only in an amount, with decimals or another group of three,
    since "1,2" may list two clauses."""
    whole, point, decimals = number.partition(".")
    if "," not in whole or "." in decimals:
        return False
    first, *later = whole.split(",")
    if any(len(group) > 3 for group in later):
        return True
    amount = bool(point) or any(len(group) == 3 for group in later)
    return amount and (len(first) > 3 or any(len(group) != 3 for group in later))


def _year_lost_or_gained_a_digit(year: str) -> bool:
    """Whether a date's year has three digits, or five or more. Two may stand for a Buddhist
    year, as in "31 ธ.ค. 67"."""
    return len(year) == 3 or len(year) > 4


def _day_the_month_lacks(date: re.Match[str]) -> bool:
    """Whether a date's day is 0, or more days than its month has, such as "39 พฤษภาคม"."""
    return not 1 <= int(date["day"]) <= _DAYS_IN[date["month"]]


def _digits_and_words_differ(amount: re.Match[str]) -> bool:
    """Whether an amount written twice is two amounts: OCR misread one, or the page itself disagrees."""
    try:
        digits = Decimal(amount["digits"].replace(",", ""))
        words = Decimal(_number_in_words(amount["baht"])) + Decimal(_number_in_words(amount["satang"] or "ศูนย์")) / 100
    except (InvalidOperation, ValueError):
        return False
    return digits != words


def _number_in_words(words: str) -> int:
    return thaiword_to_num(re.sub(r"\s", "", words))


def _l_read_for_i(word: str) -> bool:
    """Whether a word spelt only with l and I holds an l, such as "l" or "Il" for the Roman
    numerals I and II. "Ill" is the only English word spelt so."""
    return "l" in word and set(word) <= {"l", "I"} and word != "Ill"


def _small_letter_among_capitals(word: str) -> bool:
    """Whether a word in capitals holds small letters, each shaped like its capital, such as "BKk".
    A plural s ("PDFs"), hertz ("MHz") and an o between capitals that stands for "of" ("ToR",
    "MoU") are written small on purpose."""
    word = _O_FOR_OF.sub("", word)
    if word.endswith("Hz"):
        word = word[:-2]
    elif word.endswith("s") and word[:-1].isupper():
        word = word[:-1]
    small = {letter for letter in word if letter.islower()}
    return sum(letter.isupper() for letter in word) >= 2 and bool(small) and small <= _LOOK_ALIKE_SMALL
