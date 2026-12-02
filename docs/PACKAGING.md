# Packaging recmatch for Debian and Ubuntu

This document explains how recmatch becomes a `.deb`: what every file in
`debian/` does, the ideas behind them, and how a release reaches users
through a Launchpad PPA. The reasoning for individual choices is logged in
[`DECISIONS.md`](../DECISIONS.md) (D1–D30); this document is the overview.

References are to the Debian Policy Manual ("Policy §"), manual pages
("name(section)") and Debian Enhancement Proposals ("DEP-n").

## The big picture

```
 main branch            debian/latest branch            Launchpad
 (upstream code)        (upstream + debian/)            (production builder)
      |                        |
 git tag v0.1.0 ──git archive──> recmatch_0.1.0.orig.tar.gz
                               |
                 debian/ ──────┴──> dpkg-source ──> recmatch_0.1.0-1.dsc
                                                    recmatch_0.1.0-1.debian.tar.xz
                                         |
         local:  dpkg-buildpackage  ──> recmatch_0.1.0-1_all.deb   (quick check)
         clean:  sbuild + lintian + autopkgtest                    (the real check)
         PPA:    debuild -S -sa, debsign, dput ──> Launchpad builds the .deb
```

A Debian **source package** is the upstream tarball (`.orig.tar.gz`),
untouched, plus the packaging (`.debian.tar.xz`), described and checksummed
by a `.dsc` file. **Binary packages** (`.deb`) are built from it. Ubuntu
and Debian accept source and build the binaries on their own machines;
Launchpad does not accept `.deb` uploads at all.

The source format is `3.0 (quilt)` (`debian/source/format`). It keeps
upstream's tarball byte-for-byte and stores our work separately, so anyone
can verify the orig tarball against upstream's release. The alternative,
`3.0 (native)`, is for software that exists only as a Debian package and
has no separate upstream release.

### Branches (DEP-14)

| Branch or tag | Contains |
|---|---|
| `main` | Upstream code only. Release tags `v0.1.0`, ... |
| `debian/latest` | The release tree plus `debian/`. Tags `debian/0.1.0-1`, ... |
| `ppa/resolute` | `debian/latest` plus the PPA changelog entry (`0.1.0-1~ppa1`) |

Packaging lives on its own branch because the source tree must equal the
orig tarball exactly. When `debian/` sat on `main`, any later upstream
commit (even to `DECISIONS.md`) made `dpkg-source` refuse to build with
"unexpected upstream changes" (D15). `.gitattributes` marks `/debian`
`export-ignore`, so `git archive` never puts packaging into a release
tarball.

## The files in `debian/`

| File | Purpose |
|---|---|
| `control` | Metadata for the source package (first paragraph) and each binary package (following paragraphs): names, maintainer, dependencies, description. deb-src-control(5). |
| `changelog` | The package's version history. **Its top entry decides the version and target release** of every build. Written with `dch`, never by hand. Policy §4.4. |
| `copyright` | Licenses of every file, in the machine-readable DEP-5 format. Policy §12.5. |
| `rules` | The build recipe, a Makefile run by `dpkg-buildpackage`. Policy §4.9. |
| `source/format` | `3.0 (quilt)`, see above. |
| `watch` | Tells `uscan` where upstream publishes releases, so new versions are found automatically. debian-watch(5). |
| `upstream/metadata` | Links to upstream's bug tracker, repository and changelog (DEP-12). |
| `tests/control` | The autopkgtest suite: tests run against the *installed* package. |
| `tests/upstream-unittests` | Runs upstream's unit tests against the installed module, for every supported Python 3. |
| `tests/match-synthetic` | End-to-end test: generate data, run `recmatch`, check precision, recall, JSON output and exit codes. |
| `recmatch.manpages` | Tells `dh_installman` to install `recmatch.1`. |
| `recmatch.docs` | Installs `README.md` into `/usr/share/doc/recmatch/`. |
| `recmatch.examples` | Installs the example CSV files into `/usr/share/doc/recmatch/examples/`. |
| `clean` | Extra files for `dh_clean` to delete (the generated man page and egg-info). |
| `recmatch.lintian-overrides`, `source/lintian-overrides` | Lintian findings that are deliberate, each with a comment saying why. |
| `.gitignore` | Files that debhelper generates during a build. |

