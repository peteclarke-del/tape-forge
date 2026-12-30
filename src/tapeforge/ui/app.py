"""The application."""

import os
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, Gtk  # noqa: E402

from .window import APPLICATION_ID, MainWindow  # noqa: E402

ICONS = Path(__file__).resolve().parent.parent / "icons"
INSTALLED = "/usr/bin/tapeforge"


class Application(Adw.Application):
    restart = False  # set after an update

    def __init__(self):
        super().__init__(application_id=APPLICATION_ID, flags=Gio.ApplicationFlags.HANDLES_OPEN)
        self.set_accels_for_action("window.close", ["<Control>q"])
        self.set_accels_for_action("win.open", ["<Control>o"])
        self.set_accels_for_action("win.guide", ["F1"])

    def do_startup(self):
        Adw.Application.do_startup(self)
        Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(str(ICONS))
        Gtk.Window.set_default_icon_name(APPLICATION_ID)

    def _window(self):
        window = self.get_active_window() or MainWindow(self)
        window.present()
        return window

    def do_activate(self):
        self._window()

    def do_open(self, files, _count, _hint):
        self._window().open(files[0].get_path())


def main(path=None):
    application = Application()
    code = application.run([sys.argv[0], *([str(path)] if path else [])])
    if application.restart:
        os.execv(INSTALLED, [INSTALLED, "gui"])
    return code


def run():
    return main(sys.argv[1] if len(sys.argv) > 1 else None)
