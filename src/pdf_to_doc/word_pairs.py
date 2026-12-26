"""How often Thai words stand side by side, counted in the Thai National Corpus: what tells a word
that fits the words around it from one that does not. `scripts/build_word_pairs.py` makes the table."""

import math
from collections.abc import Sequence
from functools import cache
from pathlib import Path
from typing import NamedTuple

import numpy as np
import numpy.typing as npt
from pythainlp.corpus import tnc

TABLE = Path(__file__).with_name("word_pairs.npz")
# Stands for the start or the end of a run of Thai words, as the corpus's counts write it.
EDGE = "<s/>"
# How much of a word's likelihood comes from the word before it; the rest comes from how common it is.
_FROM_THE_PAIR = 0.7


class _Pairs(NamedTuple):
    numbers: dict[str, int]  # each word's number
    keys: npt.NDArray[np.uint32]  # each pair, as the first word's number * how many words + the second's, in order
    times: npt.NDArray[np.uint32]  # how many times each pair was seen
    before: npt.NDArray[np.uint32]  # how many times each word was seen before any other


@cache
def _pairs() -> _Pairs:
    with np.load(TABLE) as table:
        words = table["words"].tobytes().decode("utf-8").split("\n")
        return _Pairs(
            {word: number for number, word in enumerate(words)},
            np.cumsum(table["steps"], dtype=np.uint32),
            table["times"],
            table["before"],
        )


@cache
def _times_seen() -> tuple[dict[str, int], int]:
    """How many times each word was seen in the corpus, and all of them together."""
    seen = dict(tnc.word_freqs())
    return seen, sum(seen.values())


def times_seen(word: str) -> int:
    return _times_seen()[0].get(word, 0)


def likelihood(words: Sequence[str]) -> float:
    """How likely the words are to follow one another, as a natural logarithm: only the difference
    between two readings of the same place means anything."""
    return sum(_after(first, second) for first, second in zip(words, words[1:]))


def _after(first: str, second: str) -> float:
    alone = (times_seen(second) + 0.5) / _times_seen()[1]
    return math.log(_FROM_THE_PAIR * _share_of_pairs(first, second) + (1 - _FROM_THE_PAIR) * alone)


def _share_of_pairs(first: str, second: str) -> float:
    """Of the times the first word was seen before another, how many it was before the second."""
    numbers, keys, times, before = _pairs()
    if first not in numbers or second not in numbers or not before[numbers[first]]:
        return 0.0
    key = np.uint32(numbers[first] * len(numbers) + numbers[second])
    place = int(np.searchsorted(keys, key))
    if place == len(keys) or keys[place] != key:
        return 0.0
    return int(times[place]) / int(before[numbers[first]])
