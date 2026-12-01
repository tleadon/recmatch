# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later

"""Score candidate pairs and choose a one-to-one set of matches."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from recmatch.blocking import BlockIndex
from recmatch.records import Record
from recmatch.similarity import date_similarity, name_similarity

NAME_WEIGHT = 0.6
DATE_WEIGHT = 0.4
# With no date to confirm it, even a perfect name match is less certain.
MISSING_DATE_FACTOR = 0.9
DEFAULT_THRESHOLD = 0.80


@dataclass(frozen=True)
class Match:
    left: Record
    right: Record
    score: float
    name_score: float
    date_score: float | None


@dataclass(frozen=True)
class Unmatched:
    record: Record
    best_score: float
    best_candidate: Record | None


@dataclass(frozen=True)
class MatchResult:
    matches: list[Match]
    unmatched_left: list[Unmatched]
    unmatched_right: list[Unmatched]
    comparisons: int


def score_pair(left: Record, right: Record) -> tuple[float, float, float | None]:
    """Return (overall score, name score, date score or None)."""
    name = name_similarity(left.tokens, right.tokens)
    date = date_similarity(left.date, right.date)
    if date is None:
        overall = name * MISSING_DATE_FACTOR
    else:
        overall = NAME_WEIGHT * name + DATE_WEIGHT * date
    return overall, name, date


def match_records(left: Sequence[Record], right: Sequence[Record],
                  threshold: float = DEFAULT_THRESHOLD,
                  blocking: bool = True) -> MatchResult:
    """Match left records to right records, each used at most once.

    All candidate pairs scoring at or above ``threshold`` are sorted by
    score, and accepted greedily: the best pair first, skipping any pair
    whose left or right record is already taken.
    """
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be between 0 and 1")

    index = BlockIndex(right) if blocking else None
    everyone = range(len(right))
    best_left: list[tuple[float, int | None]] = [(0.0, None)] * len(left)
    best_right: list[tuple[float, int | None]] = [(0.0, None)] * len(right)
    pairs: list[tuple[float, int, int, float, float | None]] = []
    comparisons = 0

    for li, lrec in enumerate(left):
        candidates = sorted(index.candidates(lrec)) if index else everyone
        for ri in candidates:
            score, name, date = score_pair(lrec, right[ri])
            comparisons += 1
            if score > best_left[li][0]:
                best_left[li] = (score, ri)
            if score > best_right[ri][0]:
                best_right[ri] = (score, li)
            if score >= threshold:
                pairs.append((score, li, ri, name, date))

    pairs.sort(key=lambda p: (-p[0], p[1], p[2]))
    taken_left: dict[int, Match] = {}
    taken_right: set[int] = set()
    for score, li, ri, name, date in pairs:
        if li in taken_left or ri in taken_right:
            continue
        taken_left[li] = Match(left[li], right[ri], score, name, date)
        taken_right.add(ri)

    def unmatched(records: Sequence[Record], best, others, taken) -> list[Unmatched]:
        out = []
        for i, record in enumerate(records):
            if i in taken:
                continue
            score, other = best[i]
            out.append(Unmatched(record, score,
                                 others[other] if other is not None else None))
        return out

    return MatchResult(
        matches=[taken_left[i] for i in sorted(taken_left)],
        unmatched_left=unmatched(left, best_left, right, taken_left),
        unmatched_right=unmatched(right, best_right, left, taken_right),
        comparisons=comparisons,
    )
