# Decisions

A log of non-obvious choices and the reasons for them. Newest last.

## Phase 1: upstream project

### D1. Develop and build inside Ubuntu 26.04 under WSL

The host is Windows 10. Debian packaging needs real Linux file permissions,
`fakeroot` and the Ubuntu toolchain, so all builds and tests run in a WSL
distribution of Ubuntu 26.04. The repository lives on the Windows drive so
it can be edited from Windows, and `/etc/wsl.conf` enables the `metadata`
mount option so Linux permissions (such as the executable bit on
`debian/rules`) are stored on that drive.

Builds run as a regular user, not root, as the Debian New Maintainers' Guide
recommends: `fakeroot` makes files look root-owned inside the package
without giving the build real root privileges.

### D2. Target Ubuntu 26.04 LTS, checked rather than assumed

`ubuntu-distro-info --lts` reported `resolute` (Ubuntu 26.04 LTS Resolute
Raccoon) on 2026-11-30, and `/etc/os-release` reported 26.04.1.

### D3. License: GPL-3.0-or-later

Chosen over MIT because it matches much of Canonical's own software (for
example snapd) and because it exercises the Debian convention of pointing to
`/usr/share/common-licenses/GPL-3` from `debian/copyright` rather than
copying the text. `LICENSE` is a byte-for-byte copy of that file
(SHA-256 `3972dc97...6986`). "Or later" lets the project move to a future GPL
version without asking every contributor.

### D4. Standard library only

There are no runtime dependencies, so the binary package depends only on
`python3`. Jaro-Winkler and Soundex are short and are implemented here
rather than pulled in from `python3-jellyfish` or `python3-rapidfuzz`.

### D5. src layout

Code lives in `src/recmatch/`, not at the top level. Tests therefore cannot
accidentally import the uninstalled source tree from the current directory,
which matters in Debian builds where pybuild runs tests against the copy it
built.

### D6. Version defined once

The version lives only in `src/recmatch/__init__.py`. `pyproject.toml` reads
it through `[tool.setuptools.dynamic]`, and `--version` prints it. The man
page records it too and is checked against it when the version changes.

### D7. Man page written in reStructuredText

`docs/recmatch.1.rst` is converted with `rst2man` from `python3-docutils`,
which is in Ubuntu main. Pandoc would also work but is a much larger build
dependency. The generated `recmatch.1` is a build product and is not
committed.

### D8. Modern `license` field in pyproject.toml

`license = "GPL-3.0-or-later"` is a PEP 639 SPDX expression. It needs
setuptools 77 or later; Ubuntu 26.04 ships 78.1.1, so the build-system
floor is set to 77.

### D9. Exit codes

0 success, 1 unmatched records with `--fail-on-unmatched`, 2 usage error
(argparse's own convention), 3 file error. Unmatched records are not an
error by default, because some unmatched records are the normal result of
comparing two lists.

### D10. Day-first default for ambiguous dates

`--date-order` defaults to `dmy`, matching most of the world's date
convention. Dates where one number is above 12 are read correctly whatever
the setting.

### D11. Scoring constants

Name weight 0.6, date weight 0.4 and threshold 0.8 were chosen so that a
perfect name with a different date (0.6) never matches, a perfect name with
one date typo (0.84) does, and a perfect name with no date (0.9) does.
On 2,000 synthetic records this gave precision 0.997 and recall 0.976.

### D12. Blocking on Soundex and year of birth

Without blocking, 2,000 by 2,000 records took 160 seconds; with it, 1.5
seconds, losing about 1% recall to typos in the year of birth.
`--no-blocking` remains available.

### D13. Toolchain: dput-ng instead of dput

`ubuntu-dev-tools` depends on `dput-ng`, which declares `Conflicts: dput`,
so apt refused to install both. `dput-ng` provides the same `dput` command.

### D14. Complete sdist via MANIFEST.in; strict man page build

By default setuptools put only the Python package, README, LICENSE and
tests into the sdist. `MANIFEST.in` adds the docs, examples, scripts and
changelog so an sdist can rebuild the man page and rerun everything.
The man page is built with `rst2man --strict`, which turns docutils
notices into errors; this caught a section title clash before release.
