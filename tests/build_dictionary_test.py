"""Tests for scripts/build_dictionary.py."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")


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
        self.assertEqual(words, {"naïve": 2, "andereño": 1, "می‌زیدن": 1})


if __name__ == "__main__":
    unittest.main()
