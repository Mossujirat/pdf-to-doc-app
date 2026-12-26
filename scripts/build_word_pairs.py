"""Makes `src/pdf_to_doc/word_pairs.npz`, the table of Thai word pairs that uncertain text judges a
word's neighbours by (`word_pairs.py` reads it), from the counts PyThaiNLP publishes of the Thai National Corpus,
which are CC0. The table is kept in the repo, so this is run only to change it:

    uv run python scripts/build_word_pairs.py

It keeps the pairs of words PyThaiNLP's word list holds that were seen often enough, and, for each
word, how many times it was seen before any other, over all its pairs.
"""

import argparse
import hashlib
import sys
import urllib.request
from collections import Counter
from pathlib import Path

import numpy as np
from pythainlp.corpus import thai_words

from pdf_to_doc.word_pairs import EDGE, TABLE

SOURCE = "https://github.com/PyThaiNLP/pythainlp-corpus/releases/download/tnc-v2017/201705_2gram.txt"
SHA256 = "e749a603d4d2df2a012180d093313cdfdc30cdf3af3eb537f592beffd52e509a"
# Pairs seen fewer times are left out. At 5 the table is a third smaller, but codes and rare words
# such as "บร" in a patent's number begin to be marked (ticket 35).
SEEN = 3


def build(source: bytes, seen: int) -> dict[str, np.ndarray]:
    known = thai_words() | {EDGE}
    pairs: dict[tuple[str, str], int] = {}
    before: Counter[str] = Counter()
    for line in source.decode("utf-8-sig").splitlines():
        fields = line.split("\t")
        if len(fields) < 3:
            continue
        first, second, times = fields[0], fields[1], int(fields[-1])
        before[first] += times
        if times >= seen and first in known and second in known:
            pairs[first, second] = times
    words = sorted({word for pair in pairs for word in pair})
    number = {word: index for index, word in enumerate(words)}
    keys = np.array([number[first] * len(words) + number[second] for first, second in pairs], dtype=np.uint64)
    order = np.argsort(keys)
    if len(words) ** 2 > np.iinfo(np.uint32).max:
        raise ValueError("too many words for a pair to fit 32 bits")
    return {
        "words": np.frombuffer("\n".join(words).encode("utf-8"), dtype=np.uint8),
        # Each pair less the one before it: small numbers, which compress well.
        "steps": np.diff(keys[order], prepend=np.uint64(0)).astype(np.uint32),
        "times": np.array(list(pairs.values()), dtype=np.uint32)[order],
        "before": np.array([before[word] for word in words], dtype=np.uint32),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, help="the counts, if already downloaded")
    parser.add_argument("--seen", type=int, default=SEEN)
    parser.add_argument("--out", type=Path, default=TABLE)
    options = parser.parse_args()
    if options.source:
        source = options.source.read_bytes()
    else:
        with urllib.request.urlopen(SOURCE, timeout=60) as response:
            source = response.read()
    if hashlib.sha256(source).hexdigest() != SHA256:
        raise RuntimeError("the counts do not match their pinned hash")
    np.savez_compressed(options.out, **build(source, options.seen))  # type: ignore[arg-type]
    print(f"{options.out}: {options.out.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
