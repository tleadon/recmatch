#!/bin/bash
# SPDX-FileCopyrightText: 2026 Tito Leadon
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Install a recmatch .deb into a fresh Ubuntu container, exercise it, then
# remove and purge it and check that nothing is left behind.
#
# usage: scripts/test-deb-in-container.sh RECMATCH.deb ORIG.tar.gz [IMAGE]
#
# Uses podman if available, otherwise docker. IMAGE defaults to the official
# ubuntu:26.04 image. Both files are mounted read-only into the container.
set -euo pipefail

if [ $# -lt 2 ]; then
    sed -n '6,11p' "$0" >&2
    exit 2
fi
deb=$(realpath "$1")
orig=$(realpath "$2")
image=${3:-docker.io/library/ubuntu:26.04}
engine=$(command -v podman || command -v docker)

"$engine" run --rm --interactive \
    --volume "$deb:/pkgs/$(basename "$deb"):ro" \
    --volume "$orig:/pkgs/orig.tar.gz:ro" \
    "$image" bash -s "$(basename "$deb")" <<'INSIDE'
set -euo pipefail
deb=/pkgs/$1
step() { printf '\n=== %s ===\n' "$*"; }
export DEBIAN_FRONTEND=noninteractive

step "fresh system"
grep PRETTY_NAME /etc/os-release
dpkg-query -W -f='${db:Status-Abbrev}' python3 2>/dev/null | grep -q '^ii' \
    && echo "python3 already installed" \
    || echo "python3 not installed: apt must pull it in from Depends"

step "install with apt"
apt-get update -qq
apt-get install -y -qq --no-install-recommends "$deb" 2>&1 \
    | grep -E "^(Selecting|Setting up) " | sed 's/ \.\.\.$//'
dpkg-query -W -f='${Package} ${Version} ${db:Status-Abbrev}\n' recmatch

step "files installed"
dpkg -L recmatch | grep -vE '/$|^/\.$' || true

step "byte-compiled by the postinst (py3compile), not shipped"
find /usr/lib/python3/dist-packages/recmatch -name '*.pyc' | wc -l

step "recmatch --version and --help"
recmatch --version
recmatch --help | head -4

step "upstream test suite against the installed module"
mkdir -p /tmp/src
tar xzf /pkgs/orig.tar.gz -C /tmp/src --strip-components=1
cd /tmp/src
python3 -c 'import recmatch; print("importing", recmatch.__file__)'
python3 -m unittest discover -s tests 2>&1 | tail -3

step "example run"
recmatch examples/people_a.csv examples/people_b.csv \
    --right-name first,last --right-date born --right-id ref
cd /

step "apt remove"
apt-get remove -y -qq recmatch 2>&1 | grep -E "^Removing" || true
hash -r   # forget bash's cached location of the command
if command -v recmatch >/dev/null || [ -e /usr/bin/recmatch ]; then
    echo "FAIL: recmatch still installed"; exit 1
fi
echo "recmatch is no longer on PATH"
test ! -e /usr/lib/python3/dist-packages/recmatch \
    && echo "module directory removed, including the generated .pyc files"

step "apt purge and autoremove"
apt-get purge -y -qq recmatch 2>&1 | grep -E "^(Purging|Removing)" || true
apt-get autoremove -y -qq 2>&1 | grep -cE "^Removing" \
    | xargs -I{} echo "{} automatically installed dependencies removed"
dpkg-query -W -f='${db:Status-Abbrev}\n' recmatch 2>/dev/null \
    || echo "recmatch unknown to dpkg"

step "leftover files"
left=$(find / -xdev \( -path /proc -o -path /pkgs -o -path /tmp \) -prune \
       -o -name '*recmatch*' -print)
if [ -n "$left" ]; then echo "FAIL: $left"; exit 1; fi
echo "none"

step "all container checks passed"
INSIDE
