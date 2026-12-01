# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later

"""The Record type: one row of input, normalized once on load."""

from __future__ import annotations

from dataclasses import dataclass

from recmatch.normalize import name_tokens, normalize_date


@dataclass(frozen=True)
class Record:
    """A person record with its raw values and their normalized forms."""

    id: str
    raw_name: str
    raw_date: str
    tokens: tuple[str, ...]
    date: str | None  # ISO 8601, or None when missing or unparseable

    @property
    def year(self) -> str | None:
        return self.date[:4] if self.date else None


def make_record(record_id: str, raw_name: str, raw_date: str = "",
                date_order: str = "dmy",
                pivot_year: int | None = None) -> Record:
    """Build a Record, normalizing the name and date exactly once."""
    return Record(
        id=record_id,
        raw_name=raw_name,
        raw_date=raw_date,
        tokens=name_tokens(raw_name),
        date=normalize_date(raw_date, date_order, pivot_year),
    )
