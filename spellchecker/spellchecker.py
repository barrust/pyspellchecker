"""A simple, intuitive spell checker.

Based on the post by Peter Norvig: https://norvig.com/spell-correct.html
"""

import gzip
import json
import pkgutil
import string
import typing
import unicodedata
from collections import Counter
from collections.abc import Iterable

from spellchecker._search import search, sorted_words
from spellchecker.utils import KeyT, PathOrStr, _parse_into_words, ensure_unicode, load_file, write_file


class SpellChecker:
    """A simple spell checker based on the work by Peter Norvig.

    See https://norvig.com/spell-correct.html for the algorithm.

    Args:
        language (str): The language of the dictionary to load or None for no dictionary. Supported languages are \
            `en`, `es`, `it`, `de`, `fr`, `pt`, `ru`, `ar`, `lv`, `eu`, `nl` and `fa`. Defaults to `en`. A list \
            of languages may be provided and all languages will be loaded.
        local_dictionary (str): The path to a locally stored word frequency dictionary; if provided, no language \
            will be loaded.
        distance (int): The edit distance to use. Defaults to 2.
        tokenizer (function): The function used to split text into words. Defaults to a regex that keeps \
            apostrophes within words.
        case_sensitive (bool): Flag to use a case sensitive dictionary or not, only available when not using a \
            language dictionary.
        letters_per_edit (int): Limit distances above 2 to one edit per this many letters of the word being \
            corrected (never below 2), so short words are not matched to unrelated words. Defaults to 3; None \
            disables the limit.
        max_word_length (int): Words longer than this are not spell checked: they are left out of `known` and \
            `unknown` and returned unchanged by `correction`. Defaults to None, meaning the longest dictionary \
            word plus `distance` (at least 3), beyond which no correction is possible.

    Note:
        Using a case sensitive dictionary can be slow to correct words.

    Raises:
        ValueError: If the provided language dictionary does not exist, if case_sensitive is True with a language \
            dictionary, or if both language and local_dictionary are specified.
    """

    __slots__ = [
        "_distance",
        "_word_frequency",
        "_tokenizer",
        "_case_sensitive",
        "_letters_per_edit",
        "_max_word_length",
    ]

    def __init__(
        self,
        language: str | typing.Iterable[str] | None = "en",
        local_dictionary: PathOrStr | None = None,
        distance: int = 2,
        tokenizer: typing.Callable[[str], typing.Iterable[str]] | None = None,
        case_sensitive: bool = False,
        letters_per_edit: int | None = 3,
        max_word_length: int | None = None,
    ) -> None:
        self._distance = 2  # default
        self.distance = distance  # use the setter value check
        self._letters_per_edit: int | None = None
        self.letters_per_edit = letters_per_edit
        self._max_word_length: int | None = None
        self.max_word_length = max_word_length

        if tokenizer:
            self._tokenizer = tokenizer
        else:
            self._tokenizer = _parse_into_words

        if language is not None and local_dictionary is not None:
            raise ValueError("Cannot specify both 'language' and 'local_dictionary'. Choose one.")

        if language is not None and case_sensitive:
            raise ValueError("case_sensitive can only be True when not using a language dictionary.")

        self._case_sensitive = case_sensitive if not language else False
        self._word_frequency = WordFrequency(self._tokenizer, self._case_sensitive)

        if local_dictionary:
            self._word_frequency.load_dictionary(local_dictionary)
        elif language:
            if not isinstance(language, Iterable) or isinstance(language, KeyT):
                language = [language]
            for lang in language:
                filename = f"resources/{lang.lower()}.json.gz"
                try:
                    json_open = pkgutil.get_data("spellchecker", filename)
                except FileNotFoundError as exc:
                    msg = f"The provided dictionary language ({lang.lower()}) does not exist!"
                    raise ValueError(msg) from exc
                if json_open:
                    lang_dict = json.loads(gzip.decompress(json_open).decode("utf-8"))
                self._word_frequency.load_json(lang_dict)

    def __contains__(self, key: KeyT) -> bool:
        """Return True if the word is in the dictionary."""
        key = ensure_unicode(key)
        return key in self._word_frequency

    def __getitem__(self, key: KeyT) -> int:
        """Return the number of times the word appears in the dictionary."""
        key = ensure_unicode(key)
        return self._word_frequency[key]

    def __iter__(self) -> typing.Generator[str, None, None]:
        """Iterate over the words in the dictionary."""
        yield from self._word_frequency.dictionary

    @classmethod
    def languages(cls) -> typing.Iterable[str]:
        """Return the official languages supported by the library.

        Returns:
            list(str): The language codes
        """
        return ["en", "es", "fr", "it", "pt", "de", "ru", "ar", "lv", "eu", "nl", "fa"]

    @property
    def word_frequency(self) -> "WordFrequency":
        """WordFrequency: An encapsulation of the word frequency `dictionary`.

        Note:
            Not settable
        """
        return self._word_frequency

    @property
    def distance(self) -> int:
        """int: The maximum edit distance to calculate.

        Note:
            Any positive integer; an invalid value is ignored and the current distance is kept. Distances above 2
            search the sorted dictionary instead of generating every string within `distance` edits.
        """
        return self._distance

    @distance.setter
    def distance(self, val: int) -> None:
        """Set the distance parameter."""
        tmp = self._distance
        try:
            if int(val) > 0:
                tmp = int(val)
        except (ValueError, TypeError):
            pass
        self._distance = tmp

    @property
    def letters_per_edit(self) -> int | None:
        """int: Allow one edit per this many letters of a word for distances above 2; None for no limit.

        Note:
            The limit never goes below an edit distance of 2
        """
        return self._letters_per_edit

    @letters_per_edit.setter
    def letters_per_edit(self, val: int | None) -> None:
        """Set the letters per edit limit.

        Raises:
            ValueError: If the value is not a positive integer or None
        """
        if val is not None and (isinstance(val, bool) or not isinstance(val, int) or val < 1):
            raise ValueError(f"letters_per_edit must be a positive integer or None, not {val!r}")
        self._letters_per_edit = val

    @property
    def max_word_length(self) -> int:
        """int: The longest word that is spell checked.

        Note:
            Unless set explicitly, this is the longest dictionary word plus `distance`, or plus 3 for distances
            below 3; set it to None to return to that default
        """
        if self._max_word_length is not None:
            return self._max_word_length
        return self._word_frequency.longest_word_length + max(3, self._distance)

    @max_word_length.setter
    def max_word_length(self, val: int | None) -> None:
        """Set the longest word that is spell checked.

        Raises:
            ValueError: If the value is not a positive integer or None
        """
        if val is not None and (isinstance(val, bool) or not isinstance(val, int) or val < 1):
            raise ValueError(f"max_word_length must be a positive integer or None, not {val!r}")
        self._max_word_length = val

    def max_distance(self, word: KeyT) -> int:
        """Return the largest edit distance searched for `word`.

        Args:
            word (str): The word to correct

        Returns:
            int: `distance`, limited by `letters_per_edit` when `distance` is above 2
        """
        if self._distance <= 2 or self._letters_per_edit is None:
            return self._distance
        return min(self._distance, max(2, len(ensure_unicode(word)) // self._letters_per_edit))

    def split_words(self, text: KeyT) -> typing.Iterable[str]:
        """Split text into individual `words` using the tokenizer.

        Args:
            text (str): The text to split into individual words

        Returns:
            list(str): A listing of all words in the provided text
        """
        text = ensure_unicode(text)
        return self._tokenizer(text)

    def export(self, filepath: PathOrStr, encoding: str = "utf-8", gzipped: bool = True) -> None:
        """Export the word frequency list for import in the future.

        Args:
           filepath (str): The filepath to the exported dictionary
           encoding (str): The encoding of the resulting output
           gzipped (bool): Whether to gzip the dictionary or not
        """
        data = json.dumps(self.word_frequency.dictionary, sort_keys=True)
        write_file(filepath, encoding, gzipped, data)

    def word_usage_frequency(self, word: KeyT, total_words: int | None = None) -> float:
        """Calculate the frequency of the `word` across the entire dictionary.

        Args:
            word (str): The word for which the word probability is calculated
            total_words (int): The total number of words to use in the calculation; \
                use the default for using the whole word frequency

        Returns:
            float: The probability that the word is the correct word
        """
        if not total_words:
            total_words = self._word_frequency.total_words
        return self._word_frequency[word] / total_words

    def correction(self, word: KeyT) -> str | None:
        """Return the most probable correct spelling for the word.

        Args:
            word (str): The word to correct

        Returns:
            str: The most likely candidate or None if no correction is present
        """
        word = ensure_unicode(word)
        candidates = self.candidates(word)
        if not candidates:
            return None
        # Prefer exact matches with incorrect diacritics
        word_no_accents = self._remove_diacritics(word if self._case_sensitive else word.lower())
        diacritics_candidates = [c for c in candidates if self._remove_diacritics(c) == word_no_accents]
        if diacritics_candidates:
            return max(diacritics_candidates, key=self.__getitem__)
        return max(candidates, key=self.__getitem__)

    def candidates(self, word: KeyT) -> set[str] | None:
        """Generate possible spelling corrections for the word.

        Candidates are searched up to the configured edit distance, stopping at the first distance with matches.

        Args:
            word (str): The word for which to calculate candidate spellings

        Returns:
            set: The set of words that are possible candidates or None if there are no candidates
        """
        word = ensure_unicode(word)
        if self.known([word]):  # short-cut if word is correct already
            return {word}

        if not self._check_if_should_check(word):
            return {word}

        # get edit distance 1...
        res = list(self.edit_distance_1(word))
        tmp = self.known(res)
        if tmp:
            return tmp
        # if still not found, use the edit distance 1 to calc edit distance 2
        if self._distance == 2:
            tmp = self.known(list(self.__edit_distance_alt(res)))
            if tmp:
                return tmp
        elif self._distance > 2:
            return self._candidates_beyond_one(word)
        return None

    def _candidates_beyond_one(self, word: str) -> set[str] | None:
        """Search the sorted dictionary for the closest words between 2 and `distance` edits away.

        Args:
            word (str): The word, with no known words at edit distance 1

        Returns:
            set: The known words at the smallest distance found, or None if there are none
        """
        word = word if self._case_sensitive else word.lower()
        for max_distance in range(2, self.max_distance(word) + 1):
            found = self._word_frequency._search(word, max_distance)
            tmp = {w for w in found if self._check_if_should_check(w)}
            if tmp:
                return tmp
        return None

    def known(self, words: typing.Iterable[KeyT]) -> set[str]:
        """Return the subset of `words` that appear in the dictionary.

        Args:
            words (list): List of words to determine which are in the corpus

        Returns:
            set: The set of those words from the input that are in the corpus
        """
        tmp_words = [ensure_unicode(w) for w in words]
        tmp = [w if self._case_sensitive else w.lower() for w in tmp_words]
        return {w for w in tmp if w in self._word_frequency.dictionary and self._check_if_should_check(w)}

    def unknown(self, words: typing.Iterable[KeyT]) -> set[str]:
        """Return the subset of `words` that do not appear in the dictionary.

        Args:
            words (list): List of words to determine which are not in the corpus

        Returns:
            set: The set of those words from the input that are not in the corpus
        """
        tmp_words = [ensure_unicode(w) for w in words]
        tmp = [w if self._case_sensitive else w.lower() for w in tmp_words if self._check_if_should_check(w)]
        return {w for w in tmp if w not in self._word_frequency.dictionary}

    def edit_distance_1(self, word: KeyT) -> set[str]:
        """Compute all strings one edit away from `word`, using only the letters in the corpus.

        Args:
            word (str): The word for which to calculate the edit distance

        Returns:
            set: The set of strings that are edit distance one from the provided word
        """
        tmp_word = ensure_unicode(word).lower() if not self._case_sensitive else ensure_unicode(word)
        if self._check_if_should_check(tmp_word) is False:
            return {tmp_word}
        letters = self._word_frequency.letters
        splits = [(tmp_word[:i], tmp_word[i:]) for i in range(len(tmp_word) + 1)]
        deletes = [L + R[1:] for L, R in splits if R]
        transposes = [L + R[1] + R[0] + R[2:] for L, R in splits if len(R) > 1]
        replaces = [L + c + R[1:] for L, R in splits if R for c in letters]
        inserts = [L + c + R for L, R in splits for c in letters]
        return set(deletes + transposes + replaces + inserts)

    def edit_distance_2(self, word: KeyT) -> list[str]:
        """Compute all strings two edits away from `word`, using only the letters in the corpus.

        Args:
            word (str): The word for which to calculate the edit distance

        Returns:
            list: The strings that are edit distance two from the provided word; may contain duplicates
        """
        word = ensure_unicode(word).lower() if not self._case_sensitive else ensure_unicode(word)
        return [e2 for e1 in self.edit_distance_1(word) for e2 in self.edit_distance_1(e1)]

    def __edit_distance_alt(self, words: typing.Iterable[KeyT]) -> list[str]:
        """Compute the known words one edit away from any of `words`.

        Args:
            words (list): The words for which to calculate the edit distance

        Returns:
            list: The known words that are one edit away from any of the provided words
        """
        tmp_words = [ensure_unicode(w) for w in words]
        tmp = [w if self._case_sensitive else w.lower() for w in tmp_words if self._check_if_should_check(w)]
        # edit_distance_1 already returns normalized strings, so intersect them with the dictionary directly
        # instead of passing each one through known(); only the few matches need the slower checks
        dictionary = self._word_frequency.dictionary.keys()
        return [e2 for e1 in tmp for e2 in self.edit_distance_1(e1) & dictionary if self._check_if_should_check(e2)]

    def _remove_diacritics(self, input_str: KeyT) -> str:
        """Remove diacritics from the input string.

        Args:
            input_str (str): The string from which to remove diacritics

        Returns:
            str: The string with diacritics removed
        """
        nfkd_form = unicodedata.normalize("NFKD", ensure_unicode(input_str))
        return "".join([c for c in nfkd_form if not unicodedata.combining(c)])

    def _check_if_should_check(self, word: str) -> bool:
        if len(word) == 1 and word in string.punctuation:
            return False
        if len(word) > self.max_word_length:
            return False
        # these words pass the float(word) check so this will bypass that issue (#125)
        if word.lower() in ("nan", "inf", "infinity"):
            return True
        try:  # check if it is a number (int, float, etc)
            float(word)
            return False
        except ValueError:
            pass

        return True


class WordFrequency:
    """Store the `dictionary` as a word frequency list.

    Several methods are provided to load the data and update it over time.

    Args:
        tokenizer (function): The function used to split text into words
        case_sensitive (bool): Flag to use a case sensitive dictionary or not
    """

    __slots__ = [
        "_dictionary",
        "_total_words",
        "_unique_words",
        "_letters",
        "_tokenizer",
        "_case_sensitive",
        "_longest_word_length",
        "_sorted_words",
        "_sorted_size",
    ]

    def __init__(
        self,
        tokenizer: typing.Callable[[str], typing.Iterable[str]] | None = None,
        case_sensitive: bool = False,
    ) -> None:
        self._dictionary: typing.Counter = Counter()
        self._total_words = 0
        self._unique_words = 0
        self._letters: set[str] = set()
        self._case_sensitive = case_sensitive
        self._longest_word_length = 0
        self._sorted_words: list[str] | None = None
        self._sorted_size = 0

        self._tokenizer = _parse_into_words
        if tokenizer is not None:
            self._tokenizer = tokenizer  # type:  ignore

    def __contains__(self, key: KeyT) -> bool:
        """Return True if the word is in the dictionary."""
        key = ensure_unicode(key)
        key = key if self._case_sensitive else key.lower()
        return key in self._dictionary

    def __getitem__(self, key: KeyT) -> int:
        """Return the number of times the word appears in the dictionary."""
        key = ensure_unicode(key)
        key = key if self._case_sensitive else key.lower()
        return self._dictionary[key]

    def __iter__(self) -> typing.Generator[str, None, None]:
        """Iterate over the words in the dictionary."""
        yield from self._dictionary

    def pop(self, key: KeyT, default: int | None = None) -> int | None:
        """Remove the key and return the associated value, or default if not found.

        Args:
            key (str): The key to remove
            default (obj): The value to return if key is not present

        Returns:
            int | None: Returns the number of instances of key, or None if not in the dictionary
        """
        key = ensure_unicode(key)
        key = key if self._case_sensitive else key.lower()
        if key not in self._dictionary:
            return default
        value = self._dictionary.pop(key)
        self._update_dictionary()
        return value

    @property
    def dictionary(self) -> dict[str, int]:
        """Counter: A counting dictionary of all words in the corpus and the number of times each has been seen.

        Note:
            Not settable
        """
        return self._dictionary

    @property
    def total_words(self) -> int:
        """int: The sum of all word occurrences in the word frequency dictionary.

        Note:
            Not settable
        """
        return self._total_words

    @property
    def unique_words(self) -> int:
        """int: The total number of unique words in the word frequency list.

        Note:
            Not settable
        """
        return self._unique_words

    @property
    def letters(self) -> set[str]:
        """set: The listing of all letters found within the corpus.

        Note:
            Not settable
        """
        return self._letters

    @property
    def longest_word_length(self) -> int:
        """int: The longest word length in the dictionary.

        Note:
            Not settable
        """
        return self._longest_word_length

    def tokenize(self, text: KeyT) -> typing.Iterator[str]:
        """Tokenize the provided string object into individual words.

        Args:
            text (str): The string object to tokenize

        Yields:
            str: The next `word` in the tokenized string

        Note:
            This is the same as the `spellchecker.split_words()` unless a tokenizer function was provided.
        """
        tmp_text = ensure_unicode(text)
        for word in self._tokenizer(tmp_text):
            yield word if self._case_sensitive else word.lower()

    def keys(self) -> typing.Iterator[str]:
        """Iterate over the keys of the dictionary.

        Yields:
            str: The next key in the dictionary

        Note:
            This is the same as `words()`
        """
        yield from self._dictionary.keys()

    def words(self) -> typing.Iterator[str]:
        """Iterate over the words in the dictionary.

        Yields:
            str: The next word in the dictionary

        Note:
            This is the same as `keys()`
        """
        yield from self._dictionary.keys()

    def items(self) -> typing.Generator[tuple[str, int], None, None]:
        """Iterate over the words in the dictionary and their counts.

        Yields:
            tuple(str, int): The next word in the dictionary and the number of instances in the dictionary

        Note:
            This is the same as `dict.items()`
        """
        yield from self._dictionary.items()

    def load_dictionary(self, filename: PathOrStr, encoding: str = "utf-8") -> None:
        """Load in a pre-built word frequency list from a file.

        Args:
            filename (str): The filepath to the json (optionally gzipped) file to be loaded
            encoding (str): The encoding of the dictionary
        """
        with load_file(filename, encoding) as data:
            # Lowercase the parsed words, not the JSON text: export() writes non-ASCII letters as \uXXXX escapes,
            # which lowercasing the text leaves unchanged, and load_json() also sums words that differ only in case
            self.load_json(json.loads(data))

    def load_json(self, data: dict[str, int]) -> None:
        """Load in a pre-built word frequency list.

        Args:
            data (dict): The dictionary to be loaded
        """
        if not self._case_sensitive:
            lowered = {key.lower(): val for key, val in data.items()}
            if len(lowered) != len(data):  # sum the counts of words that differ only in case
                lowered = Counter()
                for key, val in data.items():
                    lowered[key.lower()] += val
            data = lowered
        self._add_to_dictionary(data)

    def load_text_file(
        self,
        filename: PathOrStr,
        encoding: str = "utf-8",
        tokenizer: typing.Callable[[str], typing.Iterable[str]] | None = None,
    ) -> None:
        """Load in a text file from which to generate a word frequency list.

        Args:
            filename (str): The filepath to the text file to be loaded
            encoding (str): The encoding of the text file
            tokenizer (function): The function to use to tokenize a string
        """
        with load_file(filename, encoding=encoding) as data:
            self.load_text(data, tokenizer)

    def load_text(
        self,
        text: KeyT,
        tokenizer: typing.Callable[[str], typing.Iterable[str]] | None = None,
    ) -> None:
        """Load text from which to generate a word frequency list.

        Args:
            text (str): The text to be loaded
            tokenizer (function): The function to use to tokenize a string
        """
        text = ensure_unicode(text)
        if tokenizer:
            words = [x if self._case_sensitive else x.lower() for x in tokenizer(text)]
        else:
            words = list(self.tokenize(text))

        self._add_to_dictionary(Counter(words))

    def load_words(self, words: typing.Iterable[KeyT]) -> None:
        """Load a list of words from which to generate a word frequency list.

        Args:
            words (list): The list of words to be loaded
        """
        words = [ensure_unicode(w) for w in words]
        self._add_to_dictionary(Counter([word if self._case_sensitive else word.lower() for word in words]))

    def add(self, word: KeyT, val: int = 1) -> None:
        """Add a word to the word frequency list.

        Args:
            word (str): The word to add
            val (int): The number of times to insert the word
        """
        word = ensure_unicode(word)
        self.load_json({word if self._case_sensitive else word.lower(): val})

    def remove_words(self, words: typing.Iterable[KeyT]) -> None:
        """Remove a list of words from the word frequency list.

        Args:
            words (list): The list of words to remove
        """
        words = [ensure_unicode(w) for w in words]
        for word in words:
            self._dictionary.pop(word if self._case_sensitive else word.lower(), None)
        self._update_dictionary()

    def remove(self, word: KeyT) -> None:
        """Remove a word from the word frequency list.

        Args:
            word (str): The word to remove
        """
        self.remove_words([word])

    def remove_by_threshold(self, threshold: int = 5) -> None:
        """Remove all words at, or below, the provided threshold.

        Args:
            threshold (int): The threshold at which a word is to be removed
        """
        to_remove = [k for k, v in self._dictionary.items() if v <= threshold]
        self.remove_words(to_remove)

    def _add_to_dictionary(self, data: typing.Mapping[str, int]) -> None:
        """Add word counts to the dictionary and update the statistics from the new words only.

        Rescanning the whole dictionary after every load is slow when several large dictionaries are loaded. If
        the dictionary was changed directly since the last update (its size no longer matches `unique_words`),
        everything is recalculated instead.

        Args:
            data (dict): The words and counts to add; keys must already be normalized for case
        """
        in_sync = len(self._dictionary) == self._unique_words
        self._dictionary.update(data)
        self._sorted_words = None
        if not in_sync or not self._dictionary:
            self._update_dictionary()
            return
        words = data.keys()
        if words:
            self._longest_word_length = max(self._longest_word_length, max(map(len, words)))
            self._letters = self._letters | set("".join(words))
        self._total_words = sum(self._dictionary.values())
        self._unique_words = len(self._dictionary)

    def _search(self, word: str, max_distance: int) -> dict[str, int]:
        """Find the words within `max_distance` edits of `word` by walking the sorted dictionary.

        The sorted word list is built on first use and rebuilt after the dictionary changes.

        Args:
            word (str): The normalized word to search for
            max_distance (int): The maximum edit distance

        Returns:
            dict: The matching words mapped to their edit distance
        """
        if self._sorted_words is None or self._sorted_size != len(self._dictionary):
            self._sorted_words = sorted_words(self._dictionary)
            self._sorted_size = len(self._dictionary)
        return search(self._sorted_words, word, max_distance)

    def _update_dictionary(self) -> None:
        """Recalculate the totals, longest word length and letters."""
        self._sorted_words = None
        if not self._dictionary:
            self._longest_word_length = 0
            self._total_words = 0
            self._unique_words = 0
            self._letters = set()
            return
        keys = self._dictionary.keys()
        self._longest_word_length = max(map(len, keys))
        self._total_words = sum(self._dictionary.values())
        self._unique_words = len(keys)
        self._letters = set().union(*keys)
