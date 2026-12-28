"""Sentence rhythm for short fiction. No story text is kept in a profile."""
import heapq
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path

# COMM034 coursework (2026), Figure 1. These words still count as openers.
COMMON = set("""
i me my myself we our ours ourselves you your yours yourself yourselves
he him his himself she her hers herself it its itself they them their
theirs themselves what which who whom this that these those am is are
was were be been being have has had having do does did doing a an the
and but if or because as until while of at by for with about against
between into through during before after above below to from up down in
out on off over under again further then once here there when where why how
all any both each few more most other some such no nor not only own
same so than too very s t can will just don should now
""".split())
# Number, word, then boundary. A decimal point belongs to its number.
SCAN = re.compile(r"\d+(?:[.,]\d+)+|[^\W_]+(?:[-'][^\W_]+)*|"
                  r"""[.!?…]+(?=["'”»)\]]*(?:\s|$))|\n[ \t]*\n""")
TITLES = {"mrs", "ms", "mr", "prof", "dr", "sr", "jr"}


def leaders(counter, n):
    return heapq.nsmallest(n, counter.items(), key=lambda kv: (-kv[1], kv[0]))


def distribution(hist):
    count = sum(hist.values())
    if not count:
        return {"mean": None, "median": None, "sd": None}
    total = sum(k * v for k, v in hist.items())
    squares = sum(k * k * v for k, v in hist.items())
    # Locate both central positions by their zero-based rank.
    ranks = [(count - 1) // 2, count // 2]
    middle = seen = 0
    for length in sorted(hist):
        end = seen + hist[length]
        middle += length * sum(seen <= r < end for r in ranks)
        seen = end
    return {"mean": total / count, "median": middle / 2,
            "sd": math.sqrt(count * squares - total * total) / count}


def inspect_text(raw):
    s = unicodedata.normalize("NFC", raw.decode("utf-8-sig")).casefold()
    s = s.replace("’", "'").replace("\r\n", "\n").replace("\r", "\n")
    words, starts, hist = Counter(), Counter(), Counter()
    beats, previous, length, longest = [], "", 0, (0, 0)
    number = 0
    for match in SCAN.finditer(s + "\n\n"):
        part = match.group()
        if part[0].isalnum():
            if len(part) > 96:
                raise ValueError("Please split words longer than 96 characters.")
            if not length:
                starts[part] += 1
            if part not in COMMON:
                words[part] += 1
            previous = part
            length += 1
        elif length and not (part == "." and previous in TITLES):
            number += 1
            hist[length] += 1
            if length > longest[1]:
                longest = number, length
            if len(beats) < 64:
                beats.append(length)
            length = 0
    return dict(words=sum(k*v for k, v in hist.items()), sentences=number,
                terms=leaders(words, 50), openings=leaders(starts, 30),
                rhythm=dict(**distribution(hist), beats=beats, longest=longest,
                            histogram=sorted(hist.items())))


def word_frequency(path):
    return inspect_text(Path(path).read_bytes())["terms"]


def first_words(path):
    return inspect_text(Path(path).read_bytes())["openings"]


def sentence_lengths(path):
    rhythm = inspect_text(Path(path).read_bytes())["rhythm"]
    return {k: rhythm[k] for k in ("mean", "median", "sd")}
