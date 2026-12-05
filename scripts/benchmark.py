"""Time pyspellchecker's main operations.

Desc:   Runs each scenario several times and prints the best time in seconds along with a
        short checksum of the result. To compare two builds, run the script against each
        one alternately (``--path``) and check that the checksums match.
Usage:  python scripts/benchmark.py [--path DIR] [--repeats N] [--only NAME ...]
"""

import argparse
import hashlib
import sys
import time
from pathlib import Path

TEXT = (
    "The quick brown fox jumpd over the lazzy dog while the speling checker "
    "tried to korrect evrything it saw in teh documnt, includng nubmers like 3.14 and 42. "
) * 200
EDIT_DISTANCE_1 = ["speling", "korrect", "teh", "documnt", "includng", "lazzy", "jumpd", "evrything", "recieve"]
EDIT_DISTANCE_2 = ["korrectud", "bycycle", "inconvient", "arrainged", "peotryy", "sumarise", "occurrance"]
NO_MATCH = ["qzxwvkjq", "xxyyzzqqww", "pneumonoultramicroscopicz"]
# need exactly three edits: no candidates at distance 2
EDIT_DISTANCE_3 = ["enviromnetall", "woderfiing", "agrnaddaughtger", "xommuanty", "rpeebqtedly"]


def _best_of(func, repeats):
    """Run `func` `repeats` times and return the fastest time and the last result."""
    times = []
    result = None
    for _ in range(repeats):
        start = time.perf_counter()
        result = func()
        times.append(time.perf_counter() - start)
    return min(times), result


def _checksum(obj):
    """Return a short, order-independent hash of a result."""

    def normalize(value):
        if isinstance(value, set):
            return sorted(normalize(v) for v in value)
        if isinstance(value, (list, tuple)):
            return [normalize(v) for v in value]
        return value

    return hashlib.sha256(repr(normalize(obj)).encode()).hexdigest()[:12]


def _scenarios(spell_checker_cls):
    """Return the benchmark scenarios as (name, function, repeat divisor) tuples."""
    spell = spell_checker_cls()
    spell_d1 = spell_checker_cls(distance=1)
    spell_d3 = spell_checker_cls(distance=3)
    words = list(spell.split_words(TEXT))

    def load_all():
        wf = spell_checker_cls(language=spell_checker_cls.languages()).word_frequency
        return wf.total_words, wf.unique_words, wf.longest_word_length, sorted(wf.letters)

    return [
        ("init_en", lambda: spell_checker_cls().word_frequency.total_words, 1),
        ("init_all_languages", load_all, 2),
        ("split_words", lambda: list(spell.split_words(TEXT)), 1),
        ("known", lambda: spell.known(words), 1),
        ("unknown", lambda: spell.unknown(words), 1),
        ("correction_ed1", lambda: [spell.correction(w) for w in EDIT_DISTANCE_1], 1),
        ("correction_ed2", lambda: [spell.correction(w) for w in EDIT_DISTANCE_2], 1),
        ("candidates_no_match", lambda: [spell.candidates(w) for w in NO_MATCH], 1),
        ("edit_distance_2", lambda: len(spell.edit_distance_2("speling")), 1),
        ("correction_distance_1", lambda: [spell_d1.correction(w) for w in EDIT_DISTANCE_1 + EDIT_DISTANCE_2], 1),
        # distance 3: the first correction includes loading the dictionary and preparing the sorted word list
        ("first_correction_d3", lambda: spell_checker_cls(distance=3).correction(EDIT_DISTANCE_3[0]), 1),
        ("correction_d3_ed1", lambda: [spell_d3.correction(w) for w in EDIT_DISTANCE_1], 1),
        ("correction_d3_ed3", lambda: [spell_d3.correction(w) for w in EDIT_DISTANCE_3], 1),
        ("candidates_d3_no_match", lambda: [spell_d3.candidates(w) for w in NO_MATCH], 1),
    ]


def _parse_args():
    """Parse arguments for command-line usage."""
    parser = argparse.ArgumentParser(description="Time pyspellchecker's main operations")
    parser.add_argument(
        "--path",
        default=str(Path(__file__).resolve().parent.parent),
        help="directory containing the spellchecker package to benchmark (default: this checkout)",
    )
    parser.add_argument("--repeats", type=int, default=5, help="runs per scenario; the best is reported")
    parser.add_argument("--only", nargs="+", metavar="NAME", help="run only these scenarios")
    return parser.parse_args()


def main():
    """Run the benchmarks and print the results."""
    args = _parse_args()
    sys.path.insert(0, args.path)
    from spellchecker import SpellChecker, __version__

    print(f"pyspellchecker {__version__}, Python {sys.version.split()[0]}, best of {args.repeats}")
    for name, func, divisor in _scenarios(SpellChecker):
        if args.only and name not in args.only:
            continue
        seconds, result = _best_of(func, max(1, args.repeats // divisor))
        print(f"{name:22s} {seconds:9.4f}s  {_checksum(result)}")


if __name__ == "__main__":
    main()
