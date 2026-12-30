#!/usr/bin/env python3
"""Take the pictures for the README and the User Guide again, from the real window.

    tools/screenshots.py [FOLDER]

They go to src/tapeforge/guide/images unless a folder is given, each in light and
dark. The tapes and the sound card are made up. GTK draws the pictures itself, but
needs a display; xvfb-run will do.
"""

import os
import struct
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()  # not the user's own theme

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Graphene, Gtk  # noqa: E402

from tapeforge import __version__, update  # noqa: E402
from tapeforge.ui import guide, window  # noqa: E402


def spectrum(name):
    def block(flag, data):
        body = bytes([flag]) + data
        check = 0
        for byte in body:
            check ^= byte
        return struct.pack("<H", len(body) + 1) + body + bytes([check])

    def part(kind, title, data, a, b):
        head = bytes([kind]) + title.ljust(10).encode() + struct.pack("<HHH", len(data), a, b)
        return block(0, head) + block(255, data)
    return (part(0, name, bytes(212), 10, 212) + part(3, "screen", bytes(6912), 16384, 32768)
            + part(3, "code", bytes(range(256)) * 90, 32768, 32768))


def settle(seconds=0.5, until=None):
    context, end = GLib.MainContext.default(), time.monotonic() + (20 if until else seconds)
    while time.monotonic() < end and not (until and until()):
        while context.pending():
            context.iteration(False)
        time.sleep(0.01)
    if until:
        assert until(), "timed out"
        settle(seconds)


def play(tape, chosen, recording, progress, level, started):
    started()
    for step in range(200):
        progress(0.42 if step < 180 else 1)
        time.sleep(0.01)


class Camera:
    def __init__(self, folder, suffix):
        self.folder, self.suffix = folder, suffix

    def take(self, name, win, popover=None):
        settle()
        width, height = win.get_width(), win.get_height()
        snapshot = Gtk.Snapshot()
        Gtk.WidgetPaintable.new(win).snapshot(snapshot, width, height)
        if popover:  # it has a surface of its own
            surface = popover.get_surface()
            snapshot.translate(Graphene.Point().init(surface.get_position_x(), surface.get_position_y()))
            Gtk.WidgetPaintable.new(popover).snapshot(snapshot, popover.get_width(), popover.get_height())
        texture = win.get_renderer().render_texture(snapshot.to_node(), None)
        texture.save_to_png(str(self.folder / f"{name}{self.suffix}.png"))


def descendants(widget):
    child = widget.get_first_child()
    while child:
        yield child
        yield from descendants(child)
        child = child.get_next_sibling()


def shoot(application, camera):
    win = window.MainWindow(application)
    win.present()
    settle(until=lambda: win.outputs)
    camera.take("empty", win)

    def opened(path):
        win.open(path)
        settle(until=lambda: win.tape or win.problem)

    popover = next(w for w in descendants(win.machine) if isinstance(w, Gtk.Popover))
    popover.popup()
    settle()
    next(w for w in descendants(popover) if isinstance(w, Gtk.SearchEntry)).set_text("commodore")
    camera.take("computers", win, popover)
    popover.popdown()

    opened("Tapes/Moonbase.tap")
    win.set_focus(None)
    camera.take("tape", win)
    for page in ("sound", "output"):
        win.pages.set_visible_child_name(page)
        win.set_focus(None)
        camera.take(page, win)
    win.target.set_selected(1)
    win.set_focus(None)
    camera.take("computer", win)
    win.start_playing()
    camera.take("start", win)
    win.dialog.force_close()
    win.target.set_selected(0)
    win.pages.set_visible_child_name("tape")
    win.show_contents()
    camera.take("contents", win)
    win.dialog.force_close()
    win.play()
    settle(until=lambda: win.bar.get_fraction() > 0.4)
    camera.take("playing", win)
    settle(until=lambda: win.job is None)
    camera.take("played", win)
    win.dialog.force_close()
    win.save("Tapes/Moonbase.wav")
    settle(until=lambda: win.job is None)
    camera.take("saved", win)
    win.dialog.force_close()
    win.machine.set_selected(window.KEYS.index("c64") + 1)
    settle(until=lambda: win.problem)
    win.set_focus(None)
    camera.take("refused", win)
    opened("Tapes/Star Miner.prg")
    win.set_focus(None)
    camera.take("commodore", win)

    win.updater.release = update.Release("9.0.0", "", url="package", sums="sums")
    win.updater.phase, win.updater.message = "available", f"Tape Forge 9.0.0 is available. You have {__version__}."
    win.show_about()
    camera.take("update", win)
    win.about.force_close()

    book = guide.Guide(win)
    book.present()
    book.show_topic("The Tape Page")
    settle()
    book.set_focus(None)
    camera.take("guide", book)
    book.destroy()
    win.destroy()
    settle()


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else guide.GUIDE / "images").resolve()
    folder.mkdir(parents=True, exist_ok=True)
    window.output.outputs = lambda: [window.output.Output("usb", "USB Audio: Line Out", True, True)]
    window.output.play = play
    Adw.init()
    application = Adw.Application(application_id="org.example.TapeForgePictures",
                                  flags=Gio.ApplicationFlags.NON_UNIQUE)
    application.register(None)
    with tempfile.TemporaryDirectory() as scratch:
        os.chdir(scratch)  # so that the paths shown are short
        Path("Tapes").mkdir()
        Path("Tapes/Moonbase.tap").write_bytes(spectrum("Moonbase"))
        Path("Tapes/Star Miner.prg").write_bytes(b"\x01\x10" + bytes(range(256)) * 40)
        for scheme, suffix in ((Adw.ColorScheme.FORCE_LIGHT, ""), (Adw.ColorScheme.FORCE_DARK, "-dark")):
            Adw.StyleManager.get_default().set_color_scheme(scheme)
            shoot(application, Camera(folder, suffix))
        os.chdir(ROOT)


if __name__ == "__main__":
    main()
