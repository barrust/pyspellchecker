"""Additional utility functions."""

import contextlib
import functools
import gzip
import io
import re
import typing
import unicodedata
import warnings
from collections import Counter
from pathlib import Path

from spellchecker.info import __version__

KeyT = str | bytes
PathOrStr = Path | str


class _VersionedCounter(Counter[str]):
    """Count words, tracking mutations and storing every key normalized.

    Keys are stored decoded, in Unicode NFC, and lowercased unless case sensitive: `normalize()` is the one
    definition of that. Writes normalize their keys, including dictionary methods that bypass item dunders;
    reads are plain dictionary lookups, since everything stored is already normalized.
    """

    _version = 0
    _lowercase = False  # set by WordFrequency when it is not case sensitive

    def __reduce__(self) -> tuple[type["_VersionedCounter"], tuple[dict[str, int]], dict[str, typing.Any]]:
        return type(self), (dict(self),), {"_version": self._version, "_lowercase": self._lowercase}

    def normalize(self, key: KeyT) -> str:
        """Return `key` as it is stored: decoded, in Unicode NFC, and lowercased unless case sensitive."""
        key = ensure_unicode(key)
        return key.lower() if self._lowercase else key

    def normalize_counts(self, data: typing.Mapping[KeyT, int]) -> typing.Mapping[str, int]:
        """Return `data` with its keys normalized; counts of keys that normalize to the same word are summed."""
        if all(isinstance(key, str) for key in data):
            # one check for all keys ("\n" can't combine with a neighbouring character): usually nothing to do
            joined = "\n".join(data)
            nfc = joined.isascii() or unicodedata.is_normalized("NFC", joined)
            if nfc and (not self._lowercase or joined == joined.lower()):
                return data  # type: ignore[return-value]
        counts: Counter[str] = Counter()
        for key, value in data.items():
            counts[self.normalize(key)] += value
        return counts

    def __setitem__(self, key: KeyT, value: int) -> None:
        self._version += 1
        super().__setitem__(self.normalize(key), value)

    def __delitem__(self, key: KeyT) -> None:
        self._version += 1
        super().__delitem__(self.normalize(key))

    def clear(self) -> None:
        self._version += 1
        super().clear()

    def pop(self, key: KeyT, *default: int | None) -> int | None:
        self._version += 1
        return super().pop(self.normalize(key), *default)

    def popitem(self) -> tuple[str, int]:
        self._version += 1
        return super().popitem()

    def setdefault(self, key: KeyT, default: int | None = None) -> int | None:
        self._version += 1
        return super().setdefault(self.normalize(key), default)

    def update(self, iterable: typing.Iterable[str] | typing.Mapping[str, int] | None = None, /, **kwds: int) -> None:
        self._version += 1
        counts: Counter[str] = Counter()
        if isinstance(iterable, typing.Mapping):
            counts.update(self.normalize_counts(iterable))
        elif iterable is not None:
            counts.update(self.normalize(key) for key in iterable)
        counts.update(self.normalize_counts(kwds))
        super().update(counts)

    def subtract(
        self, iterable: typing.Iterable[KeyT] | typing.Mapping[KeyT, int] | None = None, /, **kwds: int
    ) -> None:
        self._version += 1
        if iterable is not None:
            if isinstance(iterable, typing.Mapping):
                for elem, count in self.normalize_counts(iterable).items():
                    dict.__setitem__(self, elem, self.get(elem, 0) - count)
            else:
                for elem in iterable:
                    key = self.normalize(elem)
                    dict.__setitem__(self, key, self.get(key, 0) - 1)
        if kwds:
            self.subtract(kwds)

    def __iadd__(self, other: typing.Mapping[KeyT, int]) -> "_VersionedCounter":  # type: ignore[override]
        self._version += 1
        for elem, count in self.normalize_counts(other).items():
            dict.__setitem__(self, elem, self.get(elem, 0) + count)
        return self._keep_positive()

    def __isub__(self, other: typing.Mapping[KeyT, int]) -> "_VersionedCounter":  # type: ignore[override]
        self._version += 1
        for elem, count in self.normalize_counts(other).items():
            dict.__setitem__(self, elem, self.get(elem, 0) - count)
        return self._keep_positive()

    def __ior__(self, other: typing.Mapping[KeyT, int]) -> "_VersionedCounter":  # type: ignore[override]
        self._version += 1
        for elem, other_count in self.normalize_counts(other).items():
            count = self.get(elem, 0)
            if other_count > count:
                dict.__setitem__(self, elem, other_count)
        return self._keep_positive()

    def __iand__(self, other: typing.Mapping[KeyT, int]) -> "_VersionedCounter":  # type: ignore[override]
        self._version += 1
        norm_other = self.normalize_counts(other)
        for elem, count in self.items():
            other_count = norm_other.get(elem, 0)
            if other_count < count:
                dict.__setitem__(self, elem, other_count)
        return self._keep_positive()

    if hasattr(Counter, "__ixor__"):  # added to Counter in Python 3.15

        def __ixor__(self, other: typing.Mapping[KeyT, int]) -> "_VersionedCounter":
            self._version += 1
            counts = self.normalize_counts(other)
            for elem, count in self.items():
                dict.__setitem__(self, elem, abs(count - counts.get(elem, 0)))
            for elem, count in counts.items():
                if elem not in self:
                    dict.__setitem__(self, elem, abs(count))
            return self._keep_positive()

    def _update_from_mapping(self, values: typing.Mapping[str, int]) -> None:
        """Add counts whose keys are already normalized, tracking the bulk operation just once."""
        self._version += 1
        if not self:
            dict.update(self, values)
            return
        get = self.get
        for key, value in values.items():
            dict.__setitem__(self, key, value + get(key, 0))


