# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

This file records upstream changes. Changes to the Debian packaging are
recorded separately in `debian/changelog`.

## [0.1.0] - 2026-11-30

### Added

- `recmatch` command that matches person records between two CSV files.
- Name normalization: case, accents, punctuation, titles and suffixes,
  word order.
- Date normalization for ISO, numeric day-first or month-first, compact,
  and month-name formats, including two-digit years.
- Blocking by Soundex code and year of birth.
- Jaro-Winkler name scoring with initials and missing-middle-name handling,
  combined with date agreement into a 0 to 1 score.
- One-to-one greedy assignment with a configurable threshold.
- CSV and JSON output, an unmatched-records report with closest candidates,
  and documented exit codes.
- Man page, unit tests and a synthetic data generator.

[0.1.0]: https://github.com/tleadon/recmatch/releases/tag/v0.1.0
