from collections import Counter
import random
from statistics import median, fmean, pstdev
import unittest
from reading import (inspect_text, word_frequency, first_words,
                     sentence_lengths, distribution, COMMON)


def scan(text):
    return inspect_text(text.encode("utf8"))


class ReaderTests(unittest.TestCase):
    def test_brief(self):
        self.assertEqual(len(COMMON), 127)
        self.assertEqual(scan(" ".join(COMMON))["terms"], [])

    def test_wrappers(self):
        f = "stories/lantern.txt"
        self.assertEqual(word_frequency(f)[:2], [("fox", 3), ("moth", 3)])
        self.assertEqual(first_words(f)[0], ("fox", 3))
        self.assertEqual(sentence_lengths(f)["median"], 7)

    def test_even_and_odd(self):
        rng = random.Random(78)
        for n in range(1, 110):
            seq = [rng.randint(1, 191) for _ in range(n)]
            summary = distribution(Counter(seq))
            for f, key in [(median, "median"), (fmean, "mean"), (pstdev, "sd")]:
                self.assertAlmostEqual(summary[key], f(seq))

    def test_dialogue(self):
        r = scan('“Did she?” Yes! Dr. Bee waits… All quiet')
        self.assertEqual(r["rhythm"]["beats"], [2, 1, 3, 2])
        self.assertIn(("did", 1), r["openings"])
        self.assertNotIn(("did", 1), r["terms"])

    def test_number_and_blank_lines(self):
        r = scan("Tea costs 2.50 today.\r\n\r\nHalf-full cup\nof tea\n\nCold.")
        self.assertEqual(r["rhythm"]["beats"], [4, 4, 1])

    def test_unicode(self):
        self.assertEqual(scan("\ufeffNÉE ne\u0301e Go’s GO'S.")["terms"],
                         [("go's", 2), ("née", 2)])

    def test_limits_and_ties(self):
        r = scan(" ".join(f"Seed{k:02d}." for k in reversed(range(90))))
        self.assertEqual(len(r["openings"]), 30)
        self.assertEqual(len(r["terms"]), 50)
        self.assertEqual(r["terms"][-1], ("seed49", 1))
        self.assertEqual(len(r["rhythm"]["beats"]), 64)
        self.assertEqual(r["sentences"], 90)

    def test_empty(self):
        for s in ["", "?!...", "___ _", "😉"]:
            self.assertIsNone(scan(s)["rhythm"]["mean"])

    def test_excessive_word(self):
        with self.assertRaises(ValueError):
            scan("a"*97)