### `debian/rules`

```make
%:
	dh $@ --buildsystem=pybuild

execute_after_dh_auto_build:
	rst2man --strict docs/recmatch.1.rst recmatch.1

override_dh_installchangelogs:
	dh_installchangelogs CHANGELOG.md
```

`dh` runs debhelper's standard sequence of about 40 small tools
(`dh_auto_build`, `dh_auto_test`, `dh_installman`, ...). **pybuild** knows
how to build and test a `pyproject.toml` project for every Python 3
version Ubuntu supports. We only add two things: an
`execute_after_dh_auto_build` hook that generates the man page, and an
override that installs `CHANGELOG.md` as the upstream changelog (Policy
§12.7). The **compat level** is 13, set by `debhelper-compat (= 13)` in
`Build-Depends`. It pins debhelper's behaviour, so a newer debhelper does
not silently change the build. 13 is the newest stable level; 14 and 15
are still experimental (debhelper(7), "COMPATIBILITY LEVELS").

## Build-Depends vs Depends

The source paragraph of `debian/control` lists what is needed to *build*
the package. The binary paragraph lists what is needed to *run* it.

```
Build-Depends:                     Depends:
 debhelper-compat (= 13),           ${misc:Depends},
 dh-sequence-python3,               ${python3:Depends},
 pybuild-plugin-pyproject,
 python3-all,
 python3-docutils,
 python3-pytest <!nocheck>,
 python3-setuptools,
```

- **Build-Depends** (Policy §7.7) are installed into the build chroot and
  never reach users' machines. `python3-docutils` provides `rst2man` for
  the man page, `python3-all` brings every supported Python version so
  pybuild can test each one, and `python3-setuptools` is the build backend
  named in `pyproject.toml`.
- **`<!nocheck>`** is a build profile. `python3-pytest` is needed only to
  run the tests, so a build with `DEB_BUILD_PROFILES=nocheck` (for example
  when bootstrapping a new architecture) can skip installing it.
- **Depends** (Policy §7.2) is what apt installs alongside recmatch. We
  write no package names here by hand; the variables below fill it in.

### Substitution variables

`${...}` variables are filled in when the `.deb` is built, from
`debian/*.substvars` files that debhelper writes (deb-substvars(5)).

- **`${python3:Depends}`** is computed by `dh_python3`. It scans the
  installed files and finds pure-Python code that needs any Python 3, and
  nothing else, because recmatch uses only the standard library. The
  result is `python3:any`. The `:any` qualifier means a `python3` of
  *any* architecture satisfies it, which is correct for code that is not
  compiled.
- **`${misc:Depends}`** collects dependencies that individual debhelper
  tools add, for example on `debconf` if a package asked questions at
  install time. For recmatch it is empty, but it is always included so
  such dependencies are never lost.

The resulting binary package control file says only:

```
Depends: python3:any
```

Hand-writing `Depends: python3 (>= 3.10)` would be wrong in two ways: it
goes stale when the code changes, and it ignores the Python versions
Ubuntu actually supports.

`Architecture: all` means one `.deb` serves every CPU architecture, since
there is no compiled code. `tests/control` uses `@`, which means "the
binary packages this source builds".

## Version numbers

A Debian version is `[epoch:]upstream_version[-debian_revision]`
(Policy §5.6.12, deb-version(7)).

| Version | Meaning |
|---|---|
| `0.1.0-1` | Upstream 0.1.0, first Debian packaging of it. A packaging-only fix would be `0.1.0-2`. |
| `0.1.0-1~ppa1` | The PPA upload of `0.1.0-1`. |
| `0.1.0-1~ppa1~ubuntu24.04.1` | How a build for another Ubuntu series would be named. Each series needs a distinct version (Launchpad manual, "Upload a package to a PPA"). |
| `0.1.0+git20261201.bf307c0-1` | A CI snapshot of `main` after 0.1.0. |
| `1:0.1.0-1` | An **epoch** (`1:`), the last resort if the versioning scheme ever has to go backwards. It stays forever, so it is avoided. |

