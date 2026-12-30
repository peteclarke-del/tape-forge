"""Update an installed copy from the latest release on GitHub.

Nothing is asked of GitHub until the user asks for a check. The package is checked
against the release's SHA256SUMS, then installed by apt through pkexec, which asks
for the password. A copy that did not come from the package has no `package-target`
beside it, and is sent to the release page instead.
"""

import hashlib
import http.client
import json
import os
import re
import shlex
import shutil
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from . import HOMEPAGE, __version__
from .errors import TapeError

LATEST = HOMEPAGE.replace("//github.com/", "//api.github.com/repos/") + "/releases/latest"
TARGET = Path(__file__).resolve().parents[1] / "package-target"  # written by packaging/build-deb.sh
SUMS = "SHA256SUMS"
MOST_TEXT = 1 << 20
MOST_NOTES = 1500
CHUNK = 1 << 16
DISMISSED, REFUSED = 126, 127  # pkexec's exit codes


class UpdateError(TapeError):
    """The update could not be checked for or installed; the text is for the user."""


class Dismissed(UpdateError):
    """The password prompt was closed."""


@dataclass(frozen=True)
class Release:
    version: str
    page: str
    notes: str = ""
    package: str = ""  # its file name, or empty if there is none for this copy
    url: str = ""
    sums: str = ""
    size: int = 0

    @property
    def installable(self):
        return bool(self.url and self.sums)


def target():
    """The package's file name with {version} in it, or None for a copy that is not installed from one."""
    try:
        name = TARGET.read_text().strip()
    except OSError:
        return None
    return name if "{version}" in name and name.endswith(".deb") else None


def numbers(version):
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", version)
    return tuple(map(int, match.groups())) if match else None


def _open(url):
    request = urllib.request.Request(url, headers={"User-Agent": f"TapeForge/{__version__} (+{HOMEPAGE})"})
    try:
        return urllib.request.urlopen(request, timeout=30)
    except urllib.error.HTTPError as error:
        error.close()
        if error.code == 404:
            raise UpdateError("GitHub has no release to offer.") from error
        if error.code in (403, 429):
            raise UpdateError("GitHub is refusing requests for now; try again later.") from error
        raise UpdateError(f"GitHub sent an unexpected reply (HTTP {error.code}).") from error
    except (OSError, http.client.HTTPException) as error:
        raise UpdateError(f"GitHub could not be reached: {getattr(error, 'reason', error)}.") from error


def _text(url):
    try:
        with _open(url) as reply:
            return reply.read(MOST_TEXT).decode("utf-8", "replace")
    except (OSError, http.client.HTTPException) as error:
        raise UpdateError(f"The connection to GitHub was lost: {error}.") from error


def check():
    """The latest release if it is newer than this copy, else None."""
    try:
        reply = json.loads(_text(LATEST))
        version = numbers(reply["tag_name"])
        files = {item["name"]: item for item in reply["assets"]}
    except (ValueError, KeyError, TypeError) as error:
        raise UpdateError("GitHub's reply could not be read.") from error
    if version is None:
        raise UpdateError(f"The latest release, {reply['tag_name']}, has no version number.")
    if version <= numbers(__version__):
        return None
    version = ".".join(map(str, version))
    notes = (reply.get("body") or "").strip()
    if len(notes) > MOST_NOTES:
        notes = notes[:MOST_NOTES].rstrip() + "…"
    name = (target() or "").replace("{version}", version)
    package, sums = files.get(name), files.get(SUMS)
    if not (package and sums):
        return Release(version, reply["html_url"], notes)
    return Release(version, reply["html_url"], notes, name, package["browser_download_url"],
                   sums["browser_download_url"], package["size"])


def folder():
    cache = os.environ.get("XDG_CACHE_HOME", "")
    return (Path(cache) if os.path.isabs(cache) else Path.home() / ".cache") / "tapeforge/updates"


def download(release, progress=lambda fraction: None):
    """Fetch the package and check it. progress(fraction) can raise to stop it."""
    wanted = re.search(rf"^([0-9a-f]{{64}}) [ *]{re.escape(release.package)}$", _text(release.sums), re.MULTILINE)
    if not wanted:
        raise UpdateError(f"The release's {SUMS} does not list the package.")
    path = folder() / release.package
    part = path.with_name(path.name + ".part")
    digest, done = hashlib.sha256(), 0
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with part.open("wb") as file, _open(release.url) as reply:
            while chunk := reply.read(CHUNK):
                file.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                progress(min(done / release.size, 1) if release.size else 0)
        if digest.hexdigest() != wanted[1]:
            raise UpdateError("The package does not match its published checksum, so it was not installed. Try again.")
        part.replace(path)
    except (OSError, http.client.HTTPException) as error:
        raise UpdateError(f"The package could not be downloaded: {error}.") from error
    finally:
        part.unlink(missing_ok=True)
    return path


def install(package):
    """Install the package, however long the password takes, then delete it."""
    by_hand = f"To install it in a terminal: sudo apt install {shlex.quote(str(package))}"
    apt, pkexec = shutil.which("apt-get"), shutil.which("pkexec")
    if not apt or not (pkexec or os.geteuid() == 0):
        raise UpdateError(f"apt-get and pkexec are needed to install the package. {by_hand}")
    command = [apt, "install", "--yes", str(package)]
    if os.geteuid() != 0:
        command.insert(0, pkexec)
    try:
        result = subprocess.run(command, capture_output=True, text=True)
    except OSError as error:
        raise UpdateError(f"The package could not be installed: {error}. {by_hand}") from error
    if result.returncode == DISMISSED:
        raise Dismissed("The password prompt was closed, so nothing was installed.")
    if result.returncode == REFUSED:
        raise UpdateError(f"The system did not allow the installation. {by_hand}")
    if result.returncode:
        reason = (result.stderr or result.stdout).strip().splitlines() or [f"apt-get stopped with {result.returncode}"]
        raise UpdateError(f"The package could not be installed: {reason[-1]}. {by_hand}")
    package.unlink(missing_ok=True)
