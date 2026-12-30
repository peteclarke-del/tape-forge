import re
import subprocess
from pathlib import Path

import pytest

from github import github, pkexec  # noqa: F401
from tapeforge import __version__, cli, update

ROOT = Path(__file__).parents[1]


def test_a_newer_release_is_offered(github):
    release = update.check()
    assert (release.version, release.package, release.installable) == ("9.0.0", "tapeforge_9.0.0_all.deb", True)
    assert release.notes == "Reads more tapes."


@pytest.mark.parametrize("tag", [f"v{__version__}", "v0.0.9"])
def test_the_same_or_an_older_release_is_not(github, tag):
    github.release(tag)
    assert update.check() is None


def test_versions_compare_as_numbers():
    assert update.numbers("v0.10.0") > update.numbers("0.9.0")
    assert update.numbers(__version__)
    for tag in ("latest", "v1.0", "v1.0.0-rc1", "v1.0.0.1"):
        assert update.numbers(tag) is None


def test_a_check_that_fails_says_so(github):
    github.release("nightly")
    with pytest.raises(update.UpdateError, match="nightly, has no version"):
        update.check()
    github.files["/latest"] = b"<html>"
    with pytest.raises(update.UpdateError, match="could not be read"):
        update.check()
    github.files.clear()
    with pytest.raises(update.UpdateError, match="no release"):
        update.check()


def test_no_connection(monkeypatch):
    monkeypatch.setattr(update, "LATEST", "http://127.0.0.1:1/latest")
    with pytest.raises(update.UpdateError, match="could not be reached"):
        update.check()


def test_a_copy_that_is_not_installed_cannot_update_itself(github):
    update.TARGET.unlink()
    assert not update.check().installable


def test_a_release_without_checksums_is_not_installed(github):
    github.release("v9.0.0", names=("tapeforge_9.0.0_all.deb",))
    assert not update.check().installable


def test_download(github):
    seen = []
    path = update.download(update.check(), seen.append)
    assert path == update.folder() / "tapeforge_9.0.0_all.deb"
    assert path.read_bytes() == github.files["/tapeforge_9.0.0_all.deb"]
    assert seen == sorted(seen) and seen[-1] == 1


def test_a_damaged_download_is_thrown_away(github):
    github.release("v9.0.0", total="0" * 64)
    with pytest.raises(update.UpdateError, match="does not match"):
        update.download(update.check())
    assert not list(update.folder().iterdir())


def test_a_stopped_download_leaves_nothing(github):
    def stop(_fraction):
        raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        update.download(update.check(), stop)
    assert not list(update.folder().iterdir())


def test_install(github, pkexec):
    path = update.download(update.check())
    update.install(path)
    assert re.fullmatch(rf"\S*/apt-get install --yes {re.escape(str(path))}\n", pkexec.log.read_text())
    assert not path.exists()


@pytest.mark.parametrize("code, problem, message", [
    (126, update.Dismissed, "nothing was installed"),
    (127, update.UpdateError, "did not allow.*sudo apt install"),
    (100, update.UpdateError, "E: broken.*sudo apt install"),
])
def test_an_installation_that_fails_keeps_the_package(github, pkexec, code, problem, message):
    path = update.download(update.check())
    pkexec(code, "E: broken")
    with pytest.raises(problem, match=message):
        update.install(path)
    assert path.exists()


def test_command_line(github, pkexec, capsys):
    assert cli.main(["update", "--check"]) == 0
    assert "9.0.0 is available" in capsys.readouterr().out
    assert not pkexec.log.exists()
    assert cli.main(["update"]) == 0
    assert "Installed Tape Forge 9.0.0" in capsys.readouterr().out
    update.TARGET.unlink()
    assert cli.main(["update"]) == 1
    assert "/page" in capsys.readouterr().err


def test_the_package_names_the_file_the_updater_asks_for(tmp_path):
    if subprocess.run(["which", "dpkg-deb"], capture_output=True).returncode:
        pytest.skip("dpkg-deb is not installed")
    subprocess.run([ROOT / "packaging/build-deb.sh", tmp_path], check=True, capture_output=True)
    package, = tmp_path.iterdir()
    subprocess.run(["dpkg-deb", "-x", package, tmp_path / "root"], check=True)
    name = (tmp_path / "root/usr/lib/tapeforge/package-target").read_text().strip()
    assert name.replace("{version}", __version__) == package.name
    assert (tmp_path / "root/usr/lib/tapeforge/tapeforge/update.py").exists()
