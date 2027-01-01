"""Extract the corpus words to keep in a dictionary besides its reference word list, checked with Hunspell.

Some reference word lists hold headwords only: the Spanish one has "tener" but not "tiene", no plurals and no "qué",
and the Italian one lacks "poliziotto" and "buongiorno". A corpus word above the minimum frequency, of two or more
letters, is kept when the language's Hunspell dictionaries accept it (any of them, so Spanish "tenés" and "cajuela"
count). Hunspell is used only to accept or reject each word: no part of its dictionaries is copied into the list.
The result, less the reference words, is written to scripts/data/<language>_hunspell.txt for build_dictionary.py.

Spanish (es) also keeps a word Hunspell rejects when Hunspell accepts its base and the word follows from that base
by one of two rules Hunspell does not cover:

* attached pronouns: the base is a verb form (an infinitive, a gerund, or a form ending in a vowel, "n", "d" or
  "mos") and the word is that form plus one or two pronouns ("permítame" is "permita" + "me"; "vámonos" is "vamos"
  + "nos", which drops the "s"). The word must carry the accent Spanish spelling requires: the stress stays on the
  verb, so a written accent appears when two or more syllables follow it ("permítame"), and not otherwise ("ponme")
* diminutives and superlatives: "-ito", "-cito", "-ecito" and "-ísimo" and their feminine and plural forms, after
  the base's final vowel ("gatito" from "gato", "pobrecito" from "pobre", "amiguito" from "amigo")

A word found only through a rule is left out when another accenting of it is a word Hunspell accepts ("exito" is
"éxito").

Dutch (nl): the Dutch Hunspell dictionary also accepts English ("like", "never") and accents used only for emphasis
("vóór", "zó"), so words in the English dictionary and words with accents that are not reference words are left out.

Hunspell dictionaries used, as shipped by LibreOffice (https://github.com/LibreOffice/dictionaries):

* es: RLA-ES 2.9 (GPL-3.0+, LGPL-3.0+ or MPL-1.1+), every regional variant (es/es_*.aff, es_*.dic)
* it: LibreItalia 2020.11.07 (GPL-3.0) (it_IT/it_IT.aff, it_IT.dic)
* nl: OpenTaal 2.20.21 (BSD-3-Clause or CC BY 3.0) (nl_NL/nl_NL.aff, nl_NL.dic)

Usage (needs the hunspell command; the directory holds the language's .aff / .dic files):
    python scripts/extract_hunspell_words.py --language es --hunspell-dir /path/to/es
"""

import argparse
import gzip
import json
import os
import subprocess
from datetime import date

from build_dictionary import MINIMUM_FREQUENCY

# the letters each build keeps (clean_spanish, clean_italian, clean_dutch), the reference list, and the dictionaries
LANGUAGES = {
    "es": ("abcdefghijklmnopqrstuvwxyzáéíóúüñ", "spanish.txt", "RLA-ES 2.9, every regional variant"),
    "it": ("abcdefghijklmnopqrstuvwxyzáéíóúüàèìòù", "italian.txt", "LibreItalia 2020.11.07"),
    "nl": ("abcdefghijklmnopqrstuvwxyz'áéíóúàèëïöüç", "dutch.txt", "OpenTaal 2.20.21"),
}
PRONOUNS = ["me", "te", "se", "nos", "os", "lo", "la", "le", "los", "las", "les"]
ENDINGS = [
    ("ecito", "ecita", "ecitos", "ecitas"),
    ("cito", "cita", "citos", "citas"),
    ("ito", "ita", "itos", "itas"),
    ("ísimo", "ísima", "ísimos", "ísimas"),
]
SHORT_IMPERATIVES = {"pon", "ten", "ven", "sal", "haz", "di", "ve", "da", "id", "ama", "oye", "lee", "usa"}
STRONG_VOWELS, WEAK_VOWELS = set("aeoáéíóú"), set("iuü")
UNACCENT = str.maketrans("áéíóú", "aeiou")
ACCENT = {"a": "á", "e": "é", "i": "í", "o": "ó", "u": "ú"}