Comparison rules matter more than the format:

- `~` sorts **before everything, even the end of the string**, so
  `0.1.0-1~ppa1 < 0.1.0-1`. If Ubuntu ever ships a real `0.1.0-1`, apt
  replaces the PPA build with it.
- `+` sorts after the end of the string, so
  `0.1.0 < 0.1.0+git20261201...`, as a snapshot made after the release
  should.
- Check any comparison with `dpkg --compare-versions A lt B && echo yes`.

**Versions are immutable.** Once `0.1.0-1~ppa1` is in the PPA, that
version can never be uploaded again with different content, and
`recmatch_0.1.0.orig.tar.gz` must stay byte-for-byte identical for every
later `0.1.0-N` upload. Mistakes are fixed forward with a higher version;
there is no rollback.

## Local build vs clean chroot

| | `dpkg-buildpackage -us -uc` (local) | `sbuild` (clean chroot) |
|---|---|---|
| Where | Your own system | A fresh, minimal Ubuntu 26.04 unpacked from a tarball for every build (`unshare` mode, no root needed) |
| Build-Depends | Whatever you happen to have installed | Only what `debian/control` declares, resolved by apt |
| Catches | Packaging errors, failing tests | Also **missing Build-Depends**, accidental use of your environment, and target-release differences |
| Extras | — | Runs lintian and autopkgtest automatically (`~/.sbuildrc`) |
| Speed | Seconds | A few minutes |

A local build can pass because your machine has a tool that `control`
forgot to list. The clean chroot is how Launchpad and the Ubuntu archive
build, so it is the build that counts. Develop with the local build and
release only after an sbuild pass. CI's container build sits between the
two: it is clean, and its Build-Depends come from `apt-get build-dep`.

### Checks and what they cover

- **Build-time tests** (`dh_auto_test`, via pybuild and pytest): the code
  works in the build tree.
- **lintian**: the package follows Debian Policy and common practice.
  Severities are E(rror), W(arning), I(nfo), P(edantic) and X
  (experimental). O marks an override, M a masked tag. Releases are
  checked with `-EvIL +pedantic`.
- **autopkgtest**: the *installed* package works. It runs as a separate
  test bed with only the package and its test dependencies installed, and
  it fails on any output to stderr unless told otherwise (D27).
- **Container install test** (`scripts/test-deb-in-container.sh`): apt
  resolves the dependencies on a fresh system, and remove, purge and
  autoremove leave nothing behind.

## Publishing to the PPA

1. Add a changelog entry for the PPA version on `ppa/resolute`:
   `dch -b -v 0.1.0-1~ppa1 -D resolute "..."`. `-b` allows a version lower
   than the entry below it, the same pattern `dch --bpo` uses for
   backports.
2. Build the source package: `debuild -S -sa -us -uc`. `-S` means source
   only, since Launchpad builds the binaries. `-sa` includes the orig
   tarball. By default dpkg-genchanges(1) includes it only when the
   upstream version changed from the previous changelog entry, which it
   did not here.
3. Sign it: `debsign recmatch_0.1.0-1~ppa1_source.changes`. The key is
   chosen from the changelog's maintainer address, which must match the
   key's user ID and a confirmed address on Launchpad (D29). The `.changes`
   lists checksums of every file, so one signature covers the whole upload.
4. Upload it: `dput ppa:tituslee/recmatch recmatch_0.1.0-1~ppa1_source.changes`.
5. Launchpad emails an Accepted (or Rejected) notice, queues a build, then
   publishes the `.deb` into the PPA's apt repository, signed with the
   PPA's own key.

Ubuntu's `dput-ng` signs unsigned uploads automatically, even with
`--simulate`, using any passphrase gpg-agent has cached. Sign explicitly,
and never run a dry run on files someone else is meant to sign.

## Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request:

- **test**: unit tests and a strict man-page build on Ubuntu 26.04 (the
  target) and 24.04 (the oldest supported LTS).
