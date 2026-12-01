#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later

"""Score recmatch output against a truth file from generate_synthetic.py.

usage: evaluate.py truth.csv matches.csv

Prints precision (how many reported matches are right), recall (how many
true pairs were found) and their harmonic mean, F1.
"""

from __future__ import annotations

import csv
import sys


def pairs(path: str) -> set[tuple[str, str]]:
    with open(path, encoding="utf-8", newline="") as handle:
        return {(row["left_id"], row["right_id"]) for row in csv.DictReader(handle)}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    truth, found = pairs(argv[0]), pairs(argv[1])
    correct = len(truth & found)
    precision = correct / len(found) if found else 0.0
    recall = correct / len(truth) if truth else 0.0
    f1 = (2 * precision * recall / (precision + recall)
          if precision + recall else 0.0)
    print(f"true pairs   {len(truth)}")
    print(f"reported     {len(found)}")
    print(f"correct      {correct}")
    print(f"precision    {precision:.3f}")
    print(f"recall       {recall:.3f}")
    print(f"f1           {f1:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
