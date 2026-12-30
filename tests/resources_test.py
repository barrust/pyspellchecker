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


if __name__ == "__main__":
    unittest.main()