- **deb**: `scripts/ci-build-deb.sh` in an Ubuntu 26.04 container builds
  the source and binary packages and runs lintian, failing on errors and
  warnings only. On `main` it builds a snapshot: `main`'s code with
  `debian/latest`'s packaging, which shows early when an upstream change
  breaks the packaging. On a `v*` tag it rebuilds that release; its orig
  tarball is byte-identical to the one uploaded to Launchpad.
- **release** (tags, or a manual run with a tag name for tags that predate
  the workflow): attaches the `.deb` and `SHA256SUMS` to the GitHub
  release, with release notes taken from `CHANGELOG.md`.

CI deliberately does **not** upload to the PPA. That would mean storing a
private signing key in GitHub's secrets, and the signature exists to prove
that a person reviewed and approved the upload. CI is the pre-flight
check; Launchpad is the production builder; the signed upload in between
stays manual.

## Releasing a new version

1. On `main`: update `__version__`, the man page's `:Version:` and
   `CHANGELOG.md`, then commit and `git tag -a vX.Y.Z`.
2. Create the orig tarball:
   `git archive --format=tar.gz --prefix=recmatch-X.Y.Z/ -o ../recmatch_X.Y.Z.orig.tar.gz vX.Y.Z`.
   Always make it this way (D33). GitHub's download of the same tag has
   identical files but different gzip bytes, so its checksum differs.
   `uscan --report` is for detecting new releases.
3. On `debian/latest`: merge the tag, then
   `dch -v X.Y.Z-1 "New upstream release."` and `dch -r -D resolute ""`.
4. Build with `sbuild`. It must report lintian and autopkgtest as passing.
   Then tag `debian/X.Y.Z-1`.
5. Push the branches and tags. CI attaches the `.deb` to the release.
6. Follow "Publishing to the PPA" with `X.Y.Z-1~ppa1`.

## Lessons learned

These problems all came up while building this package; each is now
handled by the files above.

- **File modes are part of the package.** WSL mounted Windows files as
  executable, so every file was committed with mode 755. Lintian would
  have flagged executable data files. Fixed in `/etc/wsl.conf` with
  `fmask=133`, which made files 644 again. Editing a file from the Windows
  side can still drop the executable bit from a script, so check `ls -l`
  after editing.
- **The source tree must equal the orig tarball**, which is why packaging
  moved to its own branch (DEP-14).
- **`export-ignore` applies to every `git archive` of a tree that
  contains the attribute.** The CI script's first run exported an empty
  `debian/` from `debian/latest`. Archiving the subtree
  (`debian/latest:debian`) avoids it.
- **A changelog left at `UNRELEASED`** builds locally, but sbuild's
  lintian reports it as an error. Run `dch -r` before a release build.
- **autopkgtest treats stderr as failure.** Redirect expected messages
  rather than allowing all stderr, so real warnings still fail (D27).
- **The first PPA upload needs `-sa`**, or the orig tarball is left out
  and Launchpad rejects the upload.
- **Identity has to line up in three places**: the changelog address, the
  OpenPGP key's user ID, and a confirmed address on Launchpad. GitHub's
  noreply address cannot receive Launchpad's encrypted confirmation email.
- **Once an orig tarball is uploaded, its release tag is frozen.** Before
  the first upload, tags could be moved freely; afterwards, never.
- **Same content does not mean same checksum.** GitHub's tag tarball and
  `git archive` contain the identical tar stream but compress it
  differently. Archives compare checksums of the compressed file, so each
  release needs one source of truth for its orig tarball.
- **A local replay must match the real environment.** The release job's
  notes extraction passed locally in an `ubuntu:26.04` container but
  published an empty release body on GitHub. The container's `awk` is
  mawk; the GitHub runner's is gawk, which reads `"\["` in a string as a
  plain `[`. The fix compares plain strings with `index()`, and the job
  now fails if the notes come out empty instead of publishing them.
- **Release runs must not share a concurrency group with branch pushes.**
  With one group per branch and `cancel-in-progress`, a push to `main`
  cancelled a run while a release run was in progress. Release runs now
  have their own group and are never cancelled.

