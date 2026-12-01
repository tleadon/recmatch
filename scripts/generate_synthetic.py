#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later

"""Generate SYNTHETIC test data for recmatch.

Writes three files to the output directory:

  left.csv   clean records:  id,name,dob   (ISO dates)
  right.csv  messy records:  id,first_name,last_name,birth_date
             Most are corrupted copies of left.csv records; the rest are
             new people, including "hard negatives" that share a name with a
             left record but have a different birth date.
  truth.csv  left_id,right_id for every pair that is the same person

Every name is assembled at random from the pools below.  No real dataset is
used or imitated.  The same --seed always gives the same files.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import random
import sys
from pathlib import Path

FIRST_NAMES = [
    "Aaliyah", "Adebayo", "Agnieszka", "Ahmed", "Aiko", "Alejandro", "Amara",
    "Ananya", "Andrei", "Anouk", "Beatriz", "Bjørn", "Camille", "Chen",
    "Chiamaka", "Dávid", "Declan", "Elif", "Emeka", "Émilie", "Esperanza",
    "Fatima", "François", "Freya", "Giulia", "Hamza", "Hannah", "Hiroshi",
    "Ingrid", "Isabella", "Jamal", "Joaquín", "Jonathan", "Kateřina",
    "Kwame", "Laila", "Liam", "Lucía", "Mateo", "Mei", "Mikael", "Nadia",
    "Niamh", "Noah", "Olumide", "Oskar", "Priya", "Rafael", "Rania", "Rohan",
    "Saoirse", "Sebastián", "Siobhán", "Sofia", "Søren", "Tariq", "Thandiwe",
    "Tomás", "Valentina", "Wei", "Yusuf", "Zainab", "Zoë",
]
MIDDLE_NAMES = [
    "Anne", "Grace", "James", "Jean", "Lee", "Louise", "Marie", "Michael",
    "Rose", "Thomas", "Wanjiru", "Xavier",
]
LAST_NAMES = [
    "Abara", "Achterberg", "Al-Farsi", "Andersson", "Bakshi", "Bălan",
    "Castellanos", "Chowdhury", "Da Silva", "Delacroix", "Dvořák",
    "Eriksen", "Fernández", "Fitzgerald", "Gonçalves", "Haddad", "Ivanova",
    "Jankowski", "Kamau", "Kowalczyk", "Lindqvist", "MacAulay", "Mbeki",
    "Moreau", "Nakamura", "Nguyen", "Novák", "O'Connell", "Okafor", "Olsen",
    "Papadopoulos", "Petrović", "Quintero", "Rahman", "Rossi", "Sato",
    "Schäfer", "Silva", "Sørensen", "Takahashi", "Van der Berg", "Varga",
    "Wójcik", "Yamamoto", "Zielinski", "Zimmermann",
]


def random_date(rng: random.Random) -> dt.date:
    start = dt.date(1940, 1, 1).toordinal()
    end = dt.date(2006, 12, 31).toordinal()
    return dt.date.fromordinal(rng.randint(start, end))


def typo(rng: random.Random, word: str) -> str:
    """Apply one keyboard-style error: substitute, delete, insert or swap."""
    if len(word) < 3:
        return word
    i = rng.randrange(1, len(word) - 1)       # keep the first letter intact
    kind = rng.choice(("substitute", "delete", "insert", "swap"))
    letter = rng.choice("aeinorstl")
    if kind == "substitute":
        return word[:i] + letter + word[i + 1:]
    if kind == "delete":
        return word[:i] + word[i + 1:]
    if kind == "insert":
        return word[:i] + letter + word[i:]
    return word[:i - 1] + word[i] + word[i - 1] + word[i + 1:]


ASCII_FOLD = str.maketrans("áàâäãåčďéèêëěíìîïňñóòôöõøřšťúùûüůýžćłńśźżăşţ",
                           "aaaaaacdeeeeeiiiinnoooooorstuuuuuyzclnszzast")


def format_date(rng: random.Random, date: dt.date) -> str:
    """Write a date in one of several formats (day-first when numeric)."""
    style = rng.choice(("dmy_slash", "dmy_dot", "iso", "long", "compact",
                        "short_year"))
    if style == "dmy_slash":
        return f"{date.day:02d}/{date.month:02d}/{date.year}"
    if style == "dmy_dot":
        return f"{date.day}.{date.month}.{date.year}"
    if style == "iso":
        return date.isoformat()
    if style == "long":
        return date.strftime("%d %B %Y")
    if style == "compact":
        return date.strftime("%Y%m%d")
    return date.strftime("%d-%b-%y")


def corrupt(rng: random.Random, first: str, middle: str, last: str,
            dob: dt.date) -> tuple[str, str, str]:
    """Return (first_name, last_name, birth_date) with realistic noise."""
    if middle and rng.random() < 0.5:
        middle = ""                                    # middle name dropped
    if rng.random() < 0.3:
        first = typo(rng, first)
    if rng.random() < 0.3:
        last = typo(rng, last)
    if rng.random() < 0.3:
        first, last = first.translate(ASCII_FOLD), last.translate(ASCII_FOLD)
    if rng.random() < 0.15:
        first, last = first.upper(), last.upper()
    if middle and rng.random() < 0.5:
        middle = middle[0] + "."                       # initial only
    if rng.random() < 0.1:
        first, last = last, first                      # fields swapped

    roll = rng.random()
    if roll < 0.05:
        date = ""                                      # date missing
    elif roll < 0.10 and dob.day <= 12 and dob.day != dob.month:
        date = f"{dob.month:02d}/{dob.day:02d}/{dob.year}"   # month-first mistake
    elif roll < 0.13:
        shifted = dob.replace(day=min(dob.day + 1, 28))       # day typo
        date = format_date(rng, shifted)
    else:
        date = format_date(rng, dob)

    given = f"{first} {middle}".strip()
    return given, last, date


def generate(count: int, seed: int, overlap: float, hard_negatives: float):
    rng = random.Random(seed)
    left, right, truth = [], [], []
    for n in range(1, count + 1):
        first = rng.choice(FIRST_NAMES)
        middle = rng.choice(MIDDLE_NAMES) if rng.random() < 0.4 else ""
        last = rng.choice(LAST_NAMES)
        dob = random_date(rng)
        left_id = f"L{n:05d}"
        left.append({"id": left_id,
                     "name": " ".join(p for p in (first, middle, last) if p),
                     "dob": dob.isoformat()})
        if rng.random() < overlap:
            right.append(("match", left_id, *corrupt(rng, first, middle, last, dob)))
        elif rng.random() < hard_negatives:
            other = random_date(rng)                   # same name, other person
            right.append(("other", None, f"{first} {middle}".strip(), last,
                          format_date(rng, other)))

    for _ in range(max(1, count // 10)):               # unrelated new people
        right.append(("other", None, rng.choice(FIRST_NAMES),
                      rng.choice(LAST_NAMES), format_date(rng, random_date(rng))))

    rng.shuffle(right)
    right_rows = []
    for n, (kind, left_id, given, last, date) in enumerate(right, start=1):
        right_id = f"R{n:05d}"
        right_rows.append({"id": right_id, "first_name": given,
                           "last_name": last, "birth_date": date})
        if kind == "match":
            truth.append({"left_id": left_id, "right_id": right_id})
    truth.sort(key=lambda row: row["left_id"])
    return left, right_rows, truth


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]),
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-n", "--count", type=int, default=1000,
                        help="number of left records (default: 1000)")
    parser.add_argument("-s", "--seed", type=int, default=42,
                        help="random seed (default: 42)")
    parser.add_argument("--overlap", type=float, default=0.8,
                        help="share of left records with a right copy (default: 0.8)")
    parser.add_argument("--hard-negatives", type=float, default=0.5,
                        help="share of the rest given a same-name stranger "
                             "(default: 0.5)")
    parser.add_argument("-o", "--outdir", type=Path, default=Path("."),
                        help="output directory (default: current directory)")
    args = parser.parse_args(argv)
    if args.count < 1:
        parser.error("--count must be at least 1")

    args.outdir.mkdir(parents=True, exist_ok=True)
    left, right, truth = generate(args.count, args.seed, args.overlap,
                                  args.hard_negatives)
    write_csv(args.outdir / "left.csv", left)
    write_csv(args.outdir / "right.csv", right)
    write_csv(args.outdir / "truth.csv", truth)
    print(f"wrote {len(left)} left, {len(right)} right, {len(truth)} true pairs "
          f"to {args.outdir}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
