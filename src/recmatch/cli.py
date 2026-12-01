# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later

"""Command-line interface: argument parsing, exit codes, file handling."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from typing import TextIO

from recmatch import __version__
from recmatch.csvio import (ColumnSpec, InputError, read_records,
                            result_document, summary, unmatched_rows,
                            write_matches_csv, write_unmatched_csv)
from recmatch.matcher import DEFAULT_THRESHOLD, MatchResult, match_records
from recmatch.normalize import DATE_ORDERS

EXIT_OK = 0          # finished; any unmatched records are only reported
EXIT_UNMATCHED = 1   # --fail-on-unmatched was given and some records are unmatched
EXIT_USAGE = 2       # bad command line (argparse's own convention)
EXIT_FILE_ERROR = 3  # a file could not be read or written, or lacks a column
EXIT_INTERRUPTED = 130

EPILOG = f"""\
exit status:
  {EXIT_OK}  success
  {EXIT_UNMATCHED}  some records unmatched (only with --fail-on-unmatched)
  {EXIT_USAGE}  invalid command line
  {EXIT_FILE_ERROR}  a file could not be read or written, or lacks a column

example:
  recmatch people_a.csv people_b.csv --right-name first,last -o matches.csv
"""


def _threshold(text: str) -> float:
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {text!r}") from None
    if not 0.0 <= value <= 1.0:
        raise argparse.ArgumentTypeError(f"must be between 0 and 1, not {value}")
    return value


def _columns(text: str) -> tuple[str, ...]:
    columns = tuple(c.strip() for c in text.split(",") if c.strip())
    if not columns:
        raise argparse.ArgumentTypeError("expected one or more column names")
    return columns


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="recmatch",
        description="Fuzzy-match person records between two CSV files and "
                    "report matched pairs with confidence scores.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("left", metavar="LEFT.csv", help="first input file")
    parser.add_argument("right", metavar="RIGHT.csv", help="second input file")
    parser.add_argument("-V", "--version", action="version",
                        version=f"%(prog)s {__version__}")

    cols = parser.add_argument_group("columns")
    for side in ("left", "right"):
        upper = side.upper()
        cols.add_argument(
            f"--{side}-name", type=_columns, default=("name",), metavar="COLS",
            help=f"name column(s) in {upper}; join several with commas, "
                 "e.g. first,middle,last (default: name)")
        cols.add_argument(
            f"--{side}-date", metavar="COL",
            help=f"date-of-birth column in {upper} (default: dob, if present)")
        cols.add_argument(
            f"--{side}-id", metavar="COL",
            help=f"ID column in {upper} (default: id, if present, "
                 "otherwise the row number)")

    matching = parser.add_argument_group("matching")
    matching.add_argument(
        "-t", "--threshold", type=_threshold, default=DEFAULT_THRESHOLD,
        metavar="SCORE",
        help=f"minimum score, 0 to 1, to accept a match (default: {DEFAULT_THRESHOLD})")
    matching.add_argument(
        "--date-order", choices=DATE_ORDERS, default="dmy",
        help="how to read ambiguous dates such as 03/04/1985 (default: dmy)")
    matching.add_argument(
        "--no-blocking", action="store_true",
        help="compare every pair of records; slow, but never misses a pair")

    output = parser.add_argument_group("output")
    output.add_argument("-f", "--format", choices=("csv", "json"), default="csv",
                        help="output format (default: csv)")
    output.add_argument("-o", "--output", metavar="FILE",
                        help="write matches to FILE instead of standard output")
    output.add_argument("-u", "--unmatched", metavar="FILE",
                        help="also write the unmatched-records report to FILE")
    output.add_argument("--fail-on-unmatched", action="store_true",
                        help=f"exit with status {EXIT_UNMATCHED} if any record "
                             "is unmatched")
    output.add_argument("-q", "--quiet", action="store_true",
                        help="do not print the summary line on standard error")
    return parser


def _spec(args: argparse.Namespace, side: str) -> ColumnSpec:
    date = getattr(args, f"{side}_date")
    record_id = getattr(args, f"{side}_id")
    return ColumnSpec(
        name=getattr(args, f"{side}_name"),
        date=date or "dob",
        id=record_id or "id",
        date_required=date is not None,
        id_required=record_id is not None,
    )


def _write(handle: TextIO, result: MatchResult, fmt: str, threshold: float,
           unmatched_only: bool = False) -> None:
    if fmt == "json":
        doc = ({"unmatched": unmatched_rows(result)} if unmatched_only
               else result_document(result, threshold))
        json.dump(doc, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    elif unmatched_only:
        write_unmatched_csv(handle, result)
    else:
        write_matches_csv(handle, result)


def _write_to(path: str | None, result: MatchResult, fmt: str,
              threshold: float, unmatched_only: bool = False) -> None:
    if path is None or path == "-":
        _write(sys.stdout, result, fmt, threshold, unmatched_only)
        sys.stdout.flush()
        return
    with open(path, "w", encoding="utf-8", newline="") as handle:
        _write(handle, result, fmt, threshold, unmatched_only)


def run(args: argparse.Namespace) -> int:
    left = read_records(args.left, _spec(args, "left"), args.date_order)
    right = read_records(args.right, _spec(args, "right"), args.date_order)
    result = match_records(left, right, args.threshold,
                           blocking=not args.no_blocking)

    _write_to(args.output, result, args.format, args.threshold)
    if args.unmatched:
        _write_to(args.unmatched, result, args.format, args.threshold,
                  unmatched_only=True)

    counts = summary(result)
    if not args.quiet:
        print(f"recmatch: {counts['matched']} matched, "
              f"{counts['unmatched_left']} unmatched in {args.left}, "
              f"{counts['unmatched_right']} unmatched in {args.right} "
              f"({counts['comparisons']} comparisons)", file=sys.stderr)
    if args.fail_on_unmatched and (counts["unmatched_left"]
                                   or counts["unmatched_right"]):
        return EXIT_UNMATCHED
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)   # exits with 2 on bad usage
    try:
        return run(args)
    except InputError as exc:
        print(f"recmatch: error: {exc}", file=sys.stderr)
        return EXIT_FILE_ERROR
    except OSError as exc:
        if isinstance(exc, BrokenPipeError):
            # Output was piped into a program that stopped reading (head).
            # Point stdout at /dev/null so Python's exit flush cannot fail.
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
            return EXIT_OK
        print(f"recmatch: error: {exc.filename or ''}: {exc.strerror or exc}",
              file=sys.stderr)
        return EXIT_FILE_ERROR
    except KeyboardInterrupt:
        return EXIT_INTERRUPTED
