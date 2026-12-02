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

## Phase 2: Debian packaging

### D15. Packaging on its own branch (DEP-14), not on main

The packaging lives on branch `debian/latest`, which starts from the
`v0.1.0` tag and adds only `debian/`. Packaging releases are tagged
`debian/<version>`, for example `debian/0.1.0-1`. New upstream releases are
brought in by merging their tag (`v0.2.0`), never `main` itself. A second
working tree (`git worktree add ../recmatch-packaging debian/latest`) keeps
both branches checked out side by side.

The first attempt put `debian/` on `main`. It broke as soon as `main` moved
past the release: after DECISIONS.md was edited, `dpkg-source -b` refused to
build because the tree no longer matched `recmatch_0.1.0.orig.tar.gz`
("aborting due to unexpected upstream changes"). The 3.0 (quilt) format
requires every difference from the orig tarball to be a recorded patch.
Package 0.1.0-1 must describe the 0.1.0 release, not whatever `main` holds
today, which is exactly what DEP-14 branches encode.

`.gitattributes` on `main` still marks `debian/` as `export-ignore`, so
release tarballs can never pick up packaging by accident.

### D16. Orig tarball made from the tag with git archive

`recmatch_0.1.0.orig.tar.gz` is `git archive --format=tar.gz
--prefix=recmatch-0.1.0/ v0.1.0`, the same layout GitHub serves for
`archive/refs/tags/v0.1.0.tar.gz`. Once the repository is public, compare
its checksum with GitHub's download before the first upload, because after
an upload the archive keeps that exact file for version 0.1.0 forever.

### D17. File modes fixed and the unpublished tag moved

Files written from Windows were committed as mode 755 because the WSL
mount mask was wrong (`fmask=011`, now `fmask=133`). The v0.1.0 tag and the
first orig tarball carried those modes. Since nothing had been published,
the modes were fixed in a new commit and the tag was moved to it. A
published tag must never be moved; the fix would then be a 0.1.1 release.

### D18. debhelper compat 13

`dh_assistant supported-compat-levels` on Ubuntu 26.04 reports 13 as the
highest stable level; 14 and 15 are still experimental.

### D19. dh-sequence-python3 instead of `dh $@ --with python3`

Both add `dh_python3` to the build sequence. Declaring it as a
Build-Depends is the form debhelper now recommends (debhelper(7),
"Sequence addons"): tools can read it from `debian/control` without
running the rules file.

### D20. Standards-Version 4.7.4

Lintian's policy data (`/usr/share/lintian/data/debian-policy/releases.json`)
lists 4.7.4.1 as the newest release, 2026-03-31. The fourth number marks
editorial changes only, so the field is 4.7.4.

### D21. Python module installed publicly in dist-packages

The Debian Python Policy prefers that programs keep private modules in
`/usr/share/<package>` ("Programs shipping private modules"). recmatch is
also usable as a library (`import recmatch`, `python3 -m recmatch`), and
many Debian applications ship this way (for example httpie and black). A
private install would need a custom launcher for no user benefit, so the
module stays public. If it ever needs a separate library package, the name
would be `python3-recmatch`.

### D22. Version 0.1.0-1

Upstream version `0.1.0`, Debian revision `1`. Ubuntu-only packages
conventionally use `-0ubuntu1`, but this packaging is written to Debian
standards and is distribution-neutral. PPA uploads add a `~ppaN` suffix
(Phase 3), which sorts lower than the plain version.

### D23. Man page generated at build time

`debian/rules` runs `rst2man --strict` after the Python build, so the
roff file always matches its source and is never committed. The cost is a
build dependency on `python3-docutils`, which is in Ubuntu main.

### D24. Lintian: two fixes, four justified overrides

`lintian -EvIL +pedantic` reported six tags. Examples are now installed
and the upstream changelog is installed as `changelog.gz` (Policy 12.7).
The overrides, with reasons in the override files, are
`initial-upload-closes-no-bugs` (no Debian ITP for a PPA package),
`redundant-priority-optional-field` and
`redundant-rules-requires-root-no-field` (defaults only since dpkg 1.22.13;
`rmadison` shows Ubuntu 24.04 has dpkg 1.22.6),
`debian-watch-does-not-check-openpgp-signature` (releases not yet signed)
and `prefer-uscan-symlink` (Filename-Mangle follows debian-watch(5)).

### D25. watch file version 5

uscan(1) on Ubuntu 26.04 recommends the deb822-style version 5 format. The
file follows the GitHub example in debian-watch(5) that downloads
`archive/refs/tags/vX.tar.gz`, matching the orig tarball's layout.

### D26. Clean builds with sbuild in unshare mode

sbuild's `unshare` mode (its default) builds inside Linux user namespaces
from a tarball made by `mmdebstrap --variant=buildd`, with no root, no
schroot and no sudo. autopkgtest reuses the same tarball through
`autopkgtest-virt-unshare`. Two quirks of this machine: mmdebstrap needed
`zstd` installed to compress the tarball, and WSL leaks file descriptors
3, 6 and 11 into new processes, which pushed apt's status descriptor past
9, beyond what `dash` accepts. Closing them first (`exec 3>&- 6>&- 11>&-`)
fixed it.

### D27. autopkgtest keeps the strict stderr rule

The first sbuild run failed `match-synthetic` only because the data
generator printed a progress line to stderr. The test now redirects that
one expected message instead of declaring `Restrictions: allow-stderr`, so
an unexpected warning (a Python deprecation, say) still fails the test.

### D28. Container install test with Podman, not Docker

