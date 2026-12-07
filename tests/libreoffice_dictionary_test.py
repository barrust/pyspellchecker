import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class LibreOfficeDictionaryImportTest(unittest.TestCase):
    def test_import_base_words(self):
        script = Path(__file__).resolve().parents[1] / "scripts" / "import_libreoffice_dictionary.py"
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            dictionary = directory / "sample.dic"
            output = directory / "sample.json"
            dictionary.write_text(
                "3\nhello/WH\tst:hello\nworld\nhello\n",
                encoding="utf-8",
            )

            subprocess.run(
                [sys.executable, str(script), str(dictionary), str(output)],
                check=True,
                capture_output=True,
                text=True,
            )

            self.assertEqual(
                json.loads(output.read_text(encoding="utf-8")),
                {"hello": 1, "world": 1},
            )


if __name__ == "__main__":
    unittest.main()
