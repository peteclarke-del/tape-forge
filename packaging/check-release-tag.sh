#!/usr/bin/env bash
# check-release-tag.sh TAG
#
# Fails unless TAG is v and the version, and the newest release in the
# AppStream metadata is that version too.

set -euo pipefail

project="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
version="$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "${project}/src/tapeforge/__init__.py")"
listed="$(grep -o '<release version="[^"]*"' "${project}"/data/*.metainfo.xml | head -n 1 | cut -d'"' -f2)"
if [[ "${1:-}" != "v${version}" || "${listed}" != "${version}" ]]; then
    echo "The tag is ${1:-missing}, the version ${version} and the newest listed release ${listed}." >&2
    exit 1
fi
