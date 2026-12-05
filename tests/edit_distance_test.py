"""Tests for edit distances above 2 (sorted dictionary search)"""

import random
import unittest

from spellchecker import SpellChecker
from spellchecker._search import search, sorted_words


def damerau_levenshtein(a, b):
    """Reference unrestricted Damerau-Levenshtein distance (Lowrance-Wagner, full matrix)"""
    inf = len(a) + len(b)
    last = {}
    d = [[inf] * (len(b) + 2) for _ in range(len(a) + 2)]
    for i in range(len(a) + 1):
        d[i + 1][1] = i
    for j in range(len(b) + 1):
        d[1][j + 1] = j
    for i in range(1, len(a) + 1):
        last_col = 0
        for j in range(1, len(b) + 1):
            k, col = last.get(b[j - 1], 0), last_col
            cost = 0 if a[i - 1] == b[j - 1] else 1
            if not cost:
                last_col = j
            d[i + 1][j + 1] = min(
                d[i][j] + cost, d[i + 1][j] + 1, d[i][j + 1] + 1, d[k][col] + (i - k - 1) + 1 + (j - col - 1)
            )
        last[a[i - 1]] = i
    return d[len(a) + 1][len(b) + 1]


def make_typo(word, edits, rng):
    letters = "abcdefghijklmnopqrstuvwxyz"
    for _ in range(edits):
        i = rng.randrange(len(word))
        op = rng.choice("dist")
        if op == "d" and len(word) > 1:
            word = word[:i] + word[i + 1 :]
        elif op == "i":
            word = word[:i] + rng.choice(letters) + word[i:]
        elif op == "s":
            word = word[:i] + rng.choice(letters) + word[i + 1 :]
        elif op == "t" and i < len(word) - 1:
            word = word[:i] + word[i + 1] + word[i] + word[i + 2 :]
    return word