def hunspell_accepts(words, dictionaries):
    """Return the words the hunspell dictionaries accept (any of them) as spelled."""
    result = subprocess.run(
        ["hunspell", "-d", ",".join(dictionaries), "-l", "-i", "utf-8"],
        input="\n".join(sorted(words)) + "\n",
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return set(words) - set(result.stdout.split())


def syllable_nuclei(word):
    """Return the index where each syllable's vowel group starts; two strong vowels together are two syllables."""
    starts, previous = [], None
    for idx, char in enumerate(word):
        if char not in STRONG_VOWELS | WEAK_VOWELS:
            previous = None
            continue
        if previous is None or (char in STRONG_VOWELS and previous in STRONG_VOWELS):
            starts.append(idx)
        previous = char
    return starts


def stressed_syllable(word):
    """Return which syllable is stressed.

    It is the one with a written accent, else the next to last if the word ends in a vowel, "n" or "s", else the last.
    """
    starts = syllable_nuclei(word)
    for num, start in enumerate(starts):
        end = starts[num + 1] if num + 1 < len(starts) else len(word)
        if any(char in "áéíóú" for char in word[start:end]):
            return num
    if word[-1] in "aeiouns":
        return max(len(starts) - 2, 0)
    return len(starts) - 1


def pronoun_spelling(base, word):
    """Return how `word` (`base` plus pronouns, with its accents removed) is written.

    None if the base has an accented "í" or "ú" (a hiatus such as "reír"), which is left to Hunspell.
    """
    if any(char in "íú" for char in base):
        return None
    stressed, starts = stressed_syllable(base), syllable_nuclei(word)
    if len(starts) - 1 - stressed < 2:
        return word
    end = starts[stressed + 1] if stressed + 1 < len(starts) else len(word)
    group = word[starts[stressed] : end]
    offset = next((num for num, char in enumerate(group) if char in "aeo"), None)
    if offset is None:
        offset = next(num for num, char in enumerate(group) if char in "iu")
    idx = starts[stressed] + offset
    return word[:idx] + ACCENT[word[idx]] + word[idx + 1 :]


def verb_like(base):
    """Whether a base can be a verb form that pronouns attach to."""
    if base in SHORT_IMPERATIVES:
        return True
    if base.endswith(("ar", "er", "ir")):
        return len(base) >= 4
    if base.endswith("mos"):
        return len(base) >= 5
    return base.endswith("ndo") or (len(base) >= 4 and (base[-1] in "aeiouáéóún" or base.endswith("d")))


def pronoun_bases(word):
    """Return the verb forms `word` can be, with one or two pronouns attached."""
    bases = set()
    for first in PRONOUNS:
        for second in ["", *PRONOUNS]:
            suffix = first + second
            if not word.endswith(suffix):
                continue
            stem = word[: -len(suffix)].translate(UNACCENT)
            bases.add(stem)
            if suffix.startswith(("nos", "se")):
                bases.add(stem + "s")  # vámonos: vamos + nos
            if suffix.startswith("os"):
                bases.add(stem + "d")  # sentaos: sentad + os
    return {base for base in bases if verb_like(base)}


def diminutive_bases(word):
    """Return the words `word` can be a diminutive or superlative of."""
    bases = set()
    for group in ENDINGS:
        for ending in group:
            if not word.endswith(ending) or len(word) - len(ending) < 2:
                continue
            stem = word[: -len(ending)]
            stems = {stem}
            if stem.endswith(("qu", "gu")):
                stems.add(stem[:-2] + ("c" if stem.endswith("qu") else "g"))  # poquito: poco; amiguito: amigo
            if stem.endswith("c"):
                stems.add(stem[:-1] + "z")  # lucecita: luz
            finals = ["os", "as", "es", "s"] if ending.endswith("s") else ["o", "a", "e", ""]
            bases |= {stem + final for stem in stems for final in finals}
    return {base for base in bases if len(base) >= 3}


def accepted_through_rules(words, accepted, dictionaries):
    """Return the words Hunspell rejects that follow from a base it accepts, by the pronoun or diminutive rules."""
    pronouns = {word: pronoun_bases(word) for word in words}
    diminutives = {word: diminutive_bases(word) for word in words}
    bases = set().union(*pronouns.values(), *diminutives.values())
    valid = hunspell_accepts(bases, dictionaries) if bases else set()
    found = set()
    for word in words:
        plain = word.translate(UNACCENT)
        if any(pronoun_spelling(base, plain) == word for base in pronouns[word] & valid) or diminutives[word] & valid:
            found.add(word)
    known = {}
    for word in accepted:
        known.setdefault(word.translate(UNACCENT), set()).add(word)
    return {word for word in found if not known.get(word.translate(UNACCENT), set()) - {word}}


def without_emphasis(words, reference):
    """Return the words without accents that are not in the reference list (Dutch "vóór", "zó" for emphasis)."""
    plain = set("abcdefghijklmnopqrstuvwxyz'")
    return {word for word in words if set(word) <= plain or word in reference}


def main():
    script_path = os.path.dirname(os.path.abspath(__file__))
    data_path = os.path.join(script_path, "data")
    parser = argparse.ArgumentParser(
        description="Extract the corpus words to keep in a dictionary, checked with Hunspell"
    )
    parser.add_argument("--language", required=True, choices=sorted(LANGUAGES), help="the dictionary's language")
    parser.add_argument("--hunspell-dir", required=True, help="directory with the language's .aff / .dic files")
    parser.add_argument("--output", help="where to write the list (default: scripts/data/<language>_hunspell.txt)")
    args = parser.parse_args()
    letters, reference_name, source = LANGUAGES[args.language]
    output = args.output or os.path.join(data_path, f"{args.language}_hunspell.txt")

    with gzip.open(os.path.join(data_path, f"{args.language}_full.json.gz"), "rt", encoding="utf-8") as fobj:
        word_counts = json.load(fobj)
    with open(os.path.join(data_path, "levidromelist-dicts", reference_name), encoding="utf-8") as fobj:
        reference = {line.strip().lower() for line in fobj}
    names = sorted(name[:-4] for name in os.listdir(args.hunspell_dir) if name.endswith(".dic"))
    dictionaries = [os.path.join(args.hunspell_dir, name) for name in names]

    words = {
        word
        for word, count in word_counts.items()
        if count > MINIMUM_FREQUENCY and len(word) > 1 and set(word) <= set(letters)
    }
    accepted = hunspell_accepts(words, dictionaries)
    by_rules = accepted_through_rules(words - accepted, accepted, dictionaries) if args.language == "es" else set()
    kept = (accepted | by_rules) - reference
    if args.language == "nl":
        english = os.path.join(script_path, "..", "spellchecker", "resources", "en.json.gz")
        with gzip.open(english, "rt", encoding="utf-8") as fobj:
            kept = without_emphasis(kept - set(json.load(fobj)), reference)
    print(f"{len(words)} words; {len(accepted)} accepted by hunspell, {len(by_rules)} through a rule; {len(kept)} kept")

    with open(output, "w", encoding="utf-8") as fobj:
        fobj.write(
            f"# Corpus words kept in the dictionary besides the reference word list; read by build_dictionary.py.\n"
            f"# Generated by scripts/extract_hunspell_words.py on {date.today().isoformat()} from\n"
            f"# scripts/data/{args.language}_full.json.gz: words accepted by the Hunspell dictionaries ({source},\n"
            "# as shipped by LibreOffice); Hunspell was used only to accept or reject each word. See the script.\n"
        )
        fobj.writelines(f"{word}\n" for word in sorted(kept))


if __name__ == "__main__":
    main()
