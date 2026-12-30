#!/usr/bin/env bash
# build-deb.sh [OUTPUT_DIR]
#
# Builds the Debian and Ubuntu package, in dist/ unless told otherwise.

set -euo pipefail

project="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
output="${1:-${project}/dist}"
mkdir -p "${output}"
version="$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "${project}/src/tapeforge/__init__.py")"
app=com.github.pclarke.TapeForge

work="$(mktemp -d)"
trap 'rm -r -- "${work}"' EXIT
root="${work}/root"
share="${root}/usr/share"

(cd "${project}/src" && find tapeforge -type f \
    \( -name '*.py' -o -name '*.md' -o -name '*.png' -o -name '*.svg' \) -print0) |
    while IFS= read -r -d '' file; do
        install -D -m 0644 "${project}/src/${file}" "${root}/usr/lib/tapeforge/${file}"
    done
# The updater asks a newer release for the file of this name.
echo "tapeforge_{version}_all.deb" > "${root}/usr/lib/tapeforge/package-target"
install -D -m 0755 "${project}/packaging/tapeforge" "${root}/usr/bin/tapeforge"
install -D -m 0644 "${project}/data/${app}.desktop" "${share}/applications/${app}.desktop"
install -D -m 0644 "${project}/data/${app}.metainfo.xml" "${share}/metainfo/${app}.metainfo.xml"
icon="icons/hicolor/scalable/apps/${app}.svg"
install -D -m 0644 "${project}/src/tapeforge/${icon}" "${share}/${icon}"
install -D -m 0644 "${project}/docs/computers.md" "${share}/doc/tapeforge/computers.md"
install -D -m 0644 "${project}/LICENSE" "${share}/doc/tapeforge/copyright"

install -d "${root}/DEBIAN"
install -m 0755 "${project}/packaging/postinst" "${root}/DEBIAN/postinst"
install -m 0755 "${project}/packaging/postinst" "${root}/DEBIAN/postrm"
install -m 0755 "${project}/packaging/prerm" "${root}/DEBIAN/prerm"
chmod -R u=rwX,go=rX "${root}"

cat > "${root}/DEBIAN/control" <<CONTROL
Package: tapeforge
Version: ${version}
Section: sound
Priority: optional
Architecture: all
Installed-Size: $(du -sk "${root}/usr" | cut -f1)
Maintainer: Pete Clarke <peteclarke-del@users.noreply.github.com>
Depends: python3 (>= 3.11), python3-numpy
Recommends: python3-gi, gir1.2-gtk-4.0, gir1.2-adw-1 (>= 1.6), pipewire-bin, pkexec
Homepage: https://github.com/peteclarke-del/tape-forge
Description: Turn 8-bit tape images into audio for a real cassette
 Tape Forge turns a tape image for an 8-bit computer into a WAV file for
 recording on a real cassette, or plays it into a cassette deck or the
 computer itself. It has a window and a command line.
CONTROL

package="${output}/tapeforge_${version}_all.deb"
dpkg-deb --root-owner-group -Zxz --build "${root}" "${package}" >/dev/null
echo "Created ${package}"
