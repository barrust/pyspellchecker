"""Compare the sorted-list search used for edit distances above 2 with a trie.

Desc:   pyspellchecker searches for words more than two edits away by walking the sorted dictionary
        (spellchecker/_search.py). This script keeps a trie (prefix tree) version of the same search as a
        reference and reports, for each language: the time and memory to build each structure, and the
        best-of-N time to search a set of words at distances 2-4. It also checks that both return exactly
        the same matches. It documents why the sorted list was chosen; re-run it if the search changes.
Usage:  python scripts/benchmark_search.py [--path DIR] [--repeats N] [--languages en de ...]
"""

import argparse
import sys
import time
import tracemalloc
from pathlib import Path

WORDS = {
    "en": ["thw", "korrectud", "enviromnetall", "qzxwvkjq", "inconvient", "acommodtaion", "pneumonoultramicroscopicz"],
    "de": ["schmetterlnig", "kranknehaus", "qzxwvkjq", "donaudampfschifffahrt"],
}
DEFAULT_WORDS = ["korrectud", "qzxwvkjq", "inconvient"]
_END = ""


def build_trie(words):
    """Build a nested-dict trie; `_END` marks the node where a word ends."""
    root = {}
    for word in words:
        if not word:
            continue
        node = root
        for char in word:
            node = node.setdefault(char, {})
        node[_END] = word
    return root


def search_trie(trie, word, max_distance):
    """Find words within `max_distance` (unrestricted Damerau-Levenshtein) by walking the trie."""
    n = len(word)
    results = {}
    rows = [list(range(n + 1))]
    last_row = {}

    def visit(node, char):
        i = len(rows)
        prev = rows[-1]
        row = [i]
        last_col = 0
        for j in range(1, n + 1):
            word_char = word[j - 1]
            k = last_row.get(word_char, 0)
            col = last_col
            if word_char == char:
                value = prev[j - 1]
                last_col = j
            else:
                value = prev[j - 1] + 1
            value = min(value, prev[j] + 1, row[j - 1] + 1)
            if k and col:
                value = min(value, rows[k - 1][col - 1] + (i - k - 1) + 1 + (j - col - 1))
            row.append(value)
        if _END in node and row[n] <= max_distance:
            results[node[_END]] = row[n]
        if min(row) > max_distance:
            return
        rows.append(row)
        saved = last_row.get(char)
        last_row[char] = i
        for child_char, child in node.items():
            if child_char != _END:
                visit(child, child_char)
        if saved is None:
            del last_row[char]
        else:
            last_row[char] = saved
        rows.pop()

    for char, child in trie.items():
        if char != _END:
            visit(child, char)
    return results


def _measure_build(func, words, repeats):
    """Return the best build time and the memory held by the result."""
    times = []
    for _ in range(repeats):
        start = time.perf_counter()
        func(words)
        times.append(time.perf_counter() - start)
    tracemalloc.start()
    structure = func(words)
    memory = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    return min(times), memory, structure


def _measure_search(func, structure, words, distance, repeats):
    """Return the best time to search all `words` and the results."""
    times = []
    results = None
    for _ in range(repeats):
        start = time.perf_counter()
        results = [func(structure, word, distance) for word in words]
        times.append(time.perf_counter() - start)
    return min(times), results


def _parse_args():
    """Parse arguments for command-line usage."""
    parser = argparse.ArgumentParser(description="Compare the sorted-list search with a trie")
    parser.add_argument(
        "--path",
        default=str(Path(__file__).resolve().parent.parent),
        help="directory containing the spellchecker package to benchmark (default: this checkout)",
    )
    parser.add_argument("--repeats", type=int, default=5, help="runs per measurement; the best is reported")
    parser.add_argument("--languages", nargs="+", default=["en", "de"], help="dictionaries to test")
    return parser.parse_args()


def main():
    """Run the comparison and print the results."""
    args = _parse_args()
    sys.path.insert(0, args.path)
    from spellchecker import SpellChecker, __version__
    from spellchecker._search import search, sorted_words

    print(f"pyspellchecker {__version__}, Python {sys.version.split()[0]}, best of {args.repeats}")
    for language in args.languages:
        dictionary = list(SpellChecker(language=language).word_frequency.dictionary)
        words = WORDS.get(language, DEFAULT_WORDS)
        sorted_time, sorted_memory, ordered = _measure_build(sorted_words, dictionary, args.repeats)
        trie_time, trie_memory, trie = _measure_build(build_trie, dictionary, args.repeats)
        print(f"\n{language}: {len(dictionary)} words; searching {len(words)} words")
        print(f"  build   sorted list {sorted_time * 1e3:8.1f} ms {sorted_memory / 1e6:7.1f} MB")
        print(f"          trie        {trie_time * 1e3:8.1f} ms {trie_memory / 1e6:7.1f} MB")
        for distance in (2, 3, 4):
            sorted_search, sorted_results = _measure_search(search, ordered, words, distance, args.repeats)
            trie_search, trie_results = _measure_search(search_trie, trie, words, distance, args.repeats)
            same = "same results" if sorted_results == trie_results else "RESULTS DIFFER"
            print(
                f"  d={distance}     sorted list {sorted_search * 1e3:8.1f} ms   trie {trie_search * 1e3:8.1f} ms"
                f"   sorted/trie {sorted_search / trie_search:4.2f}x   {same}"
            )


if __name__ == "__main__":
    main()
