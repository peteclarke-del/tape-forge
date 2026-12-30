"""A stand-in for GitHub's releases, on this computer."""

import hashlib
import http.server
import json
import os
import threading

import pytest

from tapeforge import update

PACKAGE = b"package" * 50_000


class GitHub:
    def __init__(self, address):
        self.address, self.files, self.asked = address, {}, []
        self.release("v9.0.0")

    def release(self, tag, names=("tapeforge_9.0.0_all.deb", update.SUMS), total=None):
        total = total or hashlib.sha256(PACKAGE).hexdigest()
        self.files = {"/tapeforge_9.0.0_all.deb": PACKAGE, f"/{update.SUMS}": f"{total}  {names[0]}\n".encode()}
        self.files["/latest"] = json.dumps({
            "tag_name": tag, "html_url": f"{self.address}/page", "body": "Reads more tapes.",
            "assets": [{"name": name, "browser_download_url": f"{self.address}/{name}",
                        "size": len(self.files[f"/{name}"])} for name in names if f"/{name}" in self.files],
        }).encode()


@pytest.fixture
def github(monkeypatch, tmp_path):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            fake.asked.append(self.path)
            data = fake.files.get(self.path)
            self.send_response(200 if data else 404)
            self.send_header("Content-Length", str(len(data or b"")))
            self.end_headers()
            self.wfile.write(data or b"")

        def log_message(self, *_args):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    fake = GitHub(f"http://127.0.0.1:{server.server_port}")
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    monkeypatch.setattr(update, "LATEST", f"{fake.address}/latest")
    monkeypatch.setattr(update, "TARGET", tmp_path / "package-target")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    update.TARGET.write_text("tapeforge_{version}_all.deb\n")
    yield fake
    server.shutdown()
    server.server_close()


@pytest.fixture
def pkexec(monkeypatch, tmp_path):
    """Set the exit code and message of a pkexec that installs nothing; gives back what it was asked to run."""
    folder, log = tmp_path / "bin", tmp_path / "asked"
    folder.mkdir()

    def answer(code=0, message=""):
        for name in ("pkexec", "apt-get"):
            tool = folder / name
            tool.write_text(f'#!/bin/sh\necho "$@" > "{log}"\necho "{message}" >&2\nexit {code}\n')
            tool.chmod(0o755)
    answer()
    answer.log = log
    monkeypatch.setenv("PATH", f"{folder}:{os.environ['PATH']}")
    monkeypatch.setattr(update.os, "geteuid", lambda: 1000)
    return answer