class TestEditDistance(unittest.TestCase):
    """Edit distances above 2"""

    @classmethod
    def setUpClass(cls):
        cls.spell = SpellChecker()
        rng = random.Random(1234)
        common = [w for w, _ in cls.spell.word_frequency.dictionary.most_common(3000) if len(w) > 3]
        cls.typos = [make_typo(rng.choice(common), rng.choice([1, 2, 3]), rng) for _ in range(120)]

    def test_distance_setter_accepts_larger_values(self):
        """distance accepts any positive integer"""
        spell = SpellChecker(distance=4)
        self.assertEqual(spell.distance, 4)
        spell.distance = 0
        self.assertEqual(spell.distance, 4)
        spell.distance = -1
        self.assertEqual(spell.distance, 4)

    def test_search_matches_generated_edits(self):
        """search finds the same known words as generating edits, at distance 1 and 2"""
        wf = self.spell.word_frequency
        for word in self.typos[:40]:
            self.assertEqual(set(wf._search(word, 1)), self.spell.known(self.spell.edit_distance_1(word)), word)
            self.assertEqual(set(wf._search(word, 2)), self.spell.known(self.spell.edit_distance_2(word)), word)

    def test_search_matches_reference_distance(self):
        """search at distance 3 equals a brute-force scan with the reference distance"""
        words = ["apple", "apply", "maple", "ample", "people", "papal", "happen", "ape", "pale", "lapel", "plea"]
        ordered = sorted_words(words + [""])  # empty strings are never matched
        self.assertEqual(ordered, sorted(words))
        for query in ["aplpe", "pepol", "elppa", "hpaenp", "x", "", "applesauce"]:
            for distance in (1, 2, 3, 4):
                expected = {
                    w: damerau_levenshtein(query, w) for w in words if damerau_levenshtein(query, w) <= distance
                }
                self.assertEqual(search(ordered, query, distance), expected, (query, distance))

    def test_candidates_unchanged_for_short_typos(self):
        """raising the distance does not change candidates found within 2 edits"""
        spell3 = SpellChecker(distance=3)
        spell3._word_frequency = self.spell.word_frequency  # share the loaded dictionary
        for word in self.typos:
            current = self.spell.candidates(word)
            if current is not None:
                self.assertEqual(spell3.candidates(word), current, word)

    def test_candidates_at_distance_three(self):
        """distance 3 finds corrections that distance 2 cannot"""
        spell3 = SpellChecker(distance=3)
        self.assertIsNone(self.spell.candidates("enviromnetall"))
        self.assertIn("environmental", spell3.candidates("enviromnetall"))
        self.assertEqual(spell3.correction("enviromnetall"), "environmental")

    def test_search_rebuilt_after_changes(self):
        """the search reflects words added or removed after it was built"""
        spell = SpellChecker(language=None, distance=3)
        spell.word_frequency.load_words(["kaleidoscope"])
        self.assertEqual(spell.candidates("kalidoscpoe"), {"kaleidoscope"})
        spell.word_frequency.add("kaleidoscopes")
        spell.word_frequency.remove("kaleidoscope")
        self.assertEqual(spell.candidates("kalidoscpoe"), {"kaleidoscopes"})
        spell.word_frequency.dictionary["kaleidoscopic"] = 1  # direct change
        self.assertEqual(spell.candidates("kalidoscpoic"), {"kaleidoscopic"})

    def test_letters_per_edit_limits_distance(self):
        """distances above 2 are limited to one edit per letters_per_edit letters, never below 2"""
        spell = SpellChecker(language=None, distance=4)
        self.assertEqual(spell.letters_per_edit, 3)
        self.assertEqual(spell.max_distance("cat"), 2)
        self.assertEqual(spell.max_distance("environment"), 3)
        self.assertEqual(spell.max_distance("enviromnetall"), 4)
        self.assertEqual(spell.max_distance("internationalization"), 4)  # capped by distance
        spell.letters_per_edit = None
        self.assertEqual(spell.max_distance("cat"), 4)
        spell.distance = 2
        spell.letters_per_edit = 10
        self.assertEqual(spell.max_distance("internationalization"), 2)  # only applies above 2

    def test_letters_per_edit_validation(self):
        """letters_per_edit must be a positive integer or None"""
        for bad in (0, -3, 2.5, "3", True):
            with self.assertRaises(ValueError):
                SpellChecker(language=None, letters_per_edit=bad)
        spell = SpellChecker(language=None, letters_per_edit=None)
        self.assertIsNone(spell.letters_per_edit)

    def test_letters_per_edit_protects_short_words(self):
        """short unknown words are not matched to unrelated words at high distances"""
        capped = SpellChecker(distance=4)
        capped._word_frequency = self.spell.word_frequency
        uncapped = SpellChecker(distance=4, letters_per_edit=None)
        uncapped._word_frequency = self.spell.word_frequency
        self.assertIsNone(capped.candidates("qzxwvk"))
        self.assertIsNotNone(uncapped.candidates("qzxwvk"))
        self.assertEqual(capped.correction("enviromnetall"), "environmental")

    def test_max_word_length(self):
        """max_word_length defaults to the longest word plus distance (at least 3) and can be set or reset"""
        spell = SpellChecker(language=None, distance=3)
        spell.word_frequency.load_words(["alpha", "beta"])
        self.assertEqual(spell.max_word_length, 8)
        spell.distance = 4
        self.assertEqual(spell.max_word_length, 9)
        spell.distance = 1
        self.assertEqual(spell.max_word_length, 8)  # never less than longest + 3
        spell.word_frequency.add("gammadelta")
        self.assertEqual(spell.max_word_length, 13)
        spell.max_word_length = 4
        self.assertEqual(spell.max_word_length, 4)
        self.assertEqual(spell.unknown(["epsilon", "eta"]), {"eta"})
        self.assertEqual(spell.correction("epsilon"), "epsilon")
        spell.max_word_length = None
        self.assertEqual(spell.max_word_length, 13)
        for bad in (0, -1, 1.5, "10", False):
            with self.assertRaises(ValueError):
                spell.max_word_length = bad

    def test_max_word_length_allows_high_distance_corrections(self):
        """words up to longest + distance can be corrected at higher distances"""
        spell = SpellChecker(language=None, distance=4, letters_per_edit=None)
        spell.word_frequency.load_words(["bob"])
        self.assertEqual(spell.correction("bobbyy"), "bob")  # 3 deletions
        self.assertEqual(spell.correction("bobbyyy"), "bob")  # 4 deletions, length = longest + distance
        self.assertEqual(spell.correction("bobbyyyy"), "bobbyyyy")  # beyond max_word_length
