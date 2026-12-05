"""Bounded edit-distance search over a dictionary trie.

Generating every string within N edits of a word grows by a factor of several hundred per edit, which makes
distances above 2 impractical. Walking a trie of the dictionary instead, and abandoning a branch as soon as it
cannot come within the maximum distance, keeps the cost bounded by the size of the dictionary.

Distances are unrestricted Damerau-Levenshtein distances (insertions, deletions, substitutions and adjacent
transpositions, where an edit may touch letters that were already edited), which is what chaining
`edit_distance_1` produces.
"""

from collections.abc import Iterable

_END = ""  # key holding the complete word at the node where it ends; never a real character


def build_trie(words: Iterable[str]) -> dict:
    """Build a nested-dict trie of the words.

    Args:
        words (list): The words to add

    Returns:
        dict: The root node; each node maps a character to its child node, and `_END` to the word ending there
    """
    root: dict = {}
    for word in words:
        node = root
        for char in word:
            node = node.setdefault(char, {})
        node[_END] = word
    return root


def search(trie: dict, word: str, max_distance: int) -> dict[str, int]:
    """Find the dictionary words within `max_distance` edits of `word`.

    Uses the Lowrance-Wagner recurrence for unrestricted Damerau-Levenshtein distance, computing one row of the
    distance matrix per trie character along the current path.

    Args:
        trie (dict): The trie from `build_trie`
        word (str): The (already normalized) word to search for
        max_distance (int): The maximum edit distance

    Returns:
        dict: The matching dictionary words mapped to their edit distance
    """
    n = len(word)
    results: dict[str, int] = {}
    rows = [list(range(n + 1))]  # rows[i]: distances after the i-th character on the path
    last_row: dict[str, int] = {}  # character -> last path row (1-based) holding that character

    def visit(node: dict, char: str) -> None:
        i = len(rows)
        prev = rows[-1]
        row = [i]
        last_col = 0  # last column j where word[j - 1] == char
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
            if k and col:  # transposition, possibly with letters in between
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
