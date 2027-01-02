# pyspellchecker

## Version 0.9.3

* Fixes:
  * `correction()` returns the same word in every run when candidates tie on frequency (a regression since 0.8.4); see [PR 231](https://github.com/barrust/pyspellchecker/pull/231); thanks [@bulbshalb23](https://github.com/bulbshalb23)
  * Corrections find words where an edit brings an accent, or Hangul jamo, back together with a letter (`cafex́` → `café`); see [PR 233](https://github.com/barrust/pyspellchecker/pull/233); thanks [@linhongyu510](https://github.com/linhongyu510)
  * In-place changes to `word_frequency.dictionary` (`subtract`, `+=`, `-=`, `|=`, `&=` and, on Python 3.15, `^=`) normalize their keys like its other methods; they overwrote or deleted words; see [PR 238](https://github.com/barrust/pyspellchecker/pull/238); thanks [@hersh11](https://github.com/hersh11)
* Dictionaries:
  * French dictionary: add about 39,700 elided words such as `c'est`, `l'école` and `qu'il` with their real frequencies; the build dropped every word containing an apostrophe, so most French sentences had unknown words. Forms no tokenizer produces are removed: the elided prefixes on their own (`l'`, `qu'`), word prefixes (`demi-`) and abbreviations (`av.`), as well as the English `man's` and `traveller's`; `quelqu'un`, `aujourd'hui` and 482 hyphenated words such as `peut-être` get their real frequencies. Each word was checked against the reference word list and the French Hunspell dictionary (`scripts/extract_french_elisions.py`); see [PR 230](https://github.com/barrust/pyspellchecker/pull/230), and [PR 229](https://github.com/barrust/pyspellchecker/pull/229) for the report; thanks [@leocarboo](https://github.com/leocarboo)
  * French dictionary: add 138 words spelled with `œ`, such as `cœur`, `sœur` and `l'œil`, with their real frequencies; the reference word list spells them with `oe`, so the build dropped the usual spelling and `cœur` was corrected to `cour`. Each word was checked against the French Hunspell dictionary (`scripts/extract_french_ligatures.py`); the `oe` spellings stay; see [PR 237](https://github.com/barrust/pyspellchecker/pull/237)
  * Spanish dictionary: include more conjugations, plurals and accented forms (`tiene`, `qué`, `años`), checked against the Spanish Hunspell dictionaries, and remove 25 misspellings such as `reir` and `dolar`; see [PR 239](https://github.com/barrust/pyspellchecker/pull/239)
  * Italian dictionary: include about 28,900 common words its reference list lacks (`poliziotto`, `buongiorno`), checked against the Italian Hunspell dictionary, and remove English words such as `of` and `is`; see [PR 239](https://github.com/barrust/pyspellchecker/pull/239)
  * Italian dictionary: add `po`, `be` and `mo`, written with a final apostrophe (`un po'`) that the tokenizer drops; see [PR 235](https://github.com/barrust/pyspellchecker/pull/235)
  * Dutch dictionary: include `één`, `m'n` and other words with diacritics or apostrophes, which the build dropped, and remove four misspellings such as `verassing`; see [PR 239](https://github.com/barrust/pyspellchecker/pull/239)
  * Dutch dictionary: remove 450 possessives of names such as `alex'`; no tokenizer produces a word ending in an apostrophe (`Alex' boek` gives `Alex`, which is in the dictionary), so they could never match, and the search suggested them as corrections (`jesus` gave `jesus'`); see [PR 234](https://github.com/barrust/pyspellchecker/pull/234)
  * Dutch dictionary: remove 202 forms the tokenizer never produces, such as abbreviations (`a.u.b.`) and words starting with an apostrophe (`'s-gravenhage`); see [PR 235](https://github.com/barrust/pyspellchecker/pull/235)
  * Russian dictionary: include the prepositions `в`, `с` and `к`, which the build dropped for having no vowel; see [PR 239](https://github.com/barrust/pyspellchecker/pull/239)
  * Arabic and Basque dictionaries: remove a run-together subtitle credit and a run-together phrase; see [PR 235](https://github.com/barrust/pyspellchecker/pull/235)
* Dictionary build script:
  * Update the OpenSubtitles download links, which no longer worked; see [PR 230](https://github.com/barrust/pyspellchecker/pull/230)
  * The exclude lists can remove words from the reference word lists (they were added back afterwards); English loses 86 excluded words such as `accidently` and `altho`. Dutch keeps the old order until its exclude list, which also lists valid Dutch words, is reviewed by a Dutch speaker; see [PR 230](https://github.com/barrust/pyspellchecker/pull/230) and [PR 235](https://github.com/barrust/pyspellchecker/pull/235)
  * Words in the include lists get their corpus frequencies instead of the minimum frequency when the corpus has them (Spanish `unidos`, Dutch `patiënt`, Italian `vincent`); see [PR 235](https://github.com/barrust/pyspellchecker/pull/235)
  * Add `scripts/audit_dictionary.py`, which checks a dictionary against a Hunspell dictionary for its language; see [PR 239](https://github.com/barrust/pyspellchecker/pull/239)
* Documentation:
  * The README credits the sources of the reference word lists ([PR 232](https://github.com/barrust/pyspellchecker/pull/232)) and of the Hunspell dictionaries used to check words ([PR 230](https://github.com/barrust/pyspellchecker/pull/230), [PR 237](https://github.com/barrust/pyspellchecker/pull/237) and [PR 239](https://github.com/barrust/pyspellchecker/pull/239))

## Version 0.9.2

* Behavior changes:
  * Words in decomposed Unicode (NFD, common on macOS and in PDFs) match the built-in dictionaries: input is normalized to NFC, and returned words are NFC; see [PR 226](https://github.com/barrust/pyspellchecker/pull/226); thanks [@deadmigisnow](https://github.com/deadmigisnow) for the report and tests in [PR 221](https://github.com/barrust/pyspellchecker/pull/221)
  * Punctuation, symbols and other tokens without a letter, such as `—`, `😊`, `12:30` and `#1`, are left as they are instead of being corrected to a word; see [PR 217](https://github.com/barrust/pyspellchecker/pull/217); thanks [@tm-droid](https://github.com/tm-droid)
  * Direct changes to `word_frequency.dictionary` are lowercased (unless `case_sensitive`) and normalized like words added through its methods; see [PR 226](https://github.com/barrust/pyspellchecker/pull/226)
* Fixes:
  * `SpellChecker.export()` uses the requested encoding when writing a gzipped file; see [PR 219](https://github.com/barrust/pyspellchecker/pull/219); thanks [@ahad-hossin](https://github.com/ahad-hossin)
  * `load_dictionary()` and `SpellChecker(local_dictionary=...)` read gzipped exports whatever the filename; see [PR 227](https://github.com/barrust/pyspellchecker/pull/227); thanks [@Martillus](https://github.com/Martillus)
  * `load_dictionary()` lowercases capitalized non-ASCII words when not case sensitive; see [PR 214](https://github.com/barrust/pyspellchecker/pull/214); thanks [@codemaster844](https://github.com/codemaster844)
  * `WordFrequency.pop()` updates the word statistics; see [PR 215](https://github.com/barrust/pyspellchecker/pull/215); thanks [@codemaster844](https://github.com/codemaster844)
  * Word statistics are refreshed after direct changes to the dictionary; see [PR 218](https://github.com/barrust/pyspellchecker/pull/218)
  * Accented corrections are preferred the same way regardless of the input's case (`Emission` → `émission`); see [PR 216](https://github.com/barrust/pyspellchecker/pull/216); thanks [@leo-chen-ai](https://github.com/leo-chen-ai)
  * The `distance` setter ignores booleans, non-integer floats and infinite values; see [PR 222](https://github.com/barrust/pyspellchecker/pull/222); thanks [@deadmigisnow](https://github.com/deadmigisnow)
* Performance:
  * Corrections are about twice as fast (the candidate search no longer re-decodes the strings it generates); see [PR 226](https://github.com/barrust/pyspellchecker/pull/226)
  * Distance-2 corrections are about twice as fast; see [PR 211](https://github.com/barrust/pyspellchecker/pull/211)
  * Loading several language dictionaries is about twice as fast; see [PR 211](https://github.com/barrust/pyspellchecker/pull/211)
* Dictionaries:
  * Basque dictionary: remove five words damaged by a bad decode (`andere�oa` and similar); the correctly spelled words were already present
  * Basque dictionary: rebuilt by the build script, which now keeps rare words and hyphenated compounds; removes about 600 entries that are not Basque words (English contractions such as `don't`, foreign names, punctuation, and words with control characters from bad decodes)
  * Basque dictionary: remove 45 interjections and typos with a letter repeated three times (`shhh`, `erraaaza`) and two run-together phrases
  * Dutch dictionary: remove 1,840 multi-word phrases such as `'s avonds`, which could never match a word
  * Italian and French dictionaries: remove fragments of country names (`(stati`, `usa)`); `d’ivoire` is now `d'ivoire`
  * Persian dictionary: `مشبهñبه` (a stray Latin letter) is now `مشبه‌به`
  * The build script always writes UTF-8 (it used the platform's default encoding) and leaves out damaged words; the Portuguese source word list is now UTF-8 like the others; see [PR 224](https://github.com/barrust/pyspellchecker/pull/224)
  * Tests check that every built-in dictionary is UTF-8 and NFC, with no damaged words, phrases or fragments
* Tooling:
  * Add Python 3.15 support; see [PR 210](https://github.com/barrust/pyspellchecker/pull/210)
  * Lint with `ruff check` in CI, including Google-style docstring rules
  * Documentation fixes: complete language list, `word_usage_frequency` in the README, corrected quickstart examples

## Version 0.9.1 

* Fix: Store distance as an int in the distance setter; see [PR 208](https://github.com/barrust/pyspellchecker/pull/208); thanks [@raashish1601](https://github.com/raashish1601)
* Fix: Lowercase words in WordFrequency.load_json when not case sensitive; see [PR 206](https://github.com/barrust/pyspellchecker/pull/206); thanks [@raashish1601](https://github.com/raashish1601)
* Treat `inf` and `infinity` as words when spell checking; see [PR 207](https://github.com/barrust/pyspellchecker/pull/207); thanks [@raashish1601](https://github.com/raashish1601)
* Fix: Apply case folding in word_usage_frequency; see [PR 205](https://github.com/barrust/pyspellchecker/pull/205); thanks [@raashish1601](https://github.com/raashish1601)

## Version 0.9.0

* Raise `ValueError` if user uses `language` and `case_sensitive` or `language` and `local_dictionary` as they are mutually exclusive options
* Remove Python 3.8 and 3.9 support

## Version 0.8.4

* Support diacritics; see [PR #189](https://github.com/barrust/pyspellchecker/pull/189); thanks [@7heo](https://github.com/7heo)

## Version 0.8.3

* Add `Persian` dictionary; thanks [@ashkanfeyzollahi](https://github.com/ashkanfeyzollahi)
* Add type check for data being passed to `spell.known` and `spell.unknown` functions; thanks [@arvinnick](https://github.com/arvinnick)
* Minor optimization on updating dictionaries; thanks [@RDxR10](https://github.com/RDxR10)

## Version 0.8.2

* Update dictionaries; see [issue #171](https://github.com/barrust/pyspellchecker/issues/171) and [discussion 172](https://github.com/barrust/pyspellchecker/discussions/172)

## Version 0.8.1

* Update `en`, `es`, `fr`, and `it` to include country names; see [issue #168](https://github.com/barrust/pyspellchecker/issues/168)

## Version 0.8.0

* Leveraged the dictionary files from [levidromelist](https://www.levidromelist.com/levidrome-list/dictionary) to attempt to clean up the `en`, `es`, `fr`, `pt`, `'de`, and `nl`dictionaries; Attempts to resolve issues #164, #155, #150, #140, #115, and #107; see [issue #126](https://github.com/barrust/pyspellchecker/issues/126)
* Added `Italian` language support; see [#167](https://github.com/barrust/pyspellchecker/pull/167)

## Version 0.7.3

* Remove relative imports in favor of absolute imports
* Add `Path` support for files
* Added `Dutch` language support; see [#162](https://github.com/barrust/pyspellchecker/pull/162)

## Version 0.7.2

* Added `Latvian` language support; see [#145](https://github.com/barrust/pyspellchecker/pull/145)
* Added `Basque` language support; see [#146](https://github.com/barrust/pyspellchecker/pull/146)

## Version 0.7.1

* Add `py.typed` to enable mypy support

## Version 0.7.0

* Backwards Compatibility Change:
  * `spell.candidates` and `spell.correction` now return `None` if there are no valid corrections or candidates
* Remove misspelled words from [issue #120](https://github.com/barrust/pyspellchecker/issues/120)
* Update all default language dictionaries after updating the minimum frequency to 50 in `scripts/build_dictionary.py`
* Fix float("nan") issue; see [#125](https://github.com/barrust/pyspellchecker/issues/125)
* Include [Wikipedia's common typo list](https://en.wikipedia.org/wiki/Wikipedia:Lists_of_common_misspellings/For_machines) to the exclude listing; see [#124](https://github.com/barrust/pyspellchecker/issues/124)
* Added `Arabic` language support; see [#129](https://github.com/barrust/pyspellchecker/pull/129)

## Version 0.6.3

* Added class method to be able to get a listing of all supported languages
* Added type hinting
* Updated English dictionary to remove incorrect `cie` words; see [#112](https://github.com/barrust/pyspellchecker/issues/112)

## Version 0.6.2

* Add ability to load multiple languages at once; [see discussion](https://github.com/barrust/pyspellchecker/discussions/97)
* Fix default tokenizer to not enforce lower case; [#99](https://github.com/barrust/pyspellchecker/issues/99)

## Version 0.6.1

* Deprecated `spell.word_probability` since the name makes it seem that it is building a true probability; use `spell.word_usage_frequency` instead
* Added Russian language dictionary; [#91](https://github.com/barrust/pyspellchecker/pull/91) Thanks [@sviperm](https://github.com/sviperm)
* Include `__iter__` to both the `SpellChecker` and `WordFrequency` objects

## Version 0.6.0

* Removed **python 2.7** support
* Updated automated `scripts/build_dictionary.py` script to support adding missing words
* Updated `split_words()` to attempt to better handle punctuation; [#84](https://github.com/barrust/pyspellchecker/issues/84)
* Load pre-built dictionaries from relative location for use in `PyInstaller` and other executable tools; [#64](https://github.com/barrust/pyspellchecker/issues/64)

## Version 0.5.6

* ***NOTE:*** Last planned support for **Python 2.7**
* All dictionaries updated using the `scripts/build_dictionary.py` script

## Version 0.5.5

* Remove `encode` from the call to `json.loads()`

## Version 0.5.4

* Reduce words in `__edit_distance_alt` to improve memory performance; thanks [@blayzen-w](https://github.com/blayzen-w)

## Version 0.5.3

* Handle memory issues when trying to correct or find candidates for extremely long words

## Version 0.5.2

Ensure input is encoded correctly; resolves [#53](https://github.com/barrust/pyspellchecker/issues/53)

## Version 0.5.1

Handle windows encoding issues [#48](https://github.com/barrust/pyspellchecker/issues/48)
Deterministic order to corrections [#47](https://github.com/barrust/pyspellchecker/issues/47)

## Version 0.5.0

* Add tokenizer to the Spell object
* Add Support for local dictionaries to be case sensitive
[see PR #44](https://github.com/barrust/pyspellchecker/pull/44) Thanks [@davido-brainlabs](https://github.com/davido-brainlabs)
* Better python 2.7 support for reading gzipped files

## Version 0.4.0

* Add support for a tokenizer for splitting words into tokens

## Version 0.3.1

* Add full python 2.7 support for foreign dictionaries

## Version 0.3.0

* Ensure all checks against the word frequency are lower case
* Slightly better performance on edit distance of 2

## Version 0.2.2

* Minor package fix for non-wheel deployments

## Version 0.2.1

* Ignore case for language identifiers

## Version 0.2.0

* Changed `words` function to `split_words` to differentiate with the `word_frequency.words` function
* Added ***Portuguese*** dictionary: `pt`
* Add encoding argument to `gzip.open` and `open` dictionary loading and exporting
* Use of **slots** for class objects

## Version 0.1.5

* Remove words based on threshold
* Add ability to iterate over words (keys) in the dictionary
* Add setting to to reduce the edit distance check
[see PR #17](https://github.com/barrust/pyspellchecker/pull/17) Thanks [@mrjamesriley](https://github.com/mrjamesriley)
* Added Export functionality:
  * json
  * gzip
* Updated logic for loading dictionaries to be either language or local_dictionary

## Version 0.1.4

* Ability to easily remove words
* Ability to add a single word
* Improved (i.e. cleaned up) English dictionary

## Version 0.1.3

* Better handle punctuation and numbers as the word to check

## Version 0.1.1

* Add support for language dictionaries
  * English, Spanish, French, and German
* Remove support for python 2; if it works, great!

## Version 0.1.0

* Move word frequency to its own class
* Add basic tests
* Readme documentation

## Version 0.0.1

* Initial release using code from Peter Norvig
* Initial release to pypi
