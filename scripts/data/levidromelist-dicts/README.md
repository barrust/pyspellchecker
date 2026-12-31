# Reference word lists

`scripts/build_dictionary.py` uses these word lists to clean the word frequencies parsed from OpenSubtitles: words
that are not in the list are removed, and words in the list that the subtitles don't have are added with the minimum
frequency.

They were downloaded from [Levidrome List](https://www.levidromelist.com/levidrome-list/dictionary) (see
[issue 126](https://github.com/barrust/pyspellchecker/issues/126)), which republishes the word lists of the Debian /
Ubuntu `w*` packages. Each file keeps the license of its Debian package; this project's MIT license does not apply
to them.

| File | Download | Debian package (source) | License |
| --- | --- | --- | --- |
| `american-english-large.txt` | [american-english-large](https://www.levidromelist.com/dict/american-english-large) | `wamerican-large` ([scowl](https://sources.debian.org/src/scowl/latest/debian/copyright/)) | SCOWL's permissive license; parts are in the public domain |
| `dutch.txt` | [dutch](https://www.levidromelist.com/dict/dutch) | `wdutch` ([dutch](https://sources.debian.org/src/dutch/latest/debian/copyright/), OpenTaal) | BSD-3-Clause or CC-BY-3.0 |
| `french.txt` | [french](https://www.levidromelist.com/dict/french) | `wfrench` ([wfrench](https://sources.debian.org/src/wfrench/latest/debian/copyright/)) | GPL-3.0-or-later |
| `italian.txt` | [italian](https://www.levidromelist.com/dict/italian) | `witalian` ([witalian](https://sources.debian.org/src/witalian/latest/debian/copyright/)) | GPL-3.0-or-later |
| `new_german.txt` | [ngerman](https://www.levidromelist.com/dict/ngerman) | `wngerman` ([igerman98](https://sources.debian.org/src/igerman98/latest/debian/copyright/)) | GPL-2.0-or-later (parts BSD-4-Clause, LGPL-2.1) |
| `portuguese.txt` | [portuguese](https://www.levidromelist.com/dict/portuguese) | `wportuguese` ([ispell.pt](https://sources.debian.org/src/ispell.pt/latest/debian/copyright/)) | GPL-2.0-or-later or LGPL-2.1-or-later or MPL-1.1 |
| `spanish.txt` | [spanish](https://www.levidromelist.com/dict/spanish) | `wspanish` ([wspanish](https://sources.debian.org/src/wspanish/latest/debian/copyright/)) | public domain (the word list; the Debian packaging is GPL-2.0-or-later) |

The licenses are those in each package's `debian/copyright` as of December 2026.

## Changes from the downloads

The files were added in December 2023 ([PR 165](https://github.com/barrust/pyspellchecker/pull/165)).
`american-english-large.txt`, `dutch.txt`, `french.txt` and `new_german.txt` are identical to the current downloads,
and `portuguese.txt` is too apart from its encoding: it was converted from Latin-1 to UTF-8
([PR 224](https://github.com/barrust/pyspellchecker/pull/224)). The other two were changed here:

* `italian.txt`: 3,312 words added ([PR 167](https://github.com/barrust/pyspellchecker/pull/167))
* `spanish.txt`: edited in commit `ebb3100` ("update dictionaries", March 2024)
