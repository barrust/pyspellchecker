"""Bounded edit-distance search over the sorted dictionary.

Generating every string within N edits of a word grows by a factor of several hundred per edit, which makes
distances above 2 impractical. Instead, this module walks the dictionary words in sorted order and computes each
word's edit distance to the query one row (one dictionary-word character) at a time:

* consecutive sorted words share prefixes, so the rows already computed for the shared prefix are reused
* when every value in a row exceeds the maximum distance, no word starting with that prefix can match, and the
  whole block of words with that prefix is skipped with a binary search

Why a sorted list and not a trie: a trie (prefix tree) gives the same prefix sharing and pruning, and is what
this search started as. Measured with ``scripts/benchmark_search.py`` on Python 3.10, 3.12 and 3.14 (Apple M4
Pro, English and German), searching the sorted list ranged from 20% slower than the trie (Python 3.10) to 8%
faster (Python 3.14). Building the trie took 84-279 ms and held 71-164 MB of memory for the life of the spell
checker, while sorting the words takes 4-11 ms and 1.4-2.9 MB. The trie only pays back its build time after
dozens of searches, if at all, and never gives the memory back, so the sorted list is used.

Distances are unrestricted Damerau-Levenshtein distances (insertions, deletions, substitutions and adjacent
transpositions, where an edit may touch letters that were already edited), which is what chaining
`edit_distance_1` produces.
"""

import bisect
from collections.abc import Iterable

_MAX_CHAR = "\U0010ffff"  # sorts after every character, so prefix + _MAX_CHAR sorts after all words with prefix


def sorted_words(words: Iterable[str]) -> list[str]:
    """Return the non-empty words in sorted order, ready for `search`.

    Args:
        words (list): The dictionary words

    Returns:
        list(str): The sorted words
    """
    return sorted(word for word in words if word)


def search(words: list[str], word: str, max_distance: int) -> dict[str, int]:
    """Find the dictionary words within `max_distance` edits of `word`.

    Uses the Lowrance-Wagner recurrence for unrestricted Damerau-Levenshtein distance, computing one row of the
    distance matrix per character of each dictionary word.

    Args:
        words (list): The sorted dictionary words from `sorted_words`
        word (str): The (already normalized) word to search for
        max_distance (int): The maximum edit distance

    Returns:
        dict: The matching dictionary words mapped to their edit distance
    """
    n = len(word)
    results: dict[str, int] = {}
    columns: dict[str, list[int]] = {}  # character -> the columns (1-based) where it appears in `word`
    for j, char in enumerate(word, 1):
        columns.setdefault(char, []).append(j)
    rows = [list(range(n + 1))]  # rows[i]: distances after the first i characters of `path`
    # last_rows[i][j]: the last row (1-based, at most i) whose character is word[j - 1], or 0
    last_rows = [[0] * (n + 1)]
    path = ""  # the dictionary-word prefix that `rows` was computed for
    i = 0
    total = len(words)
    while i < total:
        candidate = words[i]
        common = 0
        limit = min(len(candidate), len(path))
        while common < limit and candidate[common] == path[common]:
            common += 1
        del rows[common + 1 :]
        del last_rows[common + 1 :]
        path = path[:common]

        pruned = False
        for depth in range(common, len(candidate)):
            char = candidate[depth]
            row_index = depth + 1
            prev = rows[-1]
            last_row = last_rows[-1]
            row = [row_index]
            last_col = 0  # last column j where word[j - 1] == char
            for j in range(1, n + 1):
                k = last_row[j]
                col = last_col
                if word[j - 1] == char:
                    value = prev[j - 1]
                    last_col = j
                else:
                    value = prev[j - 1] + 1
                value = min(value, prev[j] + 1, row[j - 1] + 1)
                if k and col:  # transposition, possibly with letters in between
                    value = min(value, rows[k - 1][col - 1] + (row_index - k - 1) + 1 + (j - col - 1))
                row.append(value)
            rows.append(row)
            if char in columns:
                last_row = last_row[:]
                for j in columns[char]:
                    last_row[j] = row_index
            last_rows.append(last_row)
            path += char
            if min(row) > max_distance:
                i = bisect.bisect_right(words, path + _MAX_CHAR, i)
                pruned = True
                break
        if pruned:
            continue
        if rows[-1][n] <= max_distance:
            results[candidate] = rows[-1][n]
        i += 1
    return results
