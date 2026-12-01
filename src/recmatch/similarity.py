# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later

"""String, name and date similarity scores, all in the range 0.0 to 1.0."""

from __future__ import annotations

from collections.abc import Sequence

# A lone initial ("j") that agrees with a full token ("john").
INITIAL_SCORE = 0.9
# Deducted per token that exists on one side only, e.g. a missing middle name.
EXTRA_TOKEN_PENALTY = 0.05
# Applied when one side is a single token, so "John" alone is not taken as a
# strong match for "John Smith".
SINGLE_TOKEN_FACTOR = 0.6


def jaro(s1: str, s2: str) -> float:
    """Jaro similarity: share of common characters, adjusted for transpositions."""
    if s1 == s2:
        return 1.0
    len1, len2 = len(s1), len(s2)
    if not len1 or not len2:
        return 0.0
    window = max(max(len1, len2) // 2 - 1, 0)
    matched1 = [False] * len1
    matched2 = [False] * len2
    matches = 0
    for i, ch in enumerate(s1):
        for j in range(max(0, i - window), min(i + window + 1, len2)):
            if not matched2[j] and s2[j] == ch:
                matched1[i] = matched2[j] = True
                matches += 1
                break
    if not matches:
        return 0.0
    transpositions = 0
    k = 0
    for i in range(len1):
        if matched1[i]:
            while not matched2[k]:
                k += 1
            if s1[i] != s2[k]:
                transpositions += 1
            k += 1
    return (matches / len1 + matches / len2
            + (matches - transpositions / 2) / matches) / 3


def jaro_winkler(s1: str, s2: str, prefix_scale: float = 0.1,
                 max_prefix: int = 4) -> float:
    """Jaro-Winkler: Jaro boosted for a shared prefix (typos cluster late)."""
    score = jaro(s1, s2)
    prefix = 0
    for a, b in zip(s1, s2):
        if a != b or prefix == max_prefix:
            break
        prefix += 1
    return score + prefix * prefix_scale * (1.0 - score)


def token_similarity(a: str, b: str) -> float:
    """Similarity of two name tokens, treating single letters as initials."""
    if a == b:
        return 1.0
    if len(a) == 1 or len(b) == 1:
        return INITIAL_SCORE if a[0] == b[0] else 0.0
    return jaro_winkler(a, b)


def name_similarity(a: Sequence[str], b: Sequence[str]) -> float:
    """Similarity of two token lists produced by normalize.name_tokens.

    Each token of the shorter name is paired with its best unused partner in
    the longer one (greedy, highest scores first) and the pair scores are
    averaged.  Tokens left over on the longer side cost a small penalty, so
    a missing middle name barely matters but a missing surname does.
    """
    if not a or not b:
        return 0.0
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    candidates = sorted(
        ((token_similarity(s, t), i, j)
         for i, s in enumerate(short) for j, t in enumerate(long_)),
        key=lambda c: (-c[0], c[1], c[2]),
    )
    used_short: set[int] = set()
    used_long: set[int] = set()
    total = 0.0
    for score, i, j in candidates:
        if i in used_short or j in used_long:
            continue
        used_short.add(i)
        used_long.add(j)
        total += score
        if len(used_short) == len(short):
            break
    result = total / len(short)
    extra = len(long_) - len(short)
    if extra:
        result -= EXTRA_TOKEN_PENALTY * extra
        if len(short) < 2:
            result *= SINGLE_TOKEN_FACTOR
    return max(0.0, min(1.0, result))


def date_similarity(a: str | None, b: str | None) -> float | None:
    """Similarity of two ISO dates; None when either date is unknown.

    1.0  identical
    0.8  day and month swapped (a classic dd/mm vs mm/dd mix-up)
    0.6  two of year, month and day agree (a single typo)
    0.0  anything else
    """
    if not a or not b:
        return None
    if a == b:
        return 1.0
    ya, ma, da = a.split("-")
    yb, mb, db = b.split("-")
    if ya == yb and ma == db and da == mb:
        return 0.8
    agree = (ya == yb) + (ma == mb) + (da == db)
    return 0.6 if agree == 2 else 0.0
