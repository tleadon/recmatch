# recmatch

`recmatch` is a small, fast command-line tool that finds records describing
the same person in two CSV files. It copes with the usual mess:

- typos (`Jonathan` / `Jonathon`)
- accents and case (`Søren` / `SOREN`)
- titles, suffixes and punctuation (`Dr. Amara O'Connell` / `Amara Oconnell`)
- word order (`Chowdhury, Priya` / `Priya Chowdhury`)
- missing middle names or initials (`Priya Anne Chowdhury` / `Priya A. Chowdhury`)
- date formats (`1970-05-17`, `17/05/1970`, `17 May 1970`, `17-May-70`, `19700517`)
- day and month swapped (`03/04/1988` read the wrong way round)

It prints matched pairs with confidence scores and can write a report of the
records it could not match, together with each one's closest candidate.

It is written in Python 3 using only the standard library.

## Install

From the PPA on Ubuntu (instructions will be added once the PPA is live).

From source:

```sh
pip install .
```

## Usage

```sh
recmatch people_a.csv people_b.csv \
    --right-name first,last --right-date born --right-id ref \
    -u unmatched.csv
```

With the example files in [`examples/`](examples/), the output is:

```csv
left_id,right_id,score,name_score,date_score,left_name,right_name,left_date,right_date
A01,B2,1.0,1.0,1.0,Søren Eriksen,Soren Eriksen,1970-05-17,17 May 1970
A02,B1,0.97,0.95,1.0,Priya Anne Chowdhury,Priya CHOWDHURY,2001-11-02,02/11/2001
A04,B4,0.92,1.0,0.8,Dr. Amara O'Connell,Amara Oconnell,1988-03-04,03/04/1988
A05,B5,0.9414,0.9024,1.0,Joaquín Da Silva,Joaquin DaSilva,1993-12-25,25-Dec-93
```

and on standard error:

```text
recmatch: 4 matched, 2 unmatched in examples/people_a.csv, 2 unmatched in examples/people_b.csv (4 comparisons)
```

The two `Wei Nakamura` records are not matched: same name, different year of
birth, so they are treated as different people.

Useful options:

| Option | Meaning |
| --- | --- |
| `--left-name`, `--right-name` | Name column, or several joined with commas (default `name`) |
| `--left-date`, `--right-date` | Date-of-birth column (default `dob`, if present) |
| `--left-id`, `--right-id` | ID column (default `id`, if present, else the row number) |
| `-t`, `--threshold` | Minimum score to accept a match, 0 to 1 (default 0.8) |
| `--date-order dmy\|mdy` | How to read ambiguous dates like `03/04/1985` (default `dmy`) |
| `-f json` | JSON output instead of CSV |
| `-u FILE` | Also write the unmatched-records report |
| `--fail-on-unmatched` | Exit with status 1 if anything is unmatched |
| `--no-blocking` | Compare every pair (slow, see below) |

Run `recmatch --help` or `man recmatch` for the full reference.

### Exit status

| Code | Meaning |
| --- | --- |
| 0 | Success. Unmatched records are reported, not an error |
| 1 | Some records unmatched, and `--fail-on-unmatched` was given |
| 2 | Invalid command line |
| 3 | A file could not be read or written, or lacks a required column |

## How it works

1. **Normalize** every record once. Names are folded to lower-case ASCII,
   titles and punctuation are dropped and the words are sorted, so word order
   stops mattering. Dates become ISO 8601.
2. **Block.** Each record goes into buckets keyed by the Soundex code of each
   name word plus the year of birth. Only records sharing a bucket are
   compared. Because every word gets its own key, a typo in one word is still
   caught through another.
3. **Score** each candidate pair from 0 to 1: 60% name similarity
   (Jaro-Winkler per word, with partial credit for initials and a small
   penalty for an extra word such as a middle name) and 40% date agreement
   (exact 1.0, day and month swapped 0.8, one part different 0.6).
   With a date missing, the score is the name score times 0.9.
4. **Assign** pairs above the threshold greedily, best first, so each
   record is used at most once.

### Accuracy and speed

Measured on 2,000 synthetic records with typos, reordering, accent loss,
format changes and same-name strangers mixed in:

| | Comparisons | Time | Precision | Recall |
| --- | --- | --- | --- | --- |
| With blocking (default) | 11,672 | 1.5 s | 0.997 | 0.976 |
| `--no-blocking` | 3,996,000 | 160 s | 0.997 | 0.989 |

Blocking is about 100 times faster. The pairs it misses are those with a
typo in the year of birth, which land in different buckets.

## Development

The tests use only `unittest`, and pytest runs them too:

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m pytest
```

Generate synthetic data and measure accuracy:

```sh
python3 scripts/generate_synthetic.py -n 2000 -o /tmp/data
PYTHONPATH=src python3 -m recmatch /tmp/data/left.csv /tmp/data/right.csv \
    --right-name first_name,last_name --right-date birth_date -o /tmp/data/matches.csv
python3 scripts/evaluate.py /tmp/data/truth.csv /tmp/data/matches.csv
```

All test data is synthetic. The generator assembles names at random from
built-in pools and does not use or imitate any real dataset.

Build the man page:

```sh
rst2man docs/recmatch.1.rst recmatch.1 && man ./recmatch.1
```

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