def fail_after(version: str) -> typing.Callable:
    """Make a test fail if a deprecated feature is not removed by the specified version.

    Args:
        version (str): The version to check against
    """

    def decorator_wrapper(func):
        @functools.wraps(func)
        def test_inner(*args, **kwargs):
            if [int(x) for x in version.split(".")] <= [int(x) for x in __version__.split(".")]:
                msg = (
                    f"The function {func.__name__} must be fully removed as it is deprecated"
                    f" and must be removed by version {version}"
                )
                raise AssertionError(msg)
            return func(*args, **kwargs)

        return test_inner

    return decorator_wrapper


def deprecated(message: str = "") -> typing.Callable:
    """Mark a function as deprecated.

    A `DeprecationWarning` is issued on the first use of the function.

    Args:
        message (str): The message to display if the function is deprecated
    """

    def decorator_wrapper(func):
        @functools.wraps(func)
        def function_wrapper(*args, **kwargs):
            func_name = func.__name__
            if func_name not in function_wrapper.deprecated_items:
                msg = f"Function {func.__name__} is now deprecated! {message}"
                warnings.warn(msg, category=DeprecationWarning, stacklevel=2)
                function_wrapper.deprecated_items.add(func_name)

            return func(*args, **kwargs)

        # set this up the first time the decorator is called
        function_wrapper.deprecated_items = set()

        return function_wrapper

    return decorator_wrapper


def ensure_unicode(value: KeyT, encoding: str = "utf-8") -> str:
    """Decode bytes into a string and normalize it to Unicode NFC, like the built-in dictionaries.

    Args:
        value (str): The input string (possibly bytes)
        encoding (str): The encoding to use if input is bytes

    Returns:
        str: The encoded string
    """
    if isinstance(value, bytes):
        value = value.decode(encoding)
    elif isinstance(value, list):
        raise TypeError(f"The provided value {value} is not of type str or bytes")
    # the built-in dictionaries are NFC; decomposed input ("e\u0301" for "é") must match them
    if value.isascii() or unicodedata.is_normalized("NFC", value):
        return value
    return unicodedata.normalize("NFC", value)


@contextlib.contextmanager
def __gzip_read(filename: PathOrStr, mode: str = "rb", encoding: str = "UTF-8") -> typing.Generator[KeyT, None, None]:
    """Read a gzip file, decoding the output correctly.

    Args:
        filename (str): The filename to open
        mode (str): The mode to read the data
        encoding (str): The file encoding to use

    Yields:
        str: The string data from the gzip file read
    """
    with gzip.open(filename, mode=mode, encoding=encoding) as fobj:
        yield fobj.read()


@contextlib.contextmanager
def load_file(filename: PathOrStr, encoding: str, *, detect_gzip: bool = False) -> typing.Generator[KeyT, None, None]:
    """Read all the data from a gzip or text file.

    Args:
        filename (str): The filename to open
        encoding (str): The file encoding to use
        detect_gzip (bool): Also check for a gzip header when the filename does not end in .gz

    Yields:
        str: The string data from the file read
    """
    if isinstance(filename, Path):
        filename = str(filename)

    if filename[-3:].lower() == ".gz":
        with __gzip_read(filename, mode="rt", encoding=encoding) as data:
            yield data
    elif detect_gzip:
        with open(filename, "rb") as raw:
            if raw.peek(2).startswith(b"\x1f\x8b"):
                with gzip.open(raw, "rt", encoding=encoding) as fobj:
                    yield fobj.read()
            else:
                with io.TextIOWrapper(raw, encoding=encoding) as fobj:
                    yield fobj.read()
    else:
        with open(filename, encoding=encoding) as fobj:
            yield fobj.read()


def write_file(filepath: PathOrStr, encoding: str, gzipped: bool, data: str) -> None:
    """Write the data to a file, gzipped or as plain text.

    Args:
        filepath (str): The filename to open
        encoding (str): The file encoding to use
        gzipped (bool): Whether the file should be gzipped or not
        data (str): The data to be written out
    """
    if gzipped:
        with gzip.open(filepath, "wt", encoding=encoding) as fobj:
            fobj.write(data)
    else:
        with open(filepath, "w", encoding=encoding) as fobj:
            fobj.write(data)


def _parse_into_words(text: str) -> typing.Iterable[str]:
    """Parse the text into words, removing punctuation except for apostrophes within words.

    Args:
        text (str): The text to split into words

    Returns:
        list(str): The words found in the text
    """
    # see: https://stackoverflow.com/a/12705513
    return re.findall(r"(\w[\w']*\w|\w)", text)