Docker Desktop's engine answered every request with "500 Internal Server
Error" during Phase 2. Rather than restart software that may run other
containers, the install test uses rootless Podman inside Ubuntu with the
same official `ubuntu:26.04` image. `scripts/test-deb-in-container.sh` uses
podman when present and docker otherwise. It checks that apt resolves
`python3` from `Depends`, that `.pyc` files are generated at install time,
that the 48 upstream tests pass against the installed module, and that
remove, purge and autoremove leave no file behind.

### D29. Real name as copyright holder; email only in Debian metadata

Before the first upload, the copyright holder in every SPDX header became
the author's real name, Tito Leadon, instead of the GitHub handle. The same
name was added to `pyproject.toml` (`authors`) and to the man page
(AUTHORS).
A copyright notice names a person, and Debian's `copyright` file and
`Maintainer` field conventionally carry real names.

The email address appears only where Debian and Launchpad need it: the
`Maintainer` field, the `debian/changelog` trailer and the OpenPGP key that
signs uploads. All three must agree. `debsign` picks the signing key by the
changelog address, and Launchpad accepts an upload only when it is signed
by a key registered to the account. The GitHub noreply address could not
serve, because Launchpad confirms a key by sending encrypted mail to it.

The `v0.1.0` tag was moved to the commit that makes this change, and the
orig tarball was regenerated. Neither had been pushed or uploaded anywhere,
so no copy of the old tarball exists outside this machine.

### D30. PPA uploads are 0.1.0-1~ppa1, built on their own branch

The PPA gets version `0.1.0-1~ppa1`. Because `~` sorts before everything,
dpkg orders it below `0.1.0-1`, so if Ubuntu itself ever ships 0.1.0-1,
apt replaces the PPA build with the archive one. The entry is added with
`dch -b`, which accepts a version lower than the entry below it, the same
pattern `dch --bpo` uses for Debian backports. It lives on the branch
`ppa/resolute`, so `debian/latest` keeps the plain 0.1.0-1 release.

The source upload is built with `debuild -S -sa`. dpkg-genchanges(1)
includes the orig tarball only when the upstream version differs from
the previous changelog entry's. Here both are 0.1.0, so without `-sa`
the first upload would arrive without the tarball, and Launchpad would
reject it. Launchpad builds the binaries itself and does not accept
.deb files ("Upload a package to a PPA" in the Launchpad manual).

Building for more Ubuntu series later needs a distinct version per
series, such as `0.1.0-1~ppa1~ubuntu24.04.1`, as the same Launchpad page
advises. Use the series number rather than its codename, because
codenames do not sort in release order.

### D31. CI builds the package from git; the PPA upload stays manual

`.github/workflows/ci.yml` only decides when to run and where results go.
The build itself is `scripts/ci-build-deb.sh`, so a CI failure can be
reproduced locally with the same command. The script was tested by
replaying the jobs in a fresh `ubuntu:26.04` container. It has two modes:

- `snapshot`, for pushes and pull requests, packages `main`'s HEAD with
  `debian/latest`'s packaging as `0.1.0+gitYYYYMMDD.SHA-1`. It shows early
  when an upstream change breaks the packaging, which a build of the last
  release would not.
- `release vX.Y.Z` rebuilds a tag with its newest `debian/X.Y.Z-N` tag.
  The orig tarball it produces is byte-identical to the one uploaded to
  Launchpad.

GitHub runs a tag's workflow from the tagged commit, and `v0.1.0`
predates the workflow and can no longer move (its orig tarball is on
Launchpad). A manual `workflow_dispatch` run with a tag input therefore
builds releases from older tags. The workflow defaults to
`contents: read`; only the release job gets `contents: write`. Inputs
reach shell scripts through environment variables, never as `${{ }}`
expressions inside `run:` (GitHub's script-injection guidance). Actions
are pinned to major versions (`checkout@v7`, `upload-artifact@v7`,
`download-artifact@v8`), the current ones on 2026-12-01. Pinning to
commit SHAs would be stricter but harder to keep current.

CI does not upload to the PPA. That would require a private signing key
in GitHub's secrets, and the upload signature exists to show that a
person approved the upload.

### D32. CI fails on lintian errors and warnings only

The CI build runs `lintian -I -E --fail-on error,warning`. Errors and
warnings are Debian Policy problems and must block a merge or release.
Info and experimental tags are printed in the log but do not fail the
job. CI installs whatever lintian Ubuntu currently ships, and a newer
lintian adding opinion-level tags should not turn the build red when
nothing in recmatch has changed. The stricter `-EvIL +pedantic` remains
the manual pre-release check (D24, D26). The first snapshot build already
shows why: it reports `I: unused-override initial-upload-closes-no-bugs`,
because a snapshot is not an initial upload. That is worth seeing, but
not worth failing on.

### D33. The orig tarball comes from `git archive`, not GitHub's download

Once the repository was public, GitHub's tag archive for v0.1.0 was
compared with our orig tarball. The files, their modes and even the
uncompressed tar stream are byte-identical, but the `.tar.gz` files are
not (`bd676225...` vs `3d989136...`): GitHub compresses with its own gzip.
Debian and Launchpad compare orig tarballs by the checksum of the
compressed file, so one release must have one orig tarball.

The orig tarball keeps coming from `git archive` of the signed release
tag (D16). That is reproducible by anyone with the repository and is
what CI's release build recreates. `uscan` and the watch file are used
to *detect* new upstream releases (`uscan --report`), not to download the
orig tarball for an upload. Downloading with uscan would produce a
tarball with a different checksum, which Launchpad would reject for any
version whose orig tarball it already has.
