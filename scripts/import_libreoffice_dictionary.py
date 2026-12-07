"""Extract base words from a LibreOffice/Hunspell ``.dic`` file.

The generated JSON frequency map can be loaded with ``SpellChecker``:

    spell = SpellChecker(language=None, case_sensitive=True)
    spell.word_frequency.load_dictionary("sl_SI.json")

Hunspell affix flags are removed but not expanded. This example therefore
imports the base words stored in the dictionary; it does not reproduce the
full morphology described by the corresponding ``.aff`` file.
"""

import argparse
import json
from pathlib import Path


def base_word(entry: str) -> str:
    """Return the word part of a Hunspell entry, without its flags."""
    escaped = False
    for index, char in enumerate(entry):
        if escaped:
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == "/":
            entry = entry[:index]
            break
    return entry.replace("\\/", "/")


def read_dictionary(path: Path, encoding: str = "utf-8") -> set[str]:
    """Read unique base words from a Hunspell ``.dic`` file."""
    words = set()
    with path.open(encoding=encoding) as dictionary:
        for line_number, line in enumerate(dictionary):
            entry = line.strip()
            if not entry or (line_number == 0 and entry.isdigit()):
                continue
            entry = entry.split("\t", 1)[0].strip()
            word = base_word(entry)
            if word:
                words.add(word)
    return words


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dictionary", type=Path, help="input LibreOffice/Hunspell .dic file")
    parser.add_argument("output", type=Path, help="output JSON word-frequency file")
    parser.add_argument("--encoding", default="utf-8", help="dictionary encoding (default: utf-8)")
    args = parser.parse_args()

    words = read_dictionary(args.dictionary, args.encoding)
    frequencies = {word: 1 for word in sorted(words)}
    args.output.write_text(
        json.dumps(frequencies, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
