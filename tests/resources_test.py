"""Tests for the dictionaries shipped in spellchecker/resources."""

import glob
import gzip
import json
import os
import unicodedata
import unittest

RESOURCES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spellchecker", "resources")


class TestResources(unittest.TestCase):
    """Test the encoding of the built-in dictionaries."""

    def test_dictionaries_are_utf8_nfc_without_damaged_words(self):
        """Every built-in dictionary is UTF-8 and NFC, and has no words damaged by a bad decode."""
        paths = sorted(glob.glob(os.path.join(RESOURCES, "*.json.gz")))
        self.assertEqual(len(paths), 12)
        for path in paths:
            with self.subTest(dictionary=os.path.basename(path)):
                with gzip.open(path, "rb") as fobj:
                    text = fobj.read().decode("utf-8")  # strict: fails on bytes that aren't UTF-8
                words = json.loads(text)
                self.assertEqual([w for w in words if "\ufffd" in w], [])
                # control characters come from bad decodes ("am\x8elie" for "amélie"); format characters
                # such as Persian's zero-width non-joiner (Cf) are part of the spelling
                self.assertEqual([w for w in words if any(unicodedata.category(c) == "Cc" for c in w)], [])
                self.assertEqual([w for w in words if not unicodedata.is_normalized("NFC", w)], [])

    def test_dictionaries_have_no_phrases_or_fragments(self):
        """No built-in word contains whitespace (it could never match) or is a fragment such as "(stati"."""
        surrounding = '()[]{},;:!?"“”«»'
        for path in sorted(glob.glob(os.path.join(RESOURCES, "*.json.gz"))):
            with self.subTest(dictionary=os.path.basename(path)):
                with gzip.open(path, "rt", encoding="utf-8") as fobj:
                    words = json.load(fobj)
                self.assertEqual([w for w in words if any(c.isspace() for c in w)], [])
                self.assertEqual([w for w in words if w[0] in surrounding or w[-1] in surrounding], [])


if __name__ == "__main__":
    unittest.main()
