#!/bin/bash
# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Build recmatch's Debian source and binary packages from git, then check
# them with lintian. CI runs this; it works the same on a developer machine.
#
# usage: scripts/ci-build-deb.sh snapshot
#            main's HEAD packaged with debian/ from the debian/latest branch,
#            versioned 0.1.0+git20261201.abc1234-1 so it sorts after 0.1.0.
#        scripts/ci-build-deb.sh release v0.1.0
#            the tagged release with its newest debian/0.1.0-N packaging tag.
#
# Needs the full history (all tags, and debian/latest as a local or
# origin/ branch). Run as root, it installs the Build-Depends with apt;
# otherwise they must already be installed. Results go to ./ci-out/.
set -euo pipefail

usage() { sed -n '8,13p' "$0" >&2; exit 2; }
mode=${1:-}
repo=$(git rev-parse --show-toplevel)
cd "$repo"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

case $mode in
snapshot)
    upstream_ref=HEAD
    debian_ref=$(git rev-parse --verify -q origin/debian/latest || git rev-parse --verify debian/latest)
    base=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' src/recmatch/__init__.py)
    upstream_version=$base+git$(git log -1 --format=%cd --date=format:%Y%m%d).$(git rev-parse --short=7 HEAD)
    ;;
release)
    tag=${2:-}; [[ $tag == v?* ]] || usage
    upstream_ref=$tag
    upstream_version=${tag#v}
    debian_ref=$(git tag -l "debian/$upstream_version-*" --sort=-version:refname | head -n1)
    [ -n "$debian_ref" ] || { echo "no debian/$upstream_version-* tag" >&2; exit 1; }
    ;;
*) usage ;;
esac

# Recreate the orig tarball exactly as it was made for the release, and lay
# the packaging on top of it, like dpkg-source -x would.
src=$work/recmatch-$upstream_version
git archive --format=tar.gz --prefix="recmatch-$upstream_version/" \
    -o "$work/recmatch_$upstream_version.orig.tar.gz" "$upstream_ref"
tar -xzf "$work/recmatch_$upstream_version.orig.tar.gz" -C "$work"
# Archive the debian subtree rather than the commit: the root .gitattributes
# says "/debian export-ignore" (to keep it out of release tarballs), which
# would otherwise make this export empty.
git archive --prefix=debian/ "$debian_ref:debian" | tar -x -C "$src"
echo "upstream: $upstream_ref ($upstream_version)  packaging: $(git describe --always --tags "$debian_ref")"

cd "$src"
if [ "$mode" = snapshot ]; then
    # Sign the snapshot entry as the Maintainer, so lintian does not mistake
    # it for a non-maintainer upload.
    maintainer=$(sed -n 's/^Maintainer: //p' debian/control)
    export DEBFULLNAME=${maintainer% <*} DEBEMAIL=${maintainer##*<}
    DEBEMAIL=${DEBEMAIL%>}
    dch --newversion "$upstream_version-1" \
        --distribution "$(dpkg-parsechangelog -S Distribution)" \
        "CI snapshot build of upstream commit $(git -C "$repo" rev-parse --short=12 HEAD)."
fi

if [ "$(id -u)" -eq 0 ]; then
    apt-get build-dep -y -qq ./ >/dev/null
fi
dpkg-buildpackage -us -uc
changes=$work/recmatch_$(dpkg-parsechangelog -S Version)_$(dpkg --print-architecture).changes
cd "$work"

# --- lintian ---------------------------------------------------------------
# Fail only on errors and warnings: those are real Debian Policy problems.
# Info and experimental tags are shown but do not fail, so a newer lintian
# adding opinions cannot break the build on its own.
lintian -I -E --fail-on error,warning "$changes"

mkdir -p "$repo/ci-out"
cp ./*.deb ./*.dsc ./*.debian.tar.* ./*.orig.tar.gz ./*.buildinfo ./*.changes "$repo/ci-out/"
echo "results in ci-out/:"; ls -1 "$repo/ci-out"
