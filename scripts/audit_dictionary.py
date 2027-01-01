"""Audit a built-in dictionary against a Hunspell dictionary for its language.

Reports the dictionary words Hunspell rejects (candidates for removal, or words Hunspell lacks) and the frequent
corpus words Hunspell accepts that the dictionary lacks (candidates to add). A word passes if it or its capitalized
form is accepted, for German nouns and names. The results are for a person to review; nothing is changed.

Usage (needs the hunspell command; the LibreOffice dictionaries are at https://github.com/LibreOffice/dictionaries):
    python scripts/audit_dictionary.py --language it --hunspell-dir /path/to/it_IT
"""

import argparse
import gzip
import json
import os
import subprocess

from build_dictionary import MINIMUM_FREQUENCY


def hunspell_accepts(words, dictionaries):
    """Return the words the hunspell dictionaries accept, as spelled or capitalized."""
    words = sorted(words)
    forms = sorted(set(words) | {word[:1].upper() + word[1:] for word in words})
    result = subprocess.run(
        ["hunspell", "-d", ",".join(dictionaries), "-l", "-i", "utf-8"],
        input="\n".join(forms) + "\n",
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    rejected = set(result.stdout.split())
    return {word for word in words if word not in rejected or word[:1].upper() + word[1:] not in rejected}


def audit(dictionary, corpus, accepts):
    """Return the dictionary words `accepts` rejects and the frequent corpus words it accepts that are missing.

    Args:
        dictionary (dict): The dictionary's words and frequencies
        corpus (dict): The corpus words and counts
        accepts (function): Return the words, of those given, that are valid
    Returns:
        tuple: The rejected dictionary words, then the missing corpus words, each most frequent first
    """
    rejected = sorted(set(dictionary) - accepts(dictionary), key=lambda word: -dictionary[word])
    frequent = {
        word
        for word, count in corpus.items()
        if count > MINIMUM_FREQUENCY and word not in dictionary and any(char.isalpha() for char in word)
    }
    missing = sorted(accepts(frequent), key=lambda word: -corpus[word])
    return rejected, missing


def main():
    script_path = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(description="Audit a built-in dictionary against a Hunspell dictionary")
    parser.add_argument("--language", required=True, help="the dictionary's language, such as it")
    parser.add_argument("--hunspell-dir", required=True, help="directory with the language's .aff / .dic files")
    parser.add_argument("--top", type=int, default=50, help="how many examples of each to show")
    args = parser.parse_args()

    resource = os.path.join(script_path, "..", "spellchecker", "resources", f"{args.language}.json.gz")
    with gzip.open(resource, "rt", encoding="utf-8") as fobj:
        dictionary = json.load(fobj)
    corpus_path = os.path.join(script_path, "data", f"{args.language}_full.json.gz")
    corpus = {}
    if os.path.exists(corpus_path):
        with gzip.open(corpus_path, "rt", encoding="utf-8") as fobj:
            corpus = json.load(fobj)
    names = sorted(name[:-4] for name in os.listdir(args.hunspell_dir) if name.endswith(".dic"))
    dictionaries = [os.path.join(args.hunspell_dir, name) for name in names]

    rejected, missing = audit(dictionary, corpus, lambda words: hunspell_accepts(words, dictionaries))
    total = sum(corpus.values()) or 1
    share = len(rejected) / len(dictionary)
    print(f"{args.language}: {len(dictionary):,} words; Hunspell rejects {len(rejected):,} ({share:.0%})")
    print(" ", " ".join(f"{word}:{dictionary[word]}" for word in rejected[: args.top]))
    share = sum(corpus[word] for word in missing) / total
    print(f"frequent corpus words Hunspell accepts that are missing: {len(missing):,} ({share:.1%} of the corpus)")
    print(" ", " ".join(f"{word}:{corpus[word]}" for word in missing[: args.top]))


if __name__ == "__main__":
    main()
