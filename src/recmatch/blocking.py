# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later

"""Blocking: choose which record pairs are worth comparing at all.

Comparing every left record with every right record costs N x M
comparisons, which is too slow beyond a few thousand rows.  Blocking puts
records into buckets by cheap keys and only compares records that share a
bucket.

Keys used here: the Soundex code of each name token of two or more letters,
combined with the year of birth.  Because a record gets one key per token, a
typo that changes the Soundex code of one token (Katherine/Catherine) is
still caught through another token (the surname).  A record with no usable
date is compared with every record that shares a Soundex code, whatever its
year.

Known limit: a typo in the year of birth puts the two records in different
buckets, so they are never compared.  Use --no-blocking when that matters
more than speed.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

from recmatch.records import Record

_SOUNDEX_CODES = {
    **dict.fromkeys("bfpv", "1"),
    **dict.fromkeys("cgjkqsxz", "2"),
    **dict.fromkeys("dt", "3"),
    "l": "4",
    **dict.fromkeys("mn", "5"),
    "r": "6",
}


def soundex(token: str) -> str:
    """American Soundex code, e.g. "robert" -> "R163"; "" if no letters."""
    letters = [c for c in token.lower() if "a" <= c <= "z"]
    if not letters:
        return ""
    digits = []
    previous = _SOUNDEX_CODES.get(letters[0], "")
    for ch in letters[1:]:
        code = _SOUNDEX_CODES.get(ch, "")
        if code and code != previous:
            digits.append(code)
        if ch not in "hw":       # h and w do not separate equal codes
            previous = code
    return (letters[0].upper() + "".join(digits) + "000")[:4]


def phonetic_keys(record: Record) -> set[str]:
    """Soundex codes of the record's tokens, ignoring lone initials."""
    keys = (soundex(t) for t in record.tokens if len(t) >= 2)
    return {k for k in keys if k}


class BlockIndex:
    """An index of right-hand records, queried with left-hand records."""

    def __init__(self, records: Sequence[Record]) -> None:
        self._by_key_year: dict[tuple[str, str], list[int]] = defaultdict(list)
        self._by_key_any: dict[str, list[int]] = defaultdict(list)
        self._by_key_undated: dict[str, list[int]] = defaultdict(list)
        for index, record in enumerate(records):
            year = record.year
            for key in phonetic_keys(record):
                self._by_key_any[key].append(index)
                if year:
                    self._by_key_year[(key, year)].append(index)
                else:
                    self._by_key_undated[key].append(index)

    def candidates(self, record: Record) -> set[int]:
        """Indices of right-hand records that share a bucket with record."""
        found: set[int] = set()
        year = record.year
        for key in phonetic_keys(record):
            if year:
                found.update(self._by_key_year.get((key, year), ()))
                found.update(self._by_key_undated.get(key, ()))
            else:
                found.update(self._by_key_any.get(key, ()))
        return found
