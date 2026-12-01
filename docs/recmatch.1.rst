========
recmatch
========

---------------------------------------------------
fuzzy-match person records between two CSV files
---------------------------------------------------

:Manual section: 1
:Manual group: User Commands
:Version: 0.1.0
:Date: 2026-11-30

SYNOPSIS
========

**recmatch** [*OPTIONS*] *LEFT.csv* *RIGHT.csv*

**recmatch** **--help** | **--version**

DESCRIPTION
===========

**recmatch** finds records in *LEFT.csv* and *RIGHT.csv* that describe the
same person, even when names contain typos, accents, titles, a different
word order or a missing middle name, and when dates of birth are written in
different formats.

Each record is normalized once: names are folded to lower-case ASCII,
punctuation, titles and suffixes are removed and the words are sorted; dates
are converted to ISO 8601.  Records are then grouped by the Soundex code of
each name word plus the year of birth ("blocking"), and only records that
share a group are compared.  Each pair gets a score from 0 to 1 that
combines Jaro-Winkler name similarity (weight 0.6) with date agreement
(weight 0.4).  Pairs scoring at or above the threshold are accepted
greedily, best first, so that every record is matched at most once.

Both files must be UTF-8 CSV with a header row.

OPTIONS
=======

General
-------

-h, --help
    Show a usage summary and exit.

-V, --version
    Show the program version and exit.

Columns
-------

--left-name COLS, --right-name COLS
    Column, or comma-separated columns, holding the name.  Several columns
    are joined with spaces, for example **first,middle,last**.
    Default: **name**.

--left-date COL, --right-date COL
    Column holding the date of birth.  Default: **dob** if the file has
    that column; otherwise dates are treated as unknown.  A column named
    explicitly must exist.

--left-id COL, --right-id COL
    Column holding a record identifier.  Default: **id** if the file has
    that column; otherwise the row number, as **row1**, **row2** and so on.

Matching
--------

-t SCORE, --threshold SCORE
    Minimum score, from 0 to 1, for a pair to be accepted.  Default: 0.8.

--date-order {dmy,mdy}
    How to read ambiguous numeric dates such as 03/04/1985: day first
    (**dmy**, the default) or month first (**mdy**).  Dates where one number
    is greater than 12 are read correctly either way.

--no-blocking
    Compare every left record with every right record.  This finds pairs
    whose year of birth contains a typo, at a cost that grows with the
    product of the file sizes.

Output control
--------------

-f {csv,json}, --format {csv,json}
    Output format.  Default: **csv**.

-o FILE, --output FILE
    Write matches to *FILE* instead of standard output.

-u FILE, --unmatched FILE
    Also write a report of the records that were not matched to *FILE*,
    with each record's best-scoring candidate, to help manual review.

--fail-on-unmatched
    Exit with status 1 if any record is unmatched.

-q, --quiet
    Do not print the summary line on standard error.

OUTPUT
======

In CSV format, each line describes one match with the columns
**left_id**, **right_id**, **score**, **name_score**, **date_score**,
**left_name**, **right_name**, **left_date** and **right_date**.
**date_score** is empty when either date is unknown.

The unmatched report has the columns **side**, **id**, **name**, **date**,
**best_score** and **best_candidate_id**.

In JSON format the output is one object with the keys
**recmatch_version**, **threshold**, **summary**, **matches** and
**unmatched**.

EXIT STATUS
===========

0
    Success.  Unmatched records, if any, are reported but are not an error.

1
    Some records are unmatched and **--fail-on-unmatched** was given.

2
    The command line is invalid.

3
    An input or output file could not be read or written, or an input file
    lacks a required column.

EXAMPLES
========

Match a file with a single name column against one with separate first and
last name columns::

    recmatch staff.csv payroll.csv --right-name first,last \
        --right-date birth_date -o matches.csv -u review.csv

Produce JSON with a stricter threshold, reading dates month first::

    recmatch a.csv b.csv -t 0.9 --date-order mdy -f json

Use the exit status in a script::

    recmatch a.csv b.csv -q -o /dev/null --fail-on-unmatched ||
        echo "some records need review"

BUGS
====

With blocking enabled, two records whose years of birth differ are never
compared.  Use **--no-blocking** if that matters more than speed.

Report bugs at https://github.com/tleadon/recmatch/issues

AUTHORS
=======

Written by Tito Leadon.

SEE ALSO
========

The project README at https://github.com/tleadon/recmatch
