"""Unittest class"""

import copy
import os
import tempfile
import unicodedata
import unittest
from collections import Counter
from pathlib import Path

from spellchecker import SpellChecker, WordFrequency
from spellchecker.spellchecker import _FIRST_COMBINING_MARK
from spellchecker.utils import _VersionedCounter


class TestSpellChecker(unittest.TestCase):
    """test the spell checker class"""

    def test_correction(self):
        """test spell checker corrections"""
        spell = SpellChecker()
        self.assertEqual(spell.correction("ths"), "the")
        self.assertEqual(spell.correction("ergo"), "ergo")
        # self.assertEqual(spell.correction('alot'), 'a lot')
        self.assertEqual(spell.correction("this"), "this")
        self.assertEqual(spell.correction("-"), "-")
        self.assertEqual(spell.correction("1213"), "1213")
        self.assertEqual(spell.correction("1213.9"), "1213.9")

    def test_correction_tie_break_is_deterministic(self):
        """test that equal-frequency candidates always correct to the same word"""
        spell = SpellChecker(language=None)
        spell.word_frequency.load_json({"cat": 5, "bat": 5, "hat": 5, "rat": 5, "mat": 5})
        # all candidates are equally frequent, so the alphabetically first one wins
        self.assertEqual(spell.correction("xat"), "bat")

        # a more frequent candidate still wins over the alphabetical order
        spell.word_frequency.add("cat", 1)
        self.assertEqual(spell.correction("xat"), "cat")

        # the diacritics-preferring branch breaks ties the same way (è sorts before é)
        spell = SpellChecker(language=None)
        spell.word_frequency.load_json({"café": 5, "cafè": 5})
        self.assertEqual(spell.correction("cafe"), "cafè")

    def test_candidates(self):
        """test spell checker candidates"""
        spell = SpellChecker()
        cands = {"ts", "thy", "tho", "thus", "ohs", "this", "the", "th's", "thu", "t's", "hts", "th"}
        self.assertEqual(spell.candidates("ths"), cands)
        self.assertEqual(spell.candidates("the"), {"the"})
        self.assertEqual(spell.candidates("-"), {"-"})
        # something that cannot exist... should return None...
        self.assertEqual(spell.candidates("bugalouoo"), None)

    def test_words(self):
        """test the parsing of words"""
        spell = SpellChecker()
        res = ["This", "is", "a", "test", "of", "this"]
        self.assertEqual(spell.split_words("This is a test of this"), res)

    def test_words_more_complete(self):
        """test the parsing of words"""
        spell = SpellChecker()
        res = ["This", "is", "a", "test", "of", "the", "word", "parser", "It", "should", "work", "correctly"]
        self.assertEqual(spell.split_words("This is a test of the word parser. It should work correctly!!!"), res)

    def test_word_frequency(self):
        """test word frequency"""
        spell = SpellChecker()
        # if the default load changes so will this...
        self.assertEqual(spell.word_frequency["the"], 76138318)

    def test_word_usage_frequency(self):
        """test the word usage frequency calculation"""
        spell = SpellChecker()
        # if the default load changes so will this...
        num = spell.word_frequency["the"]
        denom = spell.word_frequency.total_words
        self.assertEqual(spell.word_usage_frequency("the"), num / denom)
        self.assertEqual(spell.word_usage_frequency("The"), num / denom)

    def test_word_usage_frequency_case_sensitive(self):
        """test the word usage frequency calculation with a case sensitive dictionary."""
        spell = SpellChecker(language=None, case_sensitive=True)
        spell.word_frequency.load_words(["Bob", "bob", "bob"])
        self.assertEqual(spell.word_usage_frequency("Bob"), 1 / 3)
        self.assertEqual(spell.word_usage_frequency("bob"), 2 / 3)

    def test_word_known(self):
        """test if the word is a `known` word or not"""
        spell = SpellChecker()
        self.assertEqual(spell.known(["this"]), {"this"})
        self.assertEqual(spell.known(["known"]), {"known"})

        self.assertEqual(spell.known(["-"]), set())
        self.assertEqual(spell.known(["foobar"]), set())
        self.assertEqual(spell.known(["ths"]), set())
        self.assertEqual(spell.known(["ergos"]), set())

    def test_unknown_words(self):
        """test the unknown word functionality"""
        spell = SpellChecker()
        self.assertEqual(spell.unknown(["this"]), set())
        self.assertEqual(spell.unknown(["known"]), set())
        self.assertEqual(spell.unknown(["-"]), set())

        self.assertEqual(spell.unknown(["foobar"]), {"foobar"})
        self.assertEqual(spell.unknown(["ths"]), {"ths"})
        self.assertEqual(spell.unknown(["ergos"]), {"ergos"})

    def test_word_in(self):
        """test the use of the `in` operator"""
        spell = SpellChecker()
        self.assertTrue("key" in spell)
        self.assertFalse("wantthis" in spell)  # a known excluded word

    def test_word_contains(self):
        """test the contains functionality"""
        spell = SpellChecker()
        self.assertEqual(spell["the"], 76138318)

    def test_spanish_dict(self):
        """test loading in the spanish dictionary"""
        spell = SpellChecker(language="es")
        res = [
            "a",
            "b",
            "c",
            "d",
            "e",
            "f",
            "g",
            "h",
            "i",
            "j",
            "k",
            "l",
            "m",
            "n",
            "o",
            "p",
            "q",
            "r",
            "s",
            "t",
            "u",
            "v",
            "w",
            "x",
            "y",
            "z",
            "á",
            "é",
            "í",
            "ñ",
            "ó",
            "ú",
            "ü",
        ]
        self.assertEqual(sorted(list(spell.word_frequency.letters)), res)
        self.assertTrue("mañana" in spell)
        self.assertEqual(spell["que"], 37141781)

    def test_multiple_dicts(self):
        """test loading in multiple dictionaries"""
        es = SpellChecker(language="es")
        self.assertEqual(es["a"], 25517457)
        en = SpellChecker(language="en")
        self.assertEqual(en["a"], 48779620)
        spell = SpellChecker(language=["en", "es"])
        self.assertEqual(spell["a"], 74297077)  # 48779620 + 25517457

    def test_missing_dictionary(self):
        try:
            SpellChecker(language="no")
        except ValueError as ex:
            msg = "The provided dictionary language (no) does not exist!"
            self.assertEqual(str(ex), msg)

    def test_case_sensitive_validation(self):
        """test that case_sensitive raises ValueError when language is not None"""
        with self.assertRaises(ValueError) as cm:
            SpellChecker(language="en", case_sensitive=True)
        self.assertEqual(str(cm.exception), "case_sensitive can only be True when not using a language dictionary.")

        # Test that it works with language=None
        spell = SpellChecker(language=None, case_sensitive=True)
        self.assertTrue(spell._case_sensitive)

        # Test with local_dictionary and language=None
        here = os.path.dirname(__file__)
        filepath = f"{here}/resources/small_dictionary.json"
        spell = SpellChecker(language=None, local_dictionary=filepath, case_sensitive=True)
        self.assertTrue(spell._case_sensitive)

    def test_mutual_exclusive_language_local_dictionary(self):
        """test that language and local_dictionary are mutually exclusive"""
        here = os.path.dirname(__file__)
        filepath = f"{here}/resources/small_dictionary.json"
        with self.assertRaises(ValueError) as cm:
            SpellChecker(language="en", local_dictionary=filepath)
        self.assertEqual(str(cm.exception), "Cannot specify both 'language' and 'local_dictionary'. Choose one.")

    def test_load_external_dictionary(self):
        """test loading a local dictionary"""
        here = os.path.dirname(__file__)
        filepath = f"{here}/resources/small_dictionary.json"
        spell = SpellChecker(language=None, local_dictionary=filepath)
        self.assertEqual(spell["a"], 1)
        self.assertTrue("apple" in spell)

    def test_load_external_dictionary_path(self):
        """test loading a local dictionary"""
        here = os.path.dirname(__file__)
        filepath = Path(f"{here}/resources/small_dictionary.json")
        spell = SpellChecker(language=None, local_dictionary=filepath)
        self.assertEqual(spell["a"], 1)
        self.assertTrue("apple" in spell)

    def test_edit_distance_one(self):
        """test a case where edit distance must be one"""
        here = os.path.dirname(__file__)
        filepath = f"{here}/resources/small_dictionary.json"
        spell = SpellChecker(language=None, local_dictionary=filepath, distance=1)
        self.assertEqual(spell.candidates("hike"), {"bike"})

    def test_edit_distance_two(self):
        """test a case where edit distance must be two"""
        here = os.path.dirname(__file__)
        filepath = f"{here}/resources/small_dictionary.json"
        spell = SpellChecker(language=None, local_dictionary=filepath)
        self.assertEqual(spell.candidates("ale"), {"a", "apple"})

    def test_edit_distance_one_property(self):
        """check the property setting of the distance property"""
        spell = SpellChecker(distance=1)
        self.assertEqual(spell.distance, 1)
        spell.distance = 2
        self.assertEqual(spell.distance, 2)

    def test_edit_distance_invalud(self):
        """check the property setting of the distance property on invalid inputs"""
        spell = SpellChecker(distance=None)
        self.assertEqual(spell.distance, 2)
        spell.distance = 1
        self.assertEqual(spell.distance, 1)
        spell.distance = "string"
        self.assertEqual(spell.distance, 1)

    def test_edit_distance_numeric_string(self):
        """check that the distance property is stored as an int."""
        spell = SpellChecker(distance="2")
        self.assertEqual(spell.distance, 2)
        self.assertIsInstance(spell.distance, int)
        self.assertEqual(spell.candidates("bnanaas"), {"banana's", "bonanzas", "ananias", "bananas", "banaras"})
        spell.distance = "1"
        self.assertEqual(spell.distance, 1)
        self.assertIsInstance(spell.distance, int)

    def test_edit_distance_rejects_bool_and_non_integer_floats(self):
        """check that booleans, non-integer floats, and infinities are ignored by the distance setter."""
        for invalid in (True, False, 1.5, 1.9, 2.9, float("inf"), float("-inf"), float("nan")):
            with self.subTest(invalid=invalid):
                spell = SpellChecker(language=None, distance=1)
                spell.distance = invalid
                self.assertEqual(spell.distance, 1)
                self.assertIsInstance(spell.distance, int)

                init_spell = SpellChecker(language=None, distance=invalid)
                self.assertEqual(init_spell.distance, 2)
                self.assertIsInstance(init_spell.distance, int)

        spell = SpellChecker(language=None, distance=1.0)
        self.assertEqual(spell.distance, 1)
        self.assertIsInstance(spell.distance, int)
        spell.distance = 2.0
        self.assertEqual(spell.distance, 2)
        self.assertIsInstance(spell.distance, int)

    def test_load_text_file(self):
        """test loading a text file"""
        here = os.path.dirname(__file__)
        filepath = f"{here}/resources/small_doc.txt"
        spell = SpellChecker(language=None)  # just from this doc!
        spell.word_frequency.load_text_file(filepath)
        self.assertEqual(spell["a"], 3)
        self.assertEqual(spell["storm"], 2)
        self.assertFalse("awesome" in spell)
        self.assertTrue(spell["whale"])
        self.assertTrue("waves" in spell)

    def test_load_text_file_path(self):
        """test loading a text file"""
        here = os.path.dirname(__file__)
        filepath = Path(f"{here}/resources/small_doc.txt")
        spell = SpellChecker(language=None)  # just from this doc!
        spell.word_frequency.load_text_file(filepath)
        self.assertEqual(spell["a"], 3)
        self.assertEqual(spell["storm"], 2)
        self.assertFalse("awesome" in spell)
        self.assertTrue(spell["whale"])
        self.assertTrue("waves" in spell)

    def test_remove_words(self):
        """test is a word is removed"""
        spell = SpellChecker()
        self.assertEqual(spell["the"], 76138318)
        spell.word_frequency.remove_words(["the"])
        self.assertEqual(spell["the"], 0)

    def test_remove_word(self):
        """test a single word removed"""
        spell = SpellChecker()
        self.assertEqual(spell["the"], 76138318)
        spell.word_frequency.remove("the")
        self.assertEqual(spell["the"], 0)

    def test_remove_by_threshold(self):
        """test removing everything below a certain threshold"""
        spell = SpellChecker()
        cnt = 0
        for key in spell.word_frequency:  # synonym for words
            if spell.word_frequency[key] <= 300:
                cnt += 1
        self.assertGreater(cnt, 0)
        spell.word_frequency.remove_by_threshold(300)
        cnt = 0
        for key in spell.word_frequency.words():  # synonym for keys
            if spell.word_frequency[key] <= 300:
                cnt += 1
        self.assertEqual(cnt, 0)

    def test_remove_by_threshold_using_items(self):
        """test removing everything below a certain threshold; using items to test"""
        spell = SpellChecker()
        cnt = 0
        for _, val in spell.word_frequency.items():
            if val <= 300:
                cnt += 1
        self.assertGreater(cnt, 0)
        spell.word_frequency.remove_by_threshold(300)
        cnt = 0
        for _, val in spell.word_frequency.items():  # synonym for keys
            if val <= 300:
                cnt += 1
        self.assertEqual(cnt, 0)

    def test_add_word(self):
        """test adding a word"""
        spell = SpellChecker()
        self.assertEqual(spell["appt"], 0)
        spell.word_frequency.add("appt")
        self.assertEqual(spell["appt"], 1)

    def test_add_word_priority(self):
        """test adding a word with larger priority"""
        spell = SpellChecker()
        self.assertEqual(spell["appt"], 0)
        spell.word_frequency.add("appt", 5000)
        self.assertEqual(spell["appt"], 5000)

    def test_load_json_case_insensitive(self):
        """test that load_json lowercases the words when not case sensitive."""
        spell = SpellChecker(language=None)
        spell.word_frequency.load_json({"Python": 10, "python": 5, "NumPy": 2})
        self.assertEqual(spell["python"], 15)
        self.assertEqual(spell["Python"], 15)
        self.assertEqual(spell.known(["NumPy"]), {"numpy"})
        self.assertEqual(spell.word_frequency.total_words, 17)
        self.assertEqual(spell.word_frequency.unique_words, 2)
        self.assertNotIn("P", spell.word_frequency.letters)

    def test_load_json_case_sensitive(self):
        """test that load_json keeps the words as is when case sensitive."""
        spell = SpellChecker(language=None, case_sensitive=True)
        spell.word_frequency.load_json({"Python": 10, "python": 5})
        self.assertEqual(spell["Python"], 10)
        self.assertEqual(spell["python"], 5)
        self.assertEqual(spell.word_frequency.unique_words, 2)

    def test_load_dictionary_case_insensitive(self):
        """test that load_dictionary lowercases escaped non-ASCII words and sums words that differ only in case."""
        spell = SpellChecker(language=None, case_sensitive=True)
        spell.word_frequency.load_words(["École", "Москва", "Paris", "paris", "paris"])
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, "dictionary.json.gz")
            spell.export(filepath, gzipped=True)  # writes non-ASCII letters as \uXXXX escapes
            sp = SpellChecker(language=None, local_dictionary=filepath)
        self.assertEqual(sp["école"], 1)
        self.assertEqual(sp.known(["École", "москва"]), {"école", "москва"})
        self.assertEqual(sp["paris"], 3)
        self.assertEqual(sp.word_frequency.unique_words, 3)
        self.assertEqual(sp.word_frequency.total_words, 5)
        self.assertNotIn("É", sp.word_frequency.letters)

    def test_checking_odd_word(self):
        """test checking a word that is really a number"""
        spell = SpellChecker()
        self.assertEqual(spell.edit_distance_1("12345"), {"12345"})

    def test_unique_words(self):
        """test the unique word count"""
        spell = SpellChecker()
        self.assertEqual(spell.word_frequency.unique_words, len(list(spell.word_frequency.keys())))

    def test_import_export_json(self):
        """test the export functionality as json"""
        here = os.path.dirname(__file__)
        filepath = f"{here}/resources/small_dictionary.json"

        spell = SpellChecker(language=None, local_dictionary=filepath)
        spell.word_frequency.add("meh")
        new_filepath = f"{here}/resources/small_dictionary_new.json"
        spell.export(new_filepath, gzipped=False)

        sp = SpellChecker(language=None, local_dictionary=new_filepath)
        self.assertTrue("meh" in sp)
        self.assertFalse("bananna" in sp)

        os.remove(new_filepath)

    def test_import_export_gzip(self):
        """test the export functionality as gzip"""
        here = os.path.dirname(__file__)
        filepath = f"{here}/resources/small_dictionary.json"

        spell = SpellChecker(language=None, local_dictionary=filepath)
        spell.word_frequency.add("meh")
        new_filepath = f"{here}/resources/small_dictionary_new.json.gz"
        spell.export(new_filepath, gzipped=True)

        sp = SpellChecker(language=None, local_dictionary=new_filepath)
        self.assertTrue("meh" in sp)
        self.assertFalse("bananna" in sp)

        os.remove(new_filepath)

    def test_import_export_gzip_without_suffix(self):
        """Default exports can be loaded regardless of the filename."""
        spell = SpellChecker(language=None)
        spell.word_frequency.load_words(["árbol", "árbol"])
        with tempfile.TemporaryDirectory() as tmpdir:
            for filepath in (Path(tmpdir, "vocab"), os.path.join(tmpdir, "vocab.json")):
                with self.subTest(filepath=filepath):
                    spell.export(filepath)
                    sp = SpellChecker(language=None, local_dictionary=filepath)
                    self.assertEqual(sp["árbol"], 2)
                    self.assertEqual(sp.word_frequency.total_words, 2)
                    self.assertEqual(sp.word_frequency.unique_words, 1)
                    self.assertIn("á", sp.word_frequency.letters)

                    sp = SpellChecker(language=None)
                    sp.word_frequency.add("Árbol")
                    sp.word_frequency.load_dictionary(filepath)
                    self.assertEqual(sp["árbol"], 3)

    def test_load_text_file_gzip_prefix(self):
        """Plain Latin-1 text can start with the gzip header bytes."""
        spell = SpellChecker(language=None)
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = Path(tmpdir, "words.txt")
            filepath.write_bytes(b"\x1f\x8b caf\xe9")
            spell.word_frequency.load_text_file(filepath, encoding="latin-1")
        self.assertEqual(spell["café"], 1)

    def test_import_export_encoding(self):
        """test that export uses the requested encoding, gzipped or not"""
        spell = SpellChecker(language=None)
        spell.word_frequency.load_words(["meh", "naïve"])
        with tempfile.TemporaryDirectory() as tmpdir:
            for filename, gzipped in (("dictionary.json", False), ("dictionary.json.gz", True), ("vocab", True)):
                with self.subTest(filename=filename):
                    filepath = os.path.join(tmpdir, filename)
                    spell.export(filepath, encoding="utf-16", gzipped=gzipped)
                    sp = SpellChecker(language=None)
                    sp.word_frequency.load_dictionary(filepath, encoding="utf-16")
                    self.assertEqual(sp.known(["meh", "naïve"]), {"meh", "naïve"})

    def test_capitalization_when_case_sensitive_defaults_to_false(self):
        """test that capitalization doesn't affect in comparisons"""
        spell = SpellChecker(language=None)
        spell.word_frequency.add("Bob")
        spell.word_frequency.add("Bob")
        spell.word_frequency.add("Bab")
        self.assertEqual("Bob" in spell, True)
        self.assertEqual("BOb" in spell, True)
        self.assertEqual("BOB" in spell, True)
        self.assertEqual("bob" in spell, True)

        words = ["Bb", "bb", "BB"]
        self.assertEqual(spell.unknown(words), {"bb"})

        known_words = ["BOB", "bOb"]
        self.assertEqual(spell.known(known_words), {"bob"})

        self.assertEqual(spell.candidates("BB"), {"bob", "bab"})
        self.assertEqual(spell.correction("BB"), "bob")

    def test_large_words(self):
        """test checking for words that are clearly larger than the largest dictionary word"""
        spell = SpellChecker(language=None, distance=2)
        spell.word_frequency.add("Bob", 1)

        words = ["Bb", "bb", "BB"]
        self.assertEqual(spell.unknown(words), {"bb"})

        known_words = ["BOB", "bOb"]
        self.assertEqual(spell.known(known_words), {"bob"})

        self.assertEqual(spell.correction("bobs"), "bob")
        self.assertEqual(spell.correction("bobb"), "bob")
        self.assertEqual(spell.correction("bobby"), "bob")
        self.assertEqual(spell.word_frequency.longest_word_length, 3)
        self.assertIsNone(spell.correction("bobbys"))

    def test_extremely_large_words(self):
        """test when a word is just extremely large"""
        spell = SpellChecker()
        horrible_word = "thisisnotarealisticwordthisisnotarealisticwordthisisnotarealisticwordthisisnotarealisticword"
        self.assertEqual(spell.correction(horrible_word), horrible_word)

    def test_capitalization_when_case_sensitive_true(self):
        """test that capitalization affects comparisons"""
        spell = SpellChecker(language=None, case_sensitive=True)
        spell.word_frequency.add("Bob")
        self.assertEqual("Bob" in spell, True)
        self.assertEqual("BOb" in spell, False)
        self.assertEqual("BOB" in spell, False)
        self.assertEqual("bob" in spell, False)

        words = ["Bb", "bb", "BB"]
        self.assertEqual(spell.unknown(words), {"Bb", "bb", "BB"})

        case_variant_words = ["BOB", "bOb"]
        self.assertEqual(spell.known(case_variant_words), set())

        self.assertEqual(spell.candidates("Bb"), {"Bob"})
        self.assertEqual(spell.candidates("bob"), {"Bob"})
        self.assertEqual(spell.correction("Bb"), "Bob")
        self.assertEqual(spell.correction("bob"), "Bob")
        self.assertEqual(spell.unknown(["bob"]), {"bob"})

    def test_capitalization_when_language_set(self):
        """test that capitalization doesn't affect comparisons when language not None"""
        spell = SpellChecker(language="en")
        self.assertEqual(spell.known(["Bike"]), {"bike"})

    def test_pop(self):
        """test the popping of a word"""
        spell = SpellChecker()
        self.assertEqual("apple" in spell, True)
        self.assertGreater(spell.word_frequency.pop("apple"), 1)
        self.assertEqual("apple" in spell, False)

    def test_pop_default(self):
        """test the default value being set for popping a word"""
        spell = SpellChecker()
        self.assertEqual("appleies" in spell, False)
        self.assertEqual(spell.word_frequency.pop("appleies", False), False)

    def test_pop_updates_word_frequency_stats(self):
        """test that popping a word updates the totals, letters and longest word length"""
        spell = SpellChecker(language=None)
        spell.word_frequency.load_words(["apple", "apple", "pear", "Kiwifruit"])
        self.assertEqual(spell.word_frequency.pop("KIWIFRUIT"), 1)
        self.assertEqual(spell.word_frequency.total_words, 3)
        self.assertEqual(spell.word_frequency.unique_words, 2)
        self.assertEqual(spell.word_frequency.longest_word_length, 5)
        self.assertEqual(spell.word_frequency.letters, set("applear"))
        self.assertEqual(spell.word_usage_frequency("apple"), 2 / 3)
        self.assertEqual(spell.word_frequency.pop("kiwifruit", 0), 0)
        self.assertEqual(spell.word_frequency.total_words, 3)

    def test_adding_unicode(self):
        """test adding a unicode word to the dictionary"""
        spell = SpellChecker()
        spell.word_frequency.load_words(["mañana"])
        self.assertEqual("ñ" in spell.word_frequency.letters, True)

        here = os.path.dirname(__file__)
        new_filepath = f"{here}/resources/small_dictionary_new.json.gz"
        spell.export(new_filepath, gzipped=True)

        spell2 = SpellChecker(language=None, local_dictionary=new_filepath)
        self.assertEqual("mañana" in spell2, True)

        os.remove(new_filepath)

    def test_tokenizer_file(self):
        """def using a custom tokenizer for file loading"""

        def tokens(txt):
            yield from txt.split()

        here = os.path.dirname(__file__)
        filepath = f"{here}/resources/small_doc.txt"
        spell = SpellChecker(language=None)  # just from this doc!
        spell.word_frequency.load_text_file(filepath, tokenizer=tokens)
        self.assertEqual(spell["a"], 3)
        self.assertEqual(spell["storm"], 1)
        self.assertEqual(spell["storm."], 1)
        self.assertFalse("awesome" in spell)
        self.assertTrue(spell["whale"])
        self.assertTrue("sea." in spell)

    def test_tokenizer_file_path(self):
        """def using a custom tokenizer for file loading"""

        def tokens(txt):
            yield from txt.split()

        here = os.path.dirname(__file__)
        filepath = Path(f"{here}/resources/small_doc.txt")
        spell = SpellChecker(language=None)  # just from this doc!
        spell.word_frequency.load_text_file(filepath, tokenizer=tokens)
        self.assertEqual(spell["a"], 3)
        self.assertEqual(spell["storm"], 1)
        self.assertEqual(spell["storm."], 1)
        self.assertFalse("awesome" in spell)
        self.assertTrue(spell["whale"])
        self.assertTrue("sea." in spell)

    def test_tokenizer_provided(self):
        """Test passing in a tokenizer"""

        def tokens(txt):
            yield from txt.split()

        here = os.path.dirname(__file__)
        filepath = f"{here}/resources/small_doc.txt"
        spell = SpellChecker(language=None, tokenizer=tokens)  # just from this doc!
        spell.word_frequency.load_text_file(filepath)
        self.assertEqual(spell["a"], 3)
        self.assertEqual(spell["storm"], 1)
        self.assertEqual(spell["storm."], 1)
        self.assertFalse("awesome" in spell)
        self.assertTrue(spell["whale"])
        self.assertTrue("sea." in spell)

    def test_bytes_input(self):
        """Test using bytes instead of unicode as input"""

        var = b"bike"

        here = os.path.dirname(__file__)
        filepath = f"{here}/resources/small_dictionary.json"
        spell = SpellChecker(language=None, local_dictionary=filepath)

        self.assertTrue(var in spell)
        self.assertEqual(spell[var], 60)

    def test_split_words(self):
        """test using split_words"""
        spell = SpellChecker()
        res = spell.split_words("This isn't a good test, but it is a test!!!!")
        self.assertEqual(set(res), {"This", "isn't", "a", "good", "test", "but", "it", "is"})

    def test_iter_spellchecker(self):
        """Test using the iterator on the SpellChecker"""
        here = os.path.dirname(__file__)
        filepath = f"{here}/resources/small_dictionary.json"

        spell = SpellChecker(language=None, local_dictionary=filepath)

        cnt = 0
        for word in spell:
            self.assertTrue(word in spell)
            cnt += 1
        self.assertEqual(cnt, len(spell.word_frequency.dictionary))

    def test_iter_word_frequency(self):
        """Test using the iterator on the WordFrequency"""
        here = os.path.dirname(__file__)
        filepath = f"{here}/resources/small_dictionary.json"

        spell = SpellChecker(language=None, local_dictionary=filepath)

        cnt = 0
        for word in spell.word_frequency:
            self.assertTrue(word in spell)
            cnt += 1
        self.assertEqual(cnt, len(spell.word_frequency.dictionary))

    def test_case_sensitive_parse_words(self):
        """Test using the parse words to generate a case sensitive dict"""
        spell = SpellChecker(language=None, case_sensitive=True)
        spell.word_frequency.load_text("This is a Test of the test!")
        self.assertTrue("This" in spell)
        self.assertFalse("this" in spell)

    def test_case_insensitive_parse_words(self):
        """Test using the parse words to generate a case insensitive dict"""
        spell = SpellChecker(language=None, case_sensitive=False)
        spell.word_frequency.load_text("This is a Test of the test!")
        # in makes sure it is lower case in this instance
        self.assertTrue("this" in spell)

    def test_language_list(self):
        """Test pulling a list of supported languages"""
        langs = SpellChecker.languages()
        self.assertIn("en", langs)
        self.assertIn("de", langs)
        self.assertIn("es", langs)
        self.assertNotIn("ja", langs)

    def test_nan_correction(self):
        """Test that nan does not get skipped because of float('nan')"""
        spell = SpellChecker()

        if "nan" in spell:
            self.assertEqual(spell.candidates("nan"), {"nan"})
            spell.word_frequency.remove("nan")
        self.assertNotEqual(spell.candidates("nan"), {"nan"})

    def test_infinity_correction(self):
        """Test that inf and infinity do not get skipped because of float('inf')."""
        spell = SpellChecker(language=None)
        spell.word_frequency.load_words(["inf", "infinity", "Infinity", "1e5"])
        self.assertEqual(spell.known(["inf", "infinity", "INFINITY"]), {"inf", "infinity"})
        self.assertEqual(spell.unknown(["infinty"]), {"infinty"})
        self.assertEqual(spell.correction("infinty"), "infinity")
        # numbers are still not checked
        self.assertEqual(spell.known(["1e5"]), set())

    def test_punctuation_and_symbols_not_checked(self):
        """Test that punctuation and symbols are left as they are"""
        spell = SpellChecker()
        for word in ["-", "—", "“", "…", "€", "😊", "...", "--", "?!", "", "#1", "12:30", "1,000", "3/4"]:
            with self.subTest(word=word):
                self.assertEqual(spell.unknown([word]), set())
                self.assertEqual(spell.candidates(word), {word})
                self.assertEqual(spell.correction(word), word)
        # words with punctuation are still checked
        self.assertEqual(spell.unknown(["speling…"]), {"speling…"})
        self.assertEqual(spell.correction("speling…"), "spelling")

    def test_punctuation_and_symbols_in_dictionary(self):
        """Test that punctuation and symbols added to the dictionary are known"""
        spell = SpellChecker(language=None)
        spell.word_frequency.load_words([":)", "😊", "smile"])
        self.assertEqual(spell.known([":)", "😊", ":("]), {":)", "😊"})
        self.assertEqual(spell.unknown([":)", "😊"]), set())

    def test_empty_dictionary(self):
        """Test empty dictionary properties"""
        spell = SpellChecker(language=None)
        spell.word_frequency.remove("something")
        self.assertEqual(spell.word_frequency.longest_word_length, 0)
        self.assertEqual(spell.word_frequency.total_words, 0)
        self.assertEqual(spell.word_frequency.letters, set())

    def test_candidates_edit_distance_two_matches_definition(self):
        """Test distance-2 candidates equal the known words among all strings two edits away"""
        spell = SpellChecker()
        for word in ["korrectud", "inconvient", "peotryy", "sumarise", "enviornmentt", "acommodatte", "xqzv"]:
            self.assertEqual(spell.known(spell.edit_distance_1(word)), set())  # no distance-1 shortcut
            expected = spell.known(spell.edit_distance_2(word)) or None
            self.assertEqual(spell.candidates(word), expected)
        self.assertEqual(spell.candidates("korrectud"), {"corrected"})

    def test_candidates_edit_distance_two_case_sensitive(self):
        """Test distance-2 candidates keep case when the dictionary is case sensitive"""
        spell = SpellChecker(language=None, case_sensitive=True)
        spell.word_frequency.load_words(["NASA", "nasal", "Paris"])
        self.assertEqual(spell.candidates("NSAAx"), {"NASA"})
        self.assertEqual(spell.candidates("praiss"), None)
        self.assertEqual(spell.candidates("Praiss"), {"Paris"})

    def assert_statistics_match_dictionary(self, word_frequency):
        """Assert the cached statistics equal a full recalculation from the dictionary"""
        words = word_frequency.dictionary
        self.assertEqual(word_frequency.unique_words, len(words))
        self.assertEqual(word_frequency.total_words, sum(words.values()))
        self.assertEqual(word_frequency.longest_word_length, max(map(len, words), default=0))
        self.assertEqual(word_frequency.letters, set("".join(words)))

    def test_statistics_after_loads_and_removals(self):
        """Test incremental statistics stay equal to a full recalculation"""
        spell = SpellChecker(language=None)
        wf = spell.word_frequency
        self.assert_statistics_match_dictionary(wf)
        wf.load_words(["apple", "Banana", "apple"])
        self.assert_statistics_match_dictionary(wf)
        wf.load_text("Ünïcödé text, with a supercalifragilistic word")
        self.assert_statistics_match_dictionary(wf)
        wf.load_json({"Zebra": 3, "zebra": 2, "Ωmega": 1})
        self.assert_statistics_match_dictionary(wf)
        wf.add("quixotic", 7)
        wf.load_words([])
        self.assert_statistics_match_dictionary(wf)
        wf.remove("supercalifragilistic")
        wf.remove_words(["Ωmega"])
        self.assert_statistics_match_dictionary(wf)
        self.assertNotIn("Ω", wf.letters)
        self.assertEqual(wf.longest_word_length, len("quixotic"))
        wf.load_text_file(f"{os.path.dirname(__file__)}/resources/small_doc.txt")
        self.assert_statistics_match_dictionary(wf)

    def test_statistics_multiple_languages(self):
        """Test statistics after loading several language dictionaries"""
        spell = SpellChecker(language=["en", "es", "ru"])
        self.assert_statistics_match_dictionary(spell.word_frequency)

    def test_statistics_after_direct_dictionary_change(self):
        """Test loads recalculate everything when the dictionary was changed directly"""
        spell = SpellChecker(language=None)
        wf = spell.word_frequency
        wf.load_words(["short", "words"])
        long_word = "pneumonoultramicroscopicsilicovolcanoconiosis"
        wf.dictionary[long_word] = 1  # bypasses the WordFrequency methods
        wf.add("next")
        self.assert_statistics_match_dictionary(wf)
        self.assertEqual(wf.longest_word_length, len(long_word))
        del wf.dictionary[long_word]
        wf.add("again")
        self.assert_statistics_match_dictionary(wf)
        self.assertEqual(wf.longest_word_length, len("short"))

    def test_statistics_refresh_after_direct_dictionary_mutations(self):
        """Each statistic refreshes after same-size changes to the exposed dictionary"""
        expected = {
            "total_words": 5,
            "unique_words": 2,
            "letters": set("cotzebra"),
            "longest_word_length": 5,
        }
        for statistic, value in expected.items():
            with self.subTest(statistic=statistic):
                wf = SpellChecker(language=None).word_frequency
                wf.load_words(["cat", "cot"])
                wf.dictionary.pop("cat")
                wf.dictionary.setdefault("zebra", 4)
                self.assertEqual(getattr(wf, statistic), value)
                self.assert_statistics_match_dictionary(wf)

        wf.dictionary.clear()
        self.assert_statistics_match_dictionary(wf)

    def test_statistics_after_same_size_change_then_load(self):
        """Incremental loads account for earlier direct replacements and count changes"""
        wf = SpellChecker(language=None).word_frequency
        wf.load_words(["cat", "cot"])
        del wf.dictionary["cat"]
        wf.dictionary["giraffe"] = 4
        wf.dictionary["cot"] = 3
        wf.add("dog")
        self.assert_statistics_match_dictionary(wf)
        self.assertEqual(wf.total_words, 8)
        self.assertEqual(wf.longest_word_length, 7)

    def test_statistics_after_bulk_counter_mutations(self):
        """Counter bulk methods also invalidate cached statistics"""

        def popitem_and_update(words):
            words.popitem()
            words.update({"zebra": 4})

        def clear_and_update(words):
            words.clear()
            words.update({"cot": 1, "zebra": 4})

        def update_and_subtract(words):
            words.update({"cat": 5})
            words.subtract({"cot": 1})

        def inplace_operators(words):
            words |= Counter({"zebra": 4})
            words -= Counter({"cat": 1})

        for mutate in (popitem_and_update, clear_and_update, update_and_subtract, inplace_operators):
            with self.subTest(mutation=mutate.__name__):
                wf = SpellChecker(language=None).word_frequency
                wf.load_words(["cat", "cot"])
                mutate(wf.dictionary)
                self.assert_statistics_match_dictionary(wf)

    def test_direct_dictionary_mutation_updates_spell_checking(self):
        """Length and alphabet checks use updated statistics after a direct mutation"""
        spell = SpellChecker(language=None)
        spell.word_frequency.load_words(["cat"])
        spell.word_frequency.dictionary["abcdefgh"] = 2
        self.assertEqual(spell.correction("abcdefhg"), "abcdefgh")
        self.assertEqual(spell.word_usage_frequency("abcdefgh"), 2 / 3)

    def test_direct_mutation_statistics_after_deepcopy(self):
        """A copied checker retains the statistics' mutation version"""
        spell = SpellChecker(language=None)
        spell.word_frequency.load_words(["cat", "cot"])
        del spell.word_frequency.dictionary["cat"]
        spell.word_frequency.dictionary["giraffe"] = 4
        copied = copy.deepcopy(spell)
        copied.word_frequency.dictionary["cot"] = 3
        self.assert_statistics_match_dictionary(copied.word_frequency)

    def test_copy_preserves_word_frequency_subclass_attributes(self):
        """Copying a subclass preserves its own attributes"""

        class CustomWordFrequency(WordFrequency):
            pass

        wf = CustomWordFrequency()
        wf.custom_value = "kept"
        copied = copy.deepcopy(wf)
        self.assertEqual(copied.custom_value, "kept")

    def test_capitalized_diacritics_mismatch(self):
        """Prefer the accented spelling regardless of input case."""
        spell = SpellChecker(language=None)
        spell.word_frequency.load_json({"émission": 1, "mission": 9})
        self.assertEqual(spell.correction("Emission"), "émission")
        self.assertEqual(spell.correction("EMISSION"), "émission")
        self.assertEqual(spell.correction("Émission"), "Émission")

    def test_french_elided_words(self):
        """The French dictionary has the elided words the tokenizer keeps whole (l'école, qu'il)"""
        spell = SpellChecker(language="fr")
        words = spell.split_words("Aujourd'hui, c'est l'école qu'il préfère, j'ai dit d'accord.")
        self.assertEqual(spell.unknown(words), set())
        self.assertEqual(spell.correction("l'ecole"), "l'école")
        self.assertEqual(spell.correction("qu'il"), "qu'il")
        self.assertNotIn("l'", spell)  # an elided prefix is not a word on its own
        self.assertEqual(spell.unknown(["j'était"]), {"j'était"})  # it is j'étais
        # abbreviations and word prefixes are never produced by the tokenizer, nor suggested
        self.assertNotIn("av.", spell)
        self.assertNotEqual(spell.correction("pseudoo"), "pseudo-")

    def test_french_ligatures(self):
        """The French dictionary has the words spelled with "œ" (cœur), as well as with "oe" (coeur)"""
        spell = SpellChecker(language="fr")
        words = spell.split_words("Le cœur de ma sœur, l'œil et l'œuvre, un bœuf et un œuf, coeur et soeur.")
        self.assertEqual(spell.unknown(words), set())
        self.assertEqual(spell.correction("cœur"), "cœur")  # it gave "cour"
        self.assertNotIn("mœlle", spell)  # moelle never takes the ligature

    def test_spanish_common_words(self):
        """The Spanish dictionary has the conjugated, plural and accented forms, not only headwords"""
        spell = SpellChecker(language="es")
        words = spell.split_words("¿Qué hay? Tiene dos años, gracias. ¿Dónde están mis amigos? Vámonos, permítame.")
        self.assertEqual(spell.unknown(words), set())
        self.assertEqual(spell.correction("tiene"), "tiene")  # it gave "tizne"
        self.assertEqual(spell.correction("reir"), "reír")  # a misspelling in the reference word list
        self.assertEqual(spell.unknown(["sientate", "porfavor"]), {"sientate", "porfavor"})

    def test_italian_common_words(self):
        """The Italian dictionary has the common words its reference list lacks, and no English"""
        spell = SpellChecker(language="it")
        words = spell.split_words("Buongiorno, il poliziotto e la dottoressa sono qui. L'uomo c'è.")
        self.assertEqual(spell.unknown(words), set())
        self.assertNotIn("of", spell)

    def test_dutch_common_words(self):
        """The Dutch dictionary has words with diacritics and contractions (één, m'n), and no misspellings"""
        spell = SpellChecker(language="nl")
        words = spell.split_words("Ik heb m'n boek en z'n fiets, één patiënt, in feite, in hemelsnaam.")
        self.assertEqual(spell.unknown(words), set())
        self.assertEqual(spell.correction("verassing"), "verrassing")

    def test_russian_prepositions(self):
        """The Russian dictionary has the prepositions without a vowel (в, с, к)"""
        spell = SpellChecker(language="ru")
        self.assertEqual(spell.unknown(spell.split_words("Я был в доме с ним, к тебе.")), set())

    def test_dutch_possessives(self):
        """The Dutch dictionary has no possessives such as "alex'", which no tokenizer produces"""
        spell = SpellChecker(language="nl")
        self.assertEqual(list(spell.split_words("Alex' boek")), ["Alex", "boek"])
        self.assertEqual(spell.unknown(["alex", "boek"]), set())
        self.assertNotIn("alex'", spell)
        self.assertFalse(spell.correction("jesus").endswith("'"))  # it suggested "jesus'"
        self.assertNotIn("a.u.b.", spell)  # the tokenizer splits at periods

    def test_italian_final_apostrophe(self):
        """Italian words written with a final apostrophe (un po') are known once the tokenizer drops it"""
        spell = SpellChecker(language="it")
        self.assertEqual(spell.unknown(spell.split_words("Aspetta un po', be', mo' basta")), set())

    def test_english_exclude_list_applies(self):
        """Words in the English exclude list are not in the dictionary, even if the reference list has them"""
        spell = SpellChecker()
        self.assertNotIn("accidently", spell)  # a common misspelling of "accidentally"

    def test_diacritics_mismatch(self):
        """Test diacritics mismatch"""
        spell = SpellChecker(language="fr")
        self.assertEqual(spell.correction("emission"), "émission")
        self.assertEqual(spell.correction("edit"), "édit")
        self.assertEqual(spell.correction("emoi"), "émoi")
        self.assertEqual(spell.correction("evite"), "évite")
        # show that the diacritics are preferred over larger word frequency
        # both are valid corrections with edit distance 1
        self.assertLess(spell.word_frequency["émission"], spell.word_frequency["mission"])

    def test_nfd_unicode_lookup_and_correction(self):
        """Test that NFD-decomposed words match NFC entries in built-in dictionaries."""
        cases = [
            ("fr", "à", "a\u0300"),
            ("fr", "déjà", "de\u0301ja\u0300"),
            ("es", "mañana", "man\u0303ana"),
            ("de", "schön", "scho\u0308n"),
            ("de", "für", "fu\u0308r"),
        ]
        for lang, nfc, nfd in cases:
            spell = SpellChecker(language=lang)
            self.assertIn(nfd, spell)
            self.assertEqual(spell[nfd], spell[nfc])
            self.assertEqual(spell.word_usage_frequency(nfd), spell.word_usage_frequency(nfc))
            self.assertEqual(spell.known([nfd]), {nfc})
            self.assertEqual(spell.unknown([nfd]), set())
            self.assertEqual(spell.candidates(nfd), {nfc})
            self.assertEqual(spell.correction(nfd), nfc)
            self.assertEqual(spell.correction(nfd.encode("utf-8")), nfc)

        es = SpellChecker(language="es")
        self.assertEqual(es.split_words("man\u0303ana de\u0301ja\u0300 vu"), ["mañana", "déjà", "vu"])
        self.assertEqual(es.correction("man\u0303na"), "mañana")

        fr = SpellChecker(language="fr")
        self.assertEqual(fr.correction("E\u0301mission"), "Émission")

    def test_candidates_recompose_after_edits(self):
        """An edit can bring a base letter and combining mark back together."""
        for distance, word in ((1, "cafex\u0301"), (2, "cafexx\u0301")):
            with self.subTest(distance=distance):
                spell = SpellChecker(language=None, distance=distance)
                spell.word_frequency.load_words(["café"])
                self.assertEqual(spell.candidates(word), {"café"})
                self.assertEqual(spell.correction(word), "café")

    def test_candidates_recompose_without_input_combining_class(self):
        """A class-zero Hangul composition or alphabet mark can arise after an edit."""
        for words, word, expected in (
            (["가"], "\u1100x\u1161", "가"),
            (["café", "x\u0301"], "cafex", "café"),
        ):
            with self.subTest(word=word):
                spell = SpellChecker(language=None, distance=1)
                spell.word_frequency.load_words(words)
                self.assertEqual(spell.candidates(word), {expected})

    def test_nfc_fast_path_cutoff(self):
        """No character below the first combining mark, or pair of them, changes under NFC"""
        low = [chr(i) for i in range(ord(_FIRST_COMBINING_MARK))]
        self.assertFalse([c for c in low if unicodedata.combining(c) or not unicodedata.is_normalized("NFC", c)])
        self.assertFalse([a + b for a in low for b in low if not unicodedata.is_normalized("NFC", a + b)])
        self.assertEqual(unicodedata.normalize("NFC", "e" + _FIRST_COMBINING_MARK), "è")

    def test_nfd_unicode_word_frequency_mutations(self):
        """Test that WordFrequency normalizes NFD input on load, tokenize, pop, and remove."""
        for case_sensitive in (False, True):
            spell = SpellChecker(language=None, case_sensitive=case_sensitive)
            wf = spell.word_frequency
            wf.load_json({"café": 3, "cafe\u0301": 5})
            self.assertEqual(wf["café"], 8)
            self.assertEqual(wf["cafe\u0301"], 8)
            self.assertEqual(wf.unique_words, 1)
            self.assertEqual(wf.total_words, 8)
            self.assertNotIn("\u0301", wf.letters)
            self.assert_statistics_match_dictionary(wf)

            wf.load_text("man\u0303ana")
            self.assertEqual(wf["mañana"], 1)
            wf.load_words(["nin\u0303o"])
            self.assertEqual(wf["niño"], 1)
            wf.add("u\u0308ber", 2)
            self.assertEqual(wf["über"], 2)
            self.assertEqual(list(wf.tokenize("cafe\u0301")), ["café"])
            self.assertEqual(wf.pop("cafe\u0301"), 8)
            self.assertNotIn("café", wf)
            wf.remove("man\u0303ana")
            self.assertNotIn("mañana", wf)
            self.assert_statistics_match_dictionary(wf)

    def test_direct_dictionary_changes_are_normalized(self):
        """Direct changes to word_frequency.dictionary are stored normalized, like words added through its methods."""
        spell = SpellChecker(language=None)  # case insensitive
        wf = spell.word_frequency
        d = wf.dictionary
        d["Paris"] = 5
        d["cafe\u0301"] = 3  # decomposed é
        d[b"caf\xc3\xa8"] = 2  # bytes are decoded
        d.update({"Niño": 1, "nin\u0303o": 2})  # the same word twice: counts are summed
        d.update(["Über", "u\u0308ber"])
        d.update(Hello=4)
        d.setdefault("Zürich", 6)
        self.assertEqual(set(d), {"café", "cafè", "hello", "niño", "paris", "zürich", "über"})
        self.assertEqual(spell.known(["Paris", "café", "NIÑO", "über"]), {"paris", "café", "niño", "über"})
        # the stored keys are normalized; reads through word_frequency normalize the query
        self.assertEqual((d["paris"], d["café"], d["niño"], d["über"]), (5, 3, 3, 2))
        self.assertEqual((wf["PARIS"], wf["Cafe\u0301"]), (5, 3))
        self.assertIn("ZÜRICH", wf)
        self.assert_statistics_match_dictionary(wf)

        del d["PARIS"]
        self.assertEqual(d.pop("CAFÉ"), 3)
        self.assertNotIn("paris", wf)
        self.assertNotIn("café", wf)
        self.assert_statistics_match_dictionary(wf)

        # copies keep normalizing
        copied = copy.deepcopy(spell)
        copied.word_frequency.dictionary["Lyon"] = 1
        self.assertIn("lyon", copied.word_frequency.dictionary.keys())

        # case sensitive dictionaries keep the case
        sensitive = SpellChecker(language=None, case_sensitive=True)
        sensitive.word_frequency.dictionary["Paris"] = 5
        self.assertEqual(list(sensitive.word_frequency.dictionary), ["Paris"])
        self.assertNotIn("paris", sensitive.word_frequency)

    def test_bulk_counter_methods_normalize_keys(self):
        """subtract, +=, -=, |=, &=, and (on 3.15+) ^= normalize keys instead of corrupting existing entries."""
        cases = (
            ("subtract_dict", lambda d: d.subtract({"CAT": 1}), {"cat": 1, "dog": 1}),
            ("subtract_list", lambda d: d.subtract(["CAT"]), {"cat": 1, "dog": 1}),
            ("subtract_kwargs", lambda d: d.subtract(CAT=1), {"cat": 1, "dog": 1}),
            ("iadd", lambda d: d.__iadd__(Counter({"CAT": 1})), {"cat": 3, "dog": 1}),
            ("isub", lambda d: d.__isub__(Counter({"CAT": 1})), {"cat": 1, "dog": 1}),
            ("ior", lambda d: d.__ior__(Counter({"CAT": 1})), {"cat": 2, "dog": 1}),
            ("iand", lambda d: d.__iand__(Counter({"CAT": 5})), {"cat": 2}),
        )
        if hasattr(Counter, "__ixor__"):
            cases = (
                *cases,
                ("ixor", lambda d: d.__ixor__(Counter({"CAT": 1, "DOG": 1, "BIRD": 3})), {"cat": 1, "bird": 3}),
            )
        for name, op, expected in cases:
            with self.subTest(op=name):
                spell = SpellChecker(language=None)
                spell.word_frequency.load_words(["cat", "cat", "dog"])
                op(spell.word_frequency.dictionary)
                self.assertEqual(dict(spell.word_frequency.dictionary), expected)
                self.assert_statistics_match_dictionary(spell.word_frequency)

        # Decomposed NFD Unicode and bytes keys normalize even when case_sensitive=True
        sensitive = SpellChecker(language=None, case_sensitive=True)
        sensitive.word_frequency.load_words(["caf\u00e9", "caf\u00e9", "dog"])
        sens_dict = sensitive.word_frequency.dictionary
        sens_dict -= Counter({"cafe\u0301": 1})
        self.assertEqual(dict(sens_dict), {"caf\u00e9": 1, "dog": 1})

        bytes_spell = SpellChecker(language=None)
        bytes_spell.word_frequency.load_words(["cat", "cat", "dog"])
        bytes_dict = bytes_spell.word_frequency.dictionary
        bytes_dict &= Counter({b"cat": 5})
        self.assertEqual(dict(bytes_dict), {"cat": 2})

    def test_versioned_counter_overrides_every_write(self):
        """Every inherited dict / Counter method that can change the contents is overridden to normalize keys."""
        reads = {
            "__class_getitem__",
            "__contains__",
            "__eq__",
            "__ge__",
            "__getitem__",
            "__gt__",
            "__iter__",
            "__le__",
            "__len__",
            "__lt__",
            "__missing__",
            "__ne__",
            "__repr__",
            "__reversed__",
            "__sizeof__",
            "copy",
            "elements",
            "fromkeys",
            "get",
            "items",
            "keys",
            "most_common",
            "total",
            "values",
            # these return a new Counter and leave this one unchanged
            "__add__",
            "__and__",
            "__neg__",
            "__or__",
            "__pos__",
            "__ror__",
            "__sub__",
            "__xor__",
        }
        inherited = {
            name
            for cls in (dict, Counter)
            for name, attr in vars(cls).items()
            if callable(attr) and name not in vars(object) and not name.startswith("_keep")
        }
        self.assertEqual(sorted(inherited - reads - set(vars(_VersionedCounter))), [])
