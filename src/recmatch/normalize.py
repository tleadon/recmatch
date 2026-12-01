# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later

"""Normalization of personal names and dates.

Every function here is pure: the same input always gives the same output and
nothing is read or written.  Match quality depends far more on good
normalization than on the choice of similarity metric.
"""

from __future__ import annotations

import datetime as _dt
import re
import unicodedata

# Letters that Unicode NFKD does not split into "base letter + accent".
_SPECIAL_LETTERS = str.maketrans({
    "ø": "o", "Ø": "O", "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE",
    "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ð": "d", "Ð": "D",
    "þ": "th", "Þ": "TH", "ı": "i",
})

# Courtesy titles and generational suffixes carry no identity information.
NOISE_TOKENS = frozenset({
    "mr", "mrs", "ms", "miss", "mx", "dr", "prof", "sir", "dame",
    "jr", "sr", "ii", "iii", "iv",
})

_APOSTROPHES = re.compile("['’`´]")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_ORDINAL = re.compile(r"(\d)(st|nd|rd|th)\b")

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

DATE_ORDERS = ("dmy", "mdy")


def strip_accents(text: str) -> str:
    """Remove diacritics: "Zoë Núñez" -> "Zoe Nunez"."""
    decomposed = unicodedata.normalize("NFKD", text.translate(_SPECIAL_LETTERS))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def name_tokens(raw: str) -> tuple[str, ...]:
    """Return the sorted, normalized tokens of a personal name.

    Sorting makes the result independent of token order, so
    "Smith, John" and "John Smith" give the same tokens.

    >>> name_tokens("  O'Brien, María-José ")
    ('jose', 'maria', 'obrien')
    """
    text = strip_accents(raw).casefold()
    text = _APOSTROPHES.sub("", text)          # O'Brien -> obrien
    text = _NON_ALNUM.sub(" ", text)           # hyphens, commas, dots -> space
    return tuple(sorted(t for t in text.split() if t not in NOISE_TOKENS))


def normalize_name(raw: str) -> str:
    """Return the normalized name as one space-separated string."""
    return " ".join(name_tokens(raw))


def _expand_year(digits: str, pivot_year: int) -> int:
    """Turn a 2-digit year into a 4-digit one, never later than pivot_year."""
    if len(digits) == 4:
        return int(digits)
    if len(digits) != 2:
        raise ValueError(f"unsupported year {digits!r}")
    century = pivot_year - pivot_year % 100
    year = century + int(digits)
    return year - 100 if year > pivot_year else year


def normalize_date(raw: str, order: str = "dmy",
                   pivot_year: int | None = None) -> str | None:
    """Parse a date written in a common format and return it as ISO 8601.

    Accepted shapes include 1985-03-12, 1985/3/12, 19850312, 12/03/1985,
    12.03.85, 12 March 1985, March 12th, 1985 and 12-Mar-85.

    ``order`` decides how ambiguous numeric dates such as 03/04/1985 are
    read: "dmy" (day first) or "mdy" (month first).  When one number is
    greater than 12 the date is not ambiguous and ``order`` is ignored.

    Two-digit years are placed in the century that makes them no later than
    ``pivot_year`` (default: the current year).

    Returns None when the text is empty or not a valid calendar date.
    """
    if order not in DATE_ORDERS:
        raise ValueError(f"order must be one of {DATE_ORDERS}, not {order!r}")
    text = _ORDINAL.sub(r"\1", raw.strip().casefold())
    if not text:
        return None
    if pivot_year is None:
        pivot_year = _dt.date.today().year

    parts = re.findall(r"[a-z]+|\d+", text)
    if len(parts) == 1 and len(parts[0]) == 8 and parts[0].isdigit():
        compact = parts[0]                       # YYYYMMDD
        parts = [compact[:4], compact[4:6], compact[6:]]
    if len(parts) != 3:
        return None

    try:
        words = [i for i, p in enumerate(parts) if p.isalpha()]
        if words:
            if len(words) != 1:
                return None
            month = _MONTHS.get(parts[words[0]][:3])
            if month is None:
                return None
            first, second = (p for i, p in enumerate(parts) if i != words[0])
            if len(first) == 4:                  # 1985 Mar 12
                year_digits, day = first, int(second)
            else:                                # 12 Mar 1985 / Mar 12 1985
                year_digits, day = second, int(first)
        elif len(parts[0]) == 4:                 # 1985-03-12
            year_digits, month, day = parts[0], int(parts[1]), int(parts[2])
        else:                                    # 12/03/1985 or 03/12/1985
            year_digits = parts[2]
            a, b = int(parts[0]), int(parts[1])
            if a > 12 >= b:
                day, month = a, b
            elif b > 12 >= a:
                month, day = a, b
            elif order == "dmy":
                day, month = a, b
            else:
                month, day = a, b
        year = _expand_year(year_digits, pivot_year)
        return _dt.date(year, month, day).isoformat()
    except ValueError:
        return None
