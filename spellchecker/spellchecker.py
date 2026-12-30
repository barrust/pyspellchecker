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

from spellchecker.utils import (
    KeyT,
    PathOrStr,
    _parse_into_words,
    _VersionedCounter,
    ensure_unicode,
    load_file,
    write_file,
)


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

    Note:
        Using a case sensitive dictionary can be slow to correct words.

    Raises:
        ValueError: If the provided language dictionary does not exist, if case_sensitive is True with a language \
            dictionary, or if both language and local_dictionary are specified.
    """

    __slots__ = ["_distance", "_word_frequency", "_tokenizer", "_case_sensitive"]

    def __init__(
        self,
        language: str | typing.Iterable[str] | None = "en",
        local_dictionary: PathOrStr | None = None,
        distance: int = 2,
        tokenizer: typing.Callable[[str], typing.Iterable[str]] | None = None,
        case_sensitive: bool = False,
    ) -> None:
        self._distance = 2  # default
        self.distance = distance  # use the setter value check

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
            Valid values are 1 or 2; an invalid value is ignored and the current distance is kept
        """
        return self._distance

    @distance.setter
    def distance(self, val: int) -> None:
        """Set the distance parameter."""
        if isinstance(val, bool) or (isinstance(val, float) and not val.is_integer()):
            return
        tmp = self._distance
        try:
            if 0 < int(val) <= 2:
                tmp = int(val)
        except (ValueError, TypeError, OverflowError):
            pass
        self._distance = tmp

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

        Note:
            Words are returned normalized: in Unicode NFC (a decomposed "é" matches the composed one), and
            lowercased unless `case_sensitive` is set.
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

        Note:
            Words are returned normalized: in Unicode NFC (a decomposed "é" matches the composed one), and
            lowercased unless `case_sensitive` is set.
        """
        word = ensure_unicode(word)
        if self.known([word]):  # short-cut if word is correct already
            return {word}

        if not self._check_if_should_check(word):
            return {word}

        # keep a known elided prefix ("l'ecole" -> "l'école") and correct the rest of the word
        elided = self._split_elision(word if self._case_sensitive else word.lower())
        if elided:
            rest = self.candidates(elided[1])
            if rest:
                return {elided[0] + w for w in rest}

        # get edit distance 1...
        res = list(self.edit_distance_1(word))
        tmp = self.__known_generated(res)
        if tmp:
            return tmp
        # if still not found, use the edit distance 1 to calc edit distance 2
        if self._distance == 2:
            tmp = self.__known_generated(list(self.__edit_distance_alt(res)))
            if tmp:
                return tmp
        return None

    def known(self, words: typing.Iterable[KeyT]) -> set[str]:
        """Return the subset of `words` that appear in the dictionary.

        Args:
            words (list): List of words to determine which are in the corpus

        Returns:
            set: The set of those words from the input that are in the corpus

        Note:
            Words are returned normalized: in Unicode NFC (a decomposed "é" matches the composed one), and
            lowercased unless `case_sensitive` is set.
        """
        tmp_words = [ensure_unicode(w) for w in words]
        tmp = [w if self._case_sensitive else w.lower() for w in tmp_words]
        return {w for w in tmp if self._is_known(w) and self._check_if_should_check(w)}

    def __known_generated(self, words: list[str]) -> set[str]:
        """`known()` for strings generated from an already normalized word: skips decoding, NFC and lowercasing."""
        dictionary = self._word_frequency.dictionary
        return {w for w in words if w in dictionary and self._check_if_should_check(w)}

    def unknown(self, words: typing.Iterable[KeyT]) -> set[str]:
        """Return the subset of `words` that do not appear in the dictionary.

        Args:
            words (list): List of words to determine which are not in the corpus

        Returns:
            set: The set of those words from the input that are not in the corpus

        Note:
            Words are returned normalized: in Unicode NFC (a decomposed "é" matches the composed one), and
            lowercased unless `case_sensitive` is set.
        """
        tmp_words = [ensure_unicode(w) for w in words]
        tmp = [w if self._case_sensitive else w.lower() for w in tmp_words if self._check_if_should_check(w)]
        return {w for w in tmp if not self._is_known(w)}

    def edit_distance_1(self, word: KeyT) -> set[str]:
        """Compute all strings one edit away from `word`, using only the letters in the corpus.

        Args:
            word (str): The word for which to calculate the edit distance

        Returns:
            set: The set of strings that are edit distance one from the provided word
        """
        tmp_word = ensure_unicode(word).lower() if not self._case_sensitive else ensure_unicode(word)
        return self.__edits1(tmp_word)

    def __edits1(self, tmp_word: str) -> set[str]:
        """Strings one edit away from `tmp_word`, which is already normalized (and lowercased if needed)."""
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
        # the words come from __edits1, so they are already decoded, normalized and lowercased (if needed)
        tmp = [w for w in words if self._check_if_should_check(w)]
        # __edits1 returns normalized strings, so intersect them with the dictionary directly instead of
        # passing each one through known(); only the few matches need the slower checks
        dictionary = self._word_frequency.dictionary.keys()
        return [e2 for e1 in tmp for e2 in self.__edits1(e1) & dictionary if self._check_if_should_check(e2)]

    def _remove_diacritics(self, input_str: KeyT) -> str:
        """Remove diacritics from the input string.

        Args:
            input_str (str): The string from which to remove diacritics

        Returns:
            str: The string with diacritics removed
        """
        nfkd_form = unicodedata.normalize("NFKD", ensure_unicode(input_str))
        return "".join([c for c in nfkd_form if not unicodedata.combining(c)])

    def _split_elision(self, word: str) -> tuple[str, str] | None:
        """Split a word such as "l'école" into an elided prefix found in the dictionary ("l'") and the rest.

        The French dictionary stores elided words ("l'", "qu'", "jusqu'") on their own, while the default
        tokenizer keeps them attached to the next word.

        Args:
            word (str): The normalized word to split

        Returns:
            tuple(str, str): The prefix and the rest of the word, or None if the word has no known elided prefix
        """
        idx = word.find("'")
        if idx <= 0 or idx == len(word) - 1:
            return None
        prefix = word[: idx + 1]
        if prefix not in self._word_frequency.dictionary:
            return None
        return prefix, word[idx + 1 :]

    def _is_known(self, word: str) -> bool:
        """Return True if the normalized word, or its elided prefix and the rest, are in the dictionary."""
        if word in self._word_frequency.dictionary:
            return True
        elided = self._split_elision(word)
        return elided is not None and elided[1] in self._word_frequency.dictionary

    def _check_if_should_check(self, word: str) -> bool:
        if len(word) == 1 and word in string.punctuation:
            return False
        if len(word) > self._word_frequency.longest_word_length + 3:  # allow removal of up to 2 letters
            return False
        # these words pass the float(word) check so this will bypass that issue (#125)
        if word.lower() in ("nan", "inf", "infinity"):
            return True
        try:  # check if it is a number (int, float, etc)
            float(word)
            return False
        except ValueError:
            pass

        # a word has a letter; symbols and tokens like "😊" or "12:30" are checked only if in the dictionary
        return word.isalpha() or any(c.isalpha() for c in word) or word in self._word_frequency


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
        "_statistics_version",
    ]

    def __init__(
        self,
        tokenizer: typing.Callable[[str], typing.Iterable[str]] | None = None,
        case_sensitive: bool = False,
    ) -> None:
        self._dictionary = _VersionedCounter()
        self._dictionary._lowercase = not case_sensitive  # every key is stored normalized (see _VersionedCounter)
        self._total_words = 0
        self._unique_words = 0
        self._letters: set[str] = set()
        self._case_sensitive = case_sensitive
        self._longest_word_length = 0
        self._statistics_version = self._dictionary._version

        self._tokenizer = _parse_into_words
        if tokenizer is not None:
            self._tokenizer = tokenizer  # type:  ignore

    def __contains__(self, key: KeyT) -> bool:
        """Return True if the word is in the dictionary."""
        return self._dictionary.normalize(key) in self._dictionary

    def __getitem__(self, key: KeyT) -> int:
        """Return the number of times the word appears in the dictionary."""
        return self._dictionary[self._dictionary.normalize(key)]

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
        key = self._dictionary.normalize(key)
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

            Statistics are refreshed when next accessed after direct changes to the dictionary.
        """
        return self._dictionary

    @property
    def total_words(self) -> int:
        """int: The sum of all word occurrences in the word frequency dictionary.

        Note:
            Not settable
        """
        self._refresh_statistics()
        return self._total_words

    @property
    def unique_words(self) -> int:
        """int: The total number of unique words in the word frequency list.

        Note:
            Not settable
        """
        self._refresh_statistics()
        return self._unique_words

    @property
    def letters(self) -> set[str]:
        """set: The listing of all letters found within the corpus.

        Note:
            Not settable
        """
        self._refresh_statistics()
        return self._letters

    @property
    def longest_word_length(self) -> int:
        """int: The longest word length in the dictionary.

        Note:
            Not settable
        """
        self._refresh_statistics()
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
        with load_file(filename, encoding, detect_gzip=True) as data:
            # Lowercase the parsed words, not the JSON text: export() writes non-ASCII letters as \uXXXX escapes,
            # which lowercasing the text leaves unchanged, and load_json() also sums words that differ only in case
            self.load_json(json.loads(data))

    def load_json(self, data: dict[str, int]) -> None:
        """Load in a pre-built word frequency list.

        Args:
            data (dict): The dictionary to be loaded
        """
        self._add_to_dictionary(self._dictionary.normalize_counts(data))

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
        self.load_json(Counter(tokenizer(text) if tokenizer else self._tokenizer(text)))

    def load_words(self, words: typing.Iterable[KeyT]) -> None:
        """Load a list of words from which to generate a word frequency list.

        Args:
            words (list): The list of words to be loaded
        """
        self.load_json(Counter(words))

    def add(self, word: KeyT, val: int = 1) -> None:
        """Add a word to the word frequency list.

        Args:
            word (str): The word to add
            val (int): The number of times to insert the word
        """
        self.load_json({word: val})

    def remove_words(self, words: typing.Iterable[KeyT]) -> None:
        """Remove a list of words from the word frequency list.

        Args:
            words (list): The list of words to remove
        """
        for word in words:
            self._dictionary.pop(word, None)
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
        the dictionary was changed directly since the last update, everything is recalculated instead.

        Args:
            data (dict): The words and counts to add; keys must already be normalized for case
        """
        in_sync = self._statistics_version == self._dictionary._version
        self._dictionary._update_from_mapping(data)
        if not in_sync or not self._dictionary:
            self._update_dictionary()
            return
        words = data.keys()
        if words:
            self._longest_word_length = max(self._longest_word_length, max(map(len, words)))
            self._letters = self._letters | set("".join(words))
        self._total_words = sum(self._dictionary.values())
        self._unique_words = len(self._dictionary)
        self._statistics_version = self._dictionary._version

    def _refresh_statistics(self) -> None:
        """Recalculate statistics only if the dictionary has changed."""
        if self._statistics_version != self._dictionary._version:
            self._update_dictionary()

    def _update_dictionary(self) -> None:
        """Recalculate the totals, longest word length and letters."""
        if not self._dictionary:
            self._longest_word_length = 0
            self._total_words = 0
            self._unique_words = 0
            self._letters = set()
            self._statistics_version = self._dictionary._version
            return
        keys = self._dictionary.keys()
        self._longest_word_length = max(map(len, keys))
        self._total_words = sum(self._dictionary.values())
        self._unique_words = len(keys)
        self._letters = set().union(*keys)
        self._statistics_version = self._dictionary._version
