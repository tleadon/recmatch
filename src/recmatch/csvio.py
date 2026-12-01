# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later

"""Reading input CSV files and writing CSV or JSON results."""

from __future__ import annotations

import csv
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, TextIO

from recmatch import __version__
from recmatch.matcher import MatchResult, Unmatched
from recmatch.records import Record, make_record

MATCH_FIELDS = (
    "left_id", "right_id", "score", "name_score", "date_score",
    "left_name", "right_name", "left_date", "right_date",
)
UNMATCHED_FIELDS = (
    "side", "id", "name", "date", "best_score", "best_candidate_id",
)


class InputError(Exception):
    """A file could not be read, or lacks a required column."""


@dataclass(frozen=True)
class ColumnSpec:
    """Which columns of a file hold the name, date and ID.

    A date or ID column that was not asked for explicitly is optional: when
    it is absent, dates are treated as unknown and row numbers become IDs.
    """

    name: tuple[str, ...] = ("name",)
    date: str = "dob"
    id: str = "id"
    date_required: bool = False
    id_required: bool = False


def read_records(path: str, spec: ColumnSpec, date_order: str = "dmy",
                 pivot_year: int | None = None) -> list[Record]:
    """Read one CSV file (UTF-8, header row required) into Records."""
    try:
        # utf-8-sig also accepts the byte-order mark that Excel writes.
        with open(path, encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            header = reader.fieldnames
            if not header:
                raise InputError(f"{path}: file is empty or has no header row")
            missing = [c for c in spec.name if c not in header]
            if spec.date_required and spec.date not in header:
                missing.append(spec.date)
            if spec.id_required and spec.id not in header:
                missing.append(spec.id)
            if missing:
                raise InputError(
                    f"{path}: missing column(s): {', '.join(missing)} "
                    f"(found: {', '.join(header)})")
            has_date = spec.date in header
            has_id = spec.id in header

            records = []
            for row_number, row in enumerate(reader, start=1):
                name = " ".join((row.get(c) or "").strip() for c in spec.name)
                date = (row.get(spec.date) or "") if has_date else ""
                record_id = (row.get(spec.id) or "").strip() if has_id else ""
                records.append(make_record(
                    record_id or f"row{row_number}", name.strip(),
                    date.strip(), date_order, pivot_year))
            return records
    except OSError as exc:
        raise InputError(f"{path}: {exc.strerror or exc}") from exc
    except UnicodeDecodeError as exc:
        raise InputError(f"{path}: not valid UTF-8 text") from exc
    except csv.Error as exc:
        raise InputError(f"{path}: malformed CSV: {exc}") from exc


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 4)


def _csv_writer(handle: TextIO, fields: Sequence[str]) -> csv.DictWriter:
    # The csv module defaults to \r\n line endings; a Unix tool writes \n.
    writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    return writer


def match_rows(result: MatchResult) -> list[dict[str, Any]]:
    return [{
        "left_id": m.left.id,
        "right_id": m.right.id,
        "score": _round(m.score),
        "name_score": _round(m.name_score),
        "date_score": _round(m.date_score),
        "left_name": m.left.raw_name,
        "right_name": m.right.raw_name,
        "left_date": m.left.raw_date,
        "right_date": m.right.raw_date,
    } for m in result.matches]


def unmatched_rows(result: MatchResult) -> list[dict[str, Any]]:
    def row(side: str, u: Unmatched) -> dict[str, Any]:
        return {
            "side": side,
            "id": u.record.id,
            "name": u.record.raw_name,
            "date": u.record.raw_date,
            "best_score": _round(u.best_score),
            "best_candidate_id": u.best_candidate.id if u.best_candidate else None,
        }
    return ([row("left", u) for u in result.unmatched_left]
            + [row("right", u) for u in result.unmatched_right])


def summary(result: MatchResult) -> dict[str, int]:
    return {
        "matched": len(result.matches),
        "unmatched_left": len(result.unmatched_left),
        "unmatched_right": len(result.unmatched_right),
        "comparisons": result.comparisons,
    }


def write_matches_csv(handle: TextIO, result: MatchResult) -> None:
    writer = _csv_writer(handle, MATCH_FIELDS)
    for row in match_rows(result):
        writer.writerow({k: "" if v is None else v for k, v in row.items()})


def write_unmatched_csv(handle: TextIO, result: MatchResult) -> None:
    writer = _csv_writer(handle, UNMATCHED_FIELDS)
    for row in unmatched_rows(result):
        writer.writerow({k: "" if v is None else v for k, v in row.items()})


def result_document(result: MatchResult, threshold: float) -> dict[str, Any]:
    """The full result as a JSON-ready dictionary."""
    return {
        "recmatch_version": __version__,
        "threshold": threshold,
        "summary": summary(result),
        "matches": match_rows(result),
        "unmatched": unmatched_rows(result),
    }
