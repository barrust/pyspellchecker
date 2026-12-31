"""Additional utility functions."""

import contextlib
import functools
import gzip
import io
import re
import typing
import warnings
from collections import Counter
from pathlib import Path

from spellchecker.info import __version__

KeyT = str | bytes
PathOrStr = Path | str


class _VersionedCounter(Counter[str]):
    """Track mutations, including dictionary methods that bypass item dunders."""

    _version = 0

    def __reduce__(self) -> tuple[type["_VersionedCounter"], tuple[dict[str, int]], dict[str, int]]:
        return type(self), (dict(self),), {"_version": self._version}

    def __setitem__(self, key: str, value: int) -> None:
        self._version += 1
        super().__setitem__(key, value)

    def __delitem__(self, key: str) -> None:
        self._version += 1
        super().__delitem__(key)

    def clear(self) -> None:
        self._version += 1
        super().clear()

    def pop(self, key: str, *default: int | None) -> int | None:
        self._version += 1
        return super().pop(key, *default)

    def popitem(self) -> tuple[str, int]:
        self._version += 1
        return super().popitem()

    def setdefault(self, key: str, default: int | None = None) -> int | None:
        self._version += 1
        return super().setdefault(key, default)

    def update(self, iterable: typing.Iterable[str] | typing.Mapping[str, int] | None = None, /, **kwds: int) -> None:
        self._version += 1
        super().update(iterable, **kwds)

    def _update_from_mapping(self, values: typing.Mapping[str, int]) -> None:
        """Update counts while tracking the bulk operation just once."""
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
    """Decode bytes into a string and normalize apostrophes.

    Text copied from a word processor or a web page commonly uses the
    typographic apostrophe (U+2019) in words such as "don\u2019t", while
    the dictionaries spell them with an ASCII apostrophe ("don't").
    Normalizing it here, where every word and text enters the library,
    keeps split_words(), known(), correction() and the word-frequency
    loaders in agreement; without it the tokenizer split "don\u2019t"
    into "don" and "t" and the word was reported as unknown.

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
    return value.replace("\u2019", "'")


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
