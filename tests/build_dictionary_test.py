"""Tests for scripts/build_dictionary.py."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, SCRIPTS)

import audit_dictionary  # noqa: E402
import build_dictionary  # noqa: E402  (scripts/ is not a package)
import extract_french_elisions  # noqa: E402
import extract_french_ligatures  # noqa: E402
import extract_hunspell_words  # noqa: E402


class TestBuildDictionary(unittest.TestCase):
    """Test the dictionary build script."""

    def test_export_writes_utf8(self):
        """The exported dictionary is UTF-8 on any platform, not the locale's default encoding."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output = os.path.join(tmpdir, "words.json")
            # -X warn_default_encoding reports every open() without an encoding, so a write that
            # depends on the platform (e.g. cp1252 on Windows) fails here on any platform
            code = (
                "import sys; sys.path.insert(0, sys.argv[1]); import build_dictionary; "
                "build_dictionary.export_word_frequency(sys.argv[2], "
                "{'naïve': 2, 'andereño': 1, 'bad\\ufffd': 1, 'am\\x8elie': 1, 'می\\u200cزیدن': 1})"
            )
            strict = ["-X", "warn_default_encoding", "-W", "error::EncodingWarning"]
            result = subprocess.run(
                [sys.executable, *strict, "-c", code, SCRIPTS, output],
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            with open(output, encoding="utf-8") as fobj:
                words = json.load(fobj)
        # words damaged by a bad decode upstream (U+FFFD, control characters) are left out; Persian's
        # zero-width non-joiner (U+200C) is part of the spelling and is kept
        self.assertEqual(words, {"naïve": 2, "andereño": 1, "می\u200cزیدن": 1})

    def test_include_exclude_strips_surrounding_punctuation(self):
        """Words in include / exclude lists lose surrounding punctuation; apostrophes stay ASCII."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "it_include.txt")
            with open(path, "w", encoding="utf-8") as fobj:
                fobj.write("# comment\nStati Uniti d'America (Stati Uniti, USA)\nCôte d’Ivoire\nseme-alabak a.u.b.\n")
            words = list(build_dictionary.load_include_exclude(path))
        self.assertEqual(
            words,
            ["stati", "uniti", "d'america", "stati", "uniti", "usa", "côte", "d'ivoire", "seme-alabak", "a.u.b."],
        )

    def test_reference_words_skip_phrases(self):
        """Reference word list entries with whitespace can never match a word, so they are left out."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "dutch.txt")
            with open(path, "w", encoding="utf-8") as fobj:
                fobj.write("zo'n\n's avonds\na capella\na.u.b.\n's-gravenhage\n")
            words = build_dictionary.load_reference_words(path, set("abcdefghijklmnopqrstuvwxyz'"))
        self.assertEqual(words, ["zo'n", "a.u.b.", "'s-gravenhage"])

    def test_french_keeps_elided_words(self):
        """French elided words in the elision list keep their counts; bare elided prefixes are left out."""
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = {}
            for name, text in (
                ("exclude", ""),
                ("include", ""),
                ("reference", "l'\nj'\nécole\nest\naujourd'hui\n"),
                ("elisions", "# comment\nl'école\n"),
                ("ligatures", ""),
            ):
                paths[name] = os.path.join(tmpdir, f"{name}.txt")
                with open(paths[name], "w", encoding="utf-8") as fobj:
                    fobj.write(text)
            counts = {"l'école": 3, "aujourd'hui": 900, "est": 200, "l'xyz": 100, "j'était": 80}
            words = build_dictionary.clean_french(
                counts, paths["exclude"], paths["include"], paths["reference"], paths["elisions"], paths["ligatures"]
            )
        # an elided word in the list keeps its count, even below the minimum frequency; "aujourd'hui" is a
        # reference word and keeps its count too; other words with an apostrophe and bare prefixes are dropped
        expected = {"l'école": 3, "aujourd'hui": 900, "est": 200, "école": build_dictionary.MINIMUM_FREQUENCY}
        self.assertEqual(words, expected)

    def test_french_reference_words(self):
        """French reference words: hyphenated words keep their counts, forms no tokenizer produces are left out,
        and the exclude list also removes reference words."""
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = {}
            for name, text in (
                ("exclude", "man's\n"),
                ("include", ""),
                ("reference", "peut-être\ndemi-\nav.\nl'\nman's\nheure\n"),
                ("elisions", ""),
                ("ligatures", ""),
            ):
                paths[name] = os.path.join(tmpdir, f"{name}.txt")
                with open(paths[name], "w", encoding="utf-8") as fobj:
                    fobj.write(text)
            counts = {"peut-être": 500, "heure": 400}
            words = build_dictionary.clean_french(
                counts, paths["exclude"], paths["include"], paths["reference"], paths["elisions"], paths["ligatures"]
            )
        self.assertEqual(words, {"peut-être": 500, "heure": 400})

    def test_french_keeps_ligatures(self):
        """French words spelled with "œ" in the ligature list are kept, with at least the minimum frequency."""
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = {}
            for name, text in (
                ("exclude", ""),
                ("include", ""),
                ("reference", "coeur\nnoeud\nmoelle\n"),
                ("elisions", ""),
                ("ligatures", "# comment\ncœur\nnœud\n"),
            ):
                paths[name] = os.path.join(tmpdir, f"{name}.txt")
                with open(paths[name], "w", encoding="utf-8") as fobj:
                    fobj.write(text)
            counts = {"cœur": 900, "coeur": 800, "nœud": 3, "mœlle": 60}
            words = build_dictionary.clean_french(
                counts, paths["exclude"], paths["include"], paths["reference"], paths["elisions"], paths["ligatures"]
            )
        minimum = build_dictionary.MINIMUM_FREQUENCY
        self.assertEqual(words, {"cœur": 900, "coeur": 800, "nœud": minimum, "noeud": minimum, "moelle": minimum})

    def test_french_ligature_candidates(self):
        """A ligature candidate is a corpus word with "œ" whose "oe" spelling is a kept word."""
        counts = {"cœur": 9, "l'œil": 5, "mœlle": 4, "œuf": 3, "coeur": 8}
        kept = {"coeur", "l'oeil", "moelle"}
        self.assertEqual(extract_french_ligatures.candidate_ligatures(counts, kept), {"cœur", "l'œil", "mœlle"})

    def test_french_elision_candidates(self):
        """An elided word is a reference prefix and a reference word that starts with a vowel or an h."""
        reference = {"l'", "j'", "qu'", "école", "des", "homme", "aujourd'hui"}
        counts = {"l'école": 9, "l'homme": 5, "j'des": 4, "l'ecole": 3, "qu'": 2, "aujourd'hui": 7, "c'est": 8}
        self.assertEqual(extract_french_elisions.candidate_elisions(counts, reference), {"l'école", "l'homme"})

    def test_spanish_keeps_accepted_words(self):
        """Spanish corpus words in the accepted list are kept with their counts, like reference words."""
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = {}
            for name, text in (
                ("exclude", ""),
                ("include", ""),
                ("reference", "tener\n"),
                ("accepted", "# comment\ntiene\n"),
            ):
                paths[name] = os.path.join(tmpdir, f"{name}.txt")
                with open(paths[name], "w", encoding="utf-8") as fobj:
                    fobj.write(text)
            counts = {"tiene": 500, "tener": 400, "tienne": 60}
            words = build_dictionary.clean_spanish(
                counts, paths["exclude"], paths["include"], paths["reference"], paths["accepted"]
            )
        self.assertEqual(words, {"tiene": 500, "tener": 400})

    def test_spanish_pronoun_spelling(self):
        """A verb form with attached pronouns carries an accent when two or more syllables follow the stress."""
        cases = {
            ("permita", "permitame"): "permítame",
            ("vamos", "vamonos"): "vámonos",
            ("lleva", "llevatelo"): "llévatelo",
            ("pon", "ponme"): "ponme",
            ("recordar", "recordarle"): "recordarle",
            ("sienta", "sientate"): "siéntate",
        }
        for (base, word), expected in cases.items():
            with self.subTest(word=word):
                self.assertEqual(extract_hunspell_words.pronoun_spelling(base, word), expected)
        self.assertIsNone(extract_hunspell_words.pronoun_spelling("reír", "reirse"))  # a hiatus is left to Hunspell

    def test_spanish_rule_bases(self):
        """The bases a word can come from: a verb form without its pronouns, or a word without its diminutive."""
        self.assertIn("permita", extract_hunspell_words.pronoun_bases("permítame"))
        self.assertIn("vamos", extract_hunspell_words.pronoun_bases("vámonos"))
        self.assertNotIn("car", extract_hunspell_words.pronoun_bases("carlos"))  # not a verb form
        for word, base in (("amiguito", "amigo"), ("pobrecito", "pobre"), ("gatitos", "gatos"), ("lucecita", "luz")):
            with self.subTest(word=word):
                self.assertIn(base, extract_hunspell_words.diminutive_bases(word))

    def test_spanish_accepted_through_rules(self):
        """A word Hunspell rejects is kept when its base is a word and its accents are right, unless another
        accenting of it is a word."""
        valid = {"permita", "amigo", "vamos", "ex", "exo", "car"}
        words = {"permítame", "permitame", "amiguito", "vámonos", "vamonos", "exito", "carlos"}
        with mock.patch.object(extract_hunspell_words, "hunspell_accepts", lambda words, _: set(words) & valid):
            found = extract_hunspell_words.accepted_through_rules(words, {"éxito"}, ["es_ES"])
        self.assertEqual(found, {"permítame", "amiguito", "vámonos"})

    def test_italian_keeps_accepted_words(self):
        """Italian corpus words in the accepted list are kept with their counts, like reference words."""
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = {}
            for name, text in (
                ("exclude", "of\n"),
                ("include", ""),
                ("reference", "polizia\nof\n"),
                ("accepted", "poliziotto\n"),
            ):
                paths[name] = os.path.join(tmpdir, f"{name}.txt")
                with open(paths[name], "w", encoding="utf-8") as fobj:
                    fobj.write(text)
            counts = {"poliziotto": 900, "polizia": 800, "poliziottto": 60, "of": 500}
            words = build_dictionary.clean_italian(
                counts, paths["exclude"], paths["include"], paths["reference"], paths["accepted"]
            )
        self.assertEqual(words, {"poliziotto": 900, "polizia": 800})

    def test_dutch_words(self):
        """Dutch keeps words with diacritics and contractions with their counts, and removes misspellings, even
        reference words."""
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = {}
            for name, text in (
                ("exclude", ""),
                ("include", ""),
                ("reference", "één\npatiënt\nverassing\nverrassing\n"),
                ("accepted", "m'n\nfeite\n"),
                ("misspelled", "# comment\nverassing\n"),
            ):
                paths[name] = os.path.join(tmpdir, f"{name}.txt")
                with open(paths[name], "w", encoding="utf-8") as fobj:
                    fobj.write(text)
            counts = {
                "één": 900,
                "patiënt": 800,
                "m'n": 700,
                "feite": 600,
                "verassing": 500,
                "verrassing": 400,
                "vóór": 300,
            }
            words = build_dictionary.clean_dutch(
                counts, *(paths[name] for name in ("exclude", "include", "reference", "accepted", "misspelled"))
            )
        expected = {"één": 900, "patiënt": 800, "m'n": 700, "feite": 600, "verrassing": 400}
        self.assertEqual(words, expected)

    def test_dutch_emphasis(self):
        """Dutch words with accents only for emphasis are left out; reference words with accents are kept."""
        words = {"vóór", "zó", "één", "hemelsnaam", "m'n"}
        kept = extract_hunspell_words.without_emphasis(words, {"één"})
        self.assertEqual(kept, {"één", "hemelsnaam", "m'n"})

    def test_russian_keeps_prepositions(self):
        """Russian words without a vowel are removed, except prepositions and particles such as "в"."""
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = {name: os.path.join(tmpdir, f"{name}.txt") for name in ("exclude", "include")}
            for path in paths.values():
                open(path, "w", encoding="utf-8").close()
            counts = {"в": 900, "с": 800, "к": 700, "дом": 600, "днк": 500, "ч": 400}
            words = build_dictionary.clean_russian(counts, paths["exclude"], paths["include"])
        self.assertEqual(words, {"в": 900, "с": 800, "к": 700, "дом": 600})

    def test_audit(self):
        """The audit lists the dictionary words that are rejected and the frequent corpus words that are missing."""
        dictionary = {"casa": 900, "cassa": 800, "xyz": 700}
        corpus = {"casa": 9000, "case": 800, "qwe": 700, "rare": 10}
        valid = {"casa", "cassa", "case", "rare"}
        rejected, missing = audit_dictionary.audit(dictionary, corpus, lambda words: set(words) & valid)
        self.assertEqual((rejected, missing), (["xyz"], ["case"]))

    def test_exclude_removes_reference_words(self):
        """The exclude list also removes words that are in the reference word list."""
        for clean in (
            build_dictionary.clean_english,
            build_dictionary.clean_spanish,
            build_dictionary.clean_italian,
            build_dictionary.clean_german,
            build_dictionary.clean_portuguese,
        ):
            with self.subTest(clean=clean.__name__), tempfile.TemporaryDirectory() as tmpdir:
                paths = {}
                for name, text in (("exclude", "mesa\n"), ("include", ""), ("reference", "casa\nmesa\n")):
                    paths[name] = os.path.join(tmpdir, f"{name}.txt")
                    with open(paths[name], "w", encoding="utf-8") as fobj:
                        fobj.write(text)
                words = clean({"casa": 500}, paths["exclude"], paths["include"], paths["reference"])
                self.assertEqual(words, {"casa": 500})

    def test_include_words_keep_corpus_counts(self):
        """Include list words get their corpus counts when the corpus has a higher one."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "it_include.txt")
            with open(path, "w", encoding="utf-8") as fobj:
                fobj.write("# comment\npo\nbe\nnuova\n")
            words = {"po": 50, "be": 50, "nuova": 50, "casa": 900}
            build_dictionary.use_corpus_counts(words, {"po": 690607, "be": 22, "casa": 1000}, path)
        # po gets its corpus count; be keeps the higher count; nuova is not in the corpus; casa is not included
        self.assertEqual(words, {"po": 690607, "be": 50, "nuova": 50, "casa": 900})

    def test_dutch_skips_possessives(self):
        """Dutch forms the tokenizer never produces ("alex'", "a.u.b.", "'s-gravenhage") are left out."""
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = {}
            for name, text in (
                ("exclude", ""),
                ("include", ""),
                ("reference", "alex\nalex'\nzo'n\nfiets\na.u.b.\n's-gravenhage\n"),
            ):
                paths[name] = os.path.join(tmpdir, f"{name}.txt")
                with open(paths[name], "w", encoding="utf-8") as fobj:
                    fobj.write(text)
            counts = {"zo'n": 300, "fiets": 200}
            words = build_dictionary.clean_dutch(counts, paths["exclude"], paths["include"], paths["reference"])
        self.assertEqual(words, {"zo'n": 300, "fiets": 200, "alex": build_dictionary.MINIMUM_FREQUENCY})

    def test_basque_drops_tripled_letters(self):
        """Basque never repeats a letter three times, so "shhh" and "erraaaza" are left out."""
        with tempfile.TemporaryDirectory() as tmpdir:
            include, exclude = os.path.join(tmpdir, "eu_include.txt"), os.path.join(tmpdir, "eu_exclude.txt")
            for path in (include, exclude):
                open(path, "w", encoding="utf-8").close()
            words = {"etxea": 9, "bat-batean": 3, "shhh": 6, "erraaaza": 2, "berrriro": 1, "don't": 4}
            cleaned = build_dictionary.clean_basque(dict(words), exclude, include)
        self.assertEqual(cleaned, {"etxea": 9, "bat-batean": 3})


if __name__ == "__main__":
    unittest.main()
