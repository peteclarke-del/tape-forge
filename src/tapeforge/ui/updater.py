"""Update the application from its About window.

The main window keeps the one Updater, so an update carries on when About is closed
and is shown again when it is reopened.
"""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from .. import __version__, update  # noqa: E402
from .job import Job  # noqa: E402

NAME = "Tape Forge"
CHECK = "Check for Application Updates"
WAIT = "Wait until the recording has finished."


class Updater:
    def __init__(self, window):
        self.window = window
        self.phase, self.message = "idle", ""
        self.release, self.job, self.controls, self.dialog = None, None, None, None

    def _set(self, phase, message=""):
        self.phase, self.message = phase, message
        if self.controls:
            self.controls.refresh()

    def _run(self, work, done, failed="failed"):
        def look():
            if self.controls:
                self.controls.refresh()
            if job.running:
                return GLib.SOURCE_CONTINUE
            self.job = None
            if job.stopped:
                self._set("available", "The download was stopped.")
            elif job.error:
                self._set(failed, job.error)
            else:
                done(job.result)
            return GLib.SOURCE_REMOVE
        job = self.job = Job(work)
        job.start()
        GLib.timeout_add(100, look)

    def check(self):
        def found(release):
            self.release = release
            if release is None:
                self._set("idle", f"{NAME} {__version__} is the newest version.")
                return
            message = f"{NAME} {release.version} is available. You have {__version__}."
            if not release.installable:
                message += (" This release has no package for this computer." if update.target() else
                            " This copy was not installed from the package, so it cannot update itself.")
            self._set("available", message)
        self.release = None
        self._set("checking", "Asking GitHub for the newest version")
        self._run(lambda _job: update.check(), found)

    def confirm(self):
        """Ask before anything is downloaded."""
        size = f" ({GLib.format_size(self.release.size)})" if self.release.size else ""
        body = (f"The package{size} is downloaded from GitHub, checked and installed, which asks for your "
                f"password.\n\n{self.release.notes}").strip()
        self.dialog = Adw.AlertDialog(heading=f"Update to {NAME} {self.release.version}?", body=body)
        self.dialog.add_response("cancel", "Cancel")
        self.dialog.add_response("update", "Download and Install")
        self.dialog.set_response_appearance("update", Adw.ResponseAppearance.SUGGESTED)
        self.dialog.set_default_response("update")
        self.dialog.connect("response::update", lambda *_: self.install())
        self.dialog.present(self.window)

    def install(self):
        if self.window.job:
            self._set("available", WAIT)
            return
        release = self.release

        def downloaded(package):
            self._set("installing", "Installing. The system asks for your password.")
            self._run(lambda _job: self._install(package), installed)

        def installed(problem):
            if problem:
                self._set("available", problem)
                return
            self._set("installed", f"{NAME} {release.version} is installed. Restart to use it.")
            if not self.controls:
                self._offer_restart()
        self._set("downloading", "Downloading the package")
        self._run(lambda job: update.download(release, job.progress), downloaded)

    @staticmethod
    def _install(package):
        try:
            update.install(package)
        except update.Dismissed as error:
            return str(error)

    def _offer_restart(self):
        self.dialog = Adw.AlertDialog(heading="Update installed", body=self.message)
        self.dialog.add_response("later", "Later")
        self.dialog.add_response("restart", "Restart")
        self.dialog.set_response_appearance("restart", Adw.ResponseAppearance.SUGGESTED)
        self.dialog.connect("response::restart", lambda *_: self.restart())
        self.dialog.present(self.window)

    def restart(self):
        if self.window.job:
            self._set("installed", WAIT)
            return
        application = self.window.get_application()
        application.restart = True
        application.quit()

    def stop(self):
        if self.job:
            self.job.stop()

    def open_page(self):
        Gtk.UriLauncher.new(self.release.page).launch(self.window, None, None)


class Controls(Gtk.Box):
    """The button, message and progress that go into the About window."""

    def __init__(self, updater):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=6)
        self.updater = updater
        self.button = Gtk.Button(halign=Gtk.Align.CENTER, css_classes=["pill"])
        self.button.connect("clicked", lambda _button: self._clicked())
        self.bar = Gtk.ProgressBar(margin_start=36, margin_end=36)
        self.stop_button = Gtk.Button(label="Stop", halign=Gtk.Align.CENTER, css_classes=["pill"])
        self.stop_button.connect("clicked", lambda _button: updater.stop())
        self.status = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=44, selectable=True,
                                focusable=False, css_classes=["dim-label"])
        for part in (self.button, self.bar, self.stop_button, self.status):
            self.append(part)
        self.refresh()

    def refresh(self):
        updater, phase = self.updater, self.updater.phase
        self.status.set_label(updater.message)
        self.status.set_visible(bool(updater.message))
        self.bar.set_visible(phase == "downloading")
        self.stop_button.set_visible(phase == "downloading")
        if phase == "downloading" and updater.job:
            self.bar.set_fraction(updater.job.fraction)
        self.button.set_visible(phase not in ("downloading", "installing"))
        self.button.set_sensitive(phase != "checking")
        label, suggested = CHECK, False
        if phase == "available":
            suggested = updater.release.installable
            label = f"Update to {updater.release.version}" if suggested else "Open the Release Page"
        elif phase == "installed":
            label, suggested = f"Restart {NAME}", True
        self.button.set_label(label)
        self.button.set_css_classes(["pill", "suggested-action"] if suggested else ["pill"])

    def _clicked(self):
        updater = self.updater
        if updater.phase == "installed":
            updater.restart()
        elif updater.phase != "available":
            updater.check()
        elif updater.release.installable:
            updater.confirm()
        else:
            updater.open_page()


def add_to(about, updater):
    """Put the controls under the version. AboutDialog has no place for them, so find it by its style class.

    The dialog only takes its content as a child once it is shown.
    """
    version = _find(about.get_child(), "app-version")
    if version:
        updater.controls = Controls(updater)
        version.get_parent().insert_child_after(updater.controls, version)
        about.connect("closed", lambda _about: setattr(updater, "controls", None))


def _find(widget, style):
    if widget.has_css_class(style):
        return widget
    child = widget.get_first_child()
    while child:
        if found := _find(child, style):
            return found
        child = child.get_next_sibling()
    return None
