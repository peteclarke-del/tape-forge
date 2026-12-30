"""The main window: choose a tape, look at it, save it as audio."""

from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from .. import HOMEPAGE, __version__, output  # noqa: E402
from ..convert import Options, Recording, cassette, clock, load, write  # noqa: E402
from ..formats import SUFFIXES  # noqa: E402
from ..machines import MACHINES, connection  # noqa: E402
from .guide import Guide  # noqa: E402
from .job import Job  # noqa: E402
from .updater import NAME, Updater, add_to  # noqa: E402

APPLICATION_ID = "com.github.pclarke.TapeForge"
KEYS = tuple(MACHINES)
RATES = (44100, 48000, 96000)
WAVES = ("auto", "square", "sine")
PAGES = (("tape", "Tape", "media-tape-symbolic"), ("sound", "Sound", "audio-volume-high-symbolic"),
         ("output", "Output", "audio-headphones-symbolic"))
MOST_BLOCKS = 200
LOOK_FOR_OUTPUTS = 3  # seconds


def _button(label, *classes, clicked=None, **properties):
    button = Gtk.Button(label=label, css_classes=["pill", *classes], **properties)
    if clicked:
        button.connect("clicked", lambda _button: clicked())
    return button


def _icon_button(icon, tooltip, clicked):
    button = Gtk.Button(icon_name=icon, tooltip_text=tooltip, valign=Gtk.Align.CENTER, css_classes=["flat"])
    button.connect("clicked", lambda _button: clicked())
    return button


def _names(**label):
    """Show each choice's name. The stock list cuts them off at 20 letters."""
    def setup(_factory, item):
        item.set_child(Gtk.Label(xalign=0, **label))

    def bind(_factory, item):
        item.get_child().set_text(item.get_item().get_string())
    factory = Gtk.SignalListItemFactory()
    factory.connect("setup", setup)
    factory.connect("bind", bind)
    return factory


def _choice(title, items, changed, subtitle=""):
    row = Adw.ComboRow(title=title, subtitle=subtitle, model=Gtk.StringList.new(items),
                       expression=Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"),
                       factory=_names(ellipsize=Pango.EllipsizeMode.END),
                       list_factory=_names(width_chars=max(map(len, items), default=0)))
    row.connect("notify::selected", lambda *_: changed())
    return row


def _spin(title, subtitle, value, low, high, changed, step=1, digits=0):
    row = Adw.SpinRow(title=title, subtitle=subtitle, digits=digits, adjustment=Gtk.Adjustment(
        value=value, lower=low, upper=high, step_increment=step, page_increment=step * 10))
    row.connect("notify::value", lambda *_: changed())
    return row


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, application):
        super().__init__(application=application, title=NAME, default_width=720, default_height=640)
        self.set_size_request(400, 420)
        self.path, self.tape, self.problem = None, None, ""
        self.job, self.saved, self.dialog, self._closing = None, None, None, False
        self.guide, self.about, self.updater = None, None, Updater(self)
        self._serial, self._delay, self.bauds = 0, 0, ()
        self.wanted, self.ntsc = None, None  # what the user chose, over what the image says
        self.outputs, self._output_job, self._filling, self._inhibited = [], None, False, 0

        for name, call in {"open": self.pick_tape, "guide": self.show_guide, "about": self.show_about}.items():
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda _action, _value, call=call: call())
            self.add_action(action)
        menu = Gio.Menu()
        menu.append("Open a Tape…", "win.open")
        menu.append("User Guide", "win.guide")
        menu.append(f"About {NAME}", "win.about")
        self.pages = Adw.ViewStack(vexpand=True)
        self.switcher = Adw.ViewSwitcher(stack=self.pages, policy=Adw.ViewSwitcherPolicy.WIDE)
        header = Adw.HeaderBar(title_widget=self.switcher)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", tooltip_text="Main menu", primary=True,
                                       menu_model=menu))
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_named(self._start_page(), "start")
        self.stack.add_named(self._progress_page(), "progress")
        view = Adw.ToolbarView(content=self.stack)
        view.add_top_bar(header)
        self.set_content(view)
        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("drop", self._dropped)
        self.add_controller(drop)
        self.connect("close-request", self._close_requested)
        self._show("start")
        self._refresh()
        self._look_for_outputs()
        self._looking = GLib.timeout_add_seconds(LOOK_FOR_OUTPUTS, self._look_for_outputs)

    # Start page

    def _start_page(self):
        source = Adw.PreferencesGroup()
        self.tape_row = Adw.ActionRow(title="Tape image", subtitle_selectable=True, subtitle_lines=2)
        self.tape_row.add_suffix(_icon_button("document-open-symbolic", "Choose a tape image", self.pick_tape))
        self.machine = _choice("Computer", ["From the tape image", *(m.name for m in MACHINES.values())],
                               self._machine_chosen)
        self.machine.set_enable_search(True)
        self.machine.set_search_match_mode(Gtk.StringFilterMatchMode.SUBSTRING)
        self.tv = _choice("Television standard", ["PAL", "NTSC"], self._tv_chosen,
                          "The computer's clock, and so its tapes, differ")
        self.baud = _choice("Baud rate", [], self.reload, "Faster is quicker to load but fussier")
        self.stop_gap = _spin("Gap where the tape should stop", "Seconds to press pause in", 5, 0, 60, self.reload)
        for row in (self.tape_row, self.machine, self.tv, self.baud, self.stop_gap):
            source.add(row)

        self.about_tape = Adw.PreferencesGroup()
        self.length_row = Adw.ActionRow(title="Length")
        self.load_row = Adw.ActionRow(title="To load it", subtitle_selectable=True)
        self.notes_row = Adw.ActionRow(title="Notes", subtitle_lines=3)
        self.contents = Adw.ActionRow(title="Contents", activatable=True)
        self.contents.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.contents.connect("activated", lambda _row: self.show_contents())
        for row in (self.length_row, self.load_row, self.contents, self.notes_row):
            self.about_tape.add(row)

        audio = Adw.PreferencesGroup()
        self.volume = _spin("Volume", "Percent of full scale", 80, 1, 100, self._refresh, 5)
        self.wave = _choice("Wave", ["Best for the computer", "Square", "Sine"], self._refresh)
        self.rate = _choice("Sample rate", ["44.1 kHz", "48 kHz", "96 kHz"], self._refresh)
        self.invert = Adw.SwitchRow(
            title="Invert the signal", subtitle="Try this if a good recording will not load, above all on a Commodore")
        for row in (self.volume, self.wave, self.rate, self.invert):
            audio.add(row)
        timing = Adw.PreferencesGroup()
        self.speed = _spin("Speed", "Percent, for a deck that runs fast or slow", 100, 80, 120, self._refresh, 0.5, 1)
        self.lead = _spin("Silence before", "Seconds, to clear the plastic leader", 3, 0, 60, self._refresh)
        self.tail = _spin("Silence after", "Seconds", 2, 0, 60, self._refresh)
        for row in (self.speed, self.lead, self.tail):
            timing.add(row)

        deck = Adw.PreferencesGroup()
        self.target = _choice("Playing to", ["A cassette deck", "The computer itself"], self._refresh)
        self.output = _choice("Connected to", [], self._output_chosen)
        self.level = Adw.SwitchRow(
            title="Set the best level", subtitle="Full volume without distortion, then back to what it was")
        self.level.set_active(True)
        self.level.connect("notify::active", lambda *_: self._refresh())
        self.tone_row = Adw.ActionRow(
            title="Level tone", subtitle="Set the deck's recording level to about 0 dB with it")
        self.tone_button = Gtk.Button(label="Play Tone", valign=Gtk.Align.CENTER)
        self.tone_button.connect("clicked", lambda _button: self.play(tone=True))
        self.tone_row.add_suffix(self.tone_button)
        self.connect_row = Adw.ActionRow(title="How to connect it", subtitle_selectable=True)
        for row in (self.target, self.output, self.connect_row, self.level, self.tone_row):
            deck.add(row)

        for (name, title, icon), groups in zip(PAGES, ((source, self.about_tape), (audio, timing), (deck,))):
            page = Adw.PreferencesPage()
            for group in groups:
                page.add(group)
            self.pages.add_titled_with_icon(page, name, title, icon)

        self.play_button = _button("Play to Deck", clicked=self.start_playing)
        self.save_button = _button("Save WAV…", "suggested-action", clicked=self.pick_wav)
        buttons = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        buttons.append(self.save_button)
        buttons.append(self.play_button)
        self.hint = Gtk.Label(css_classes=["dim-label"], wrap=True, justify=Gtk.Justification.CENTER)
        foot = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=12, margin_bottom=12,
                       margin_start=12, margin_end=12)
        foot.append(buttons)
        foot.append(self.hint)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(self.pages)
        box.append(foot)
        return box

    def recording(self):
        return Recording(
            rate=RATES[self.rate.get_selected()], shape=WAVES[self.wave.get_selected()],
            volume=self.volume.get_value() / 100, invert=self.invert.get_active(),
            lead=self.lead.get_value(), tail=self.tail.get_value(), speed=self.speed.get_value() / 100)

    def _refresh(self):
        """Make the start page agree with the tape and the choices made."""
        if not hasattr(self, "hint"):
            return  # a row changed while the page was being built
        tape = self.tape
        self.tape_row.set_subtitle(GLib.markup_escape_text(str(self.path)) if self.path else "Not chosen yet")
        reading = tape is None and self.path is not None and not self.problem
        if not reading:  # while it is, what was there stays put
            self.about_tape.set_visible(tape is not None)
        self.save_button.set_sensitive(tape is not None)
        chosen = self.chosen_output()
        usable = tape is not None and chosen is not None and chosen.plugged is not False
        self.play_button.set_sensitive(usable)
        self.tone_button.set_sensitive(usable)
        self.output.set_sensitive(bool(self.outputs))
        self.output.set_subtitle(
            "No headphone, line or Bluetooth output was found" if not self.outputs
            else "Nothing is plugged in" if chosen and chosen.plugged is False
            else "Keep it close: a break in the link spoils the tape" if chosen and chosen.bluetooth else "")
        direct = self.to_computer()
        self.play_button.set_label("Play to Computer" if direct else "Play to Deck")
        self.tone_row.set_visible(not direct)
        self.connect_row.set_visible(direct)
        self.connect_row.set_subtitle(
            connection(tape.machine) if tape else "Open a tape to see how its computer is connected")
        if not tape:
            if not reading:
                self.machine.set_subtitle("")
                for row in (self.tv, self.baud, self.stop_gap):
                    row.set_visible(False)
            self.hint.set_text(self.problem or ("Reading the tape" if self.path else
                                                "Choose a tape image, or drop one here"))
            return
        self.stop_gap.set_visible(any(block.label.startswith("Stop the tape") for block in tape.blocks))
        self.baud.set_visible(bool(tape.format.bauds))
        self.tv.set_visible(len(set(tape.machine.clocks)) > 1)
        seconds = tape.running_time(self.recording())
        size = cassette(seconds)
        self.length_row.set_subtitle(
            f"{clock(seconds)}, fits one side of a {size}" if size
            else f"{clock(seconds)}, too long for one side of any cassette")
        self.load_row.set_subtitle(GLib.markup_escape_text(tape.load))
        self.notes_row.set_visible(bool(tape.notes))
        self.notes_row.set_subtitle(GLib.markup_escape_text("\n".join(tape.notes)))
        marked = tape.format.name == "Commodore TAP" and tape.machine.key == "c64"
        self.machine.set_subtitle(
            "VIC-20 tapes are often marked as C64 ones" if marked
            else "" if self.wanted else "Found from the tape image")
        self.hint.set_text(f"{tape.title}: {tape.format.name} for {tape.machine.name}")

    def _tape_read(self):
        blocks, bauds = self.tape.blocks, self.tape.format.bauds
        self.contents.set_subtitle(f"{len(blocks):,} block{'' if len(blocks) == 1 else 's'}")
        self._filling = True
        self.machine.set_selected(KEYS.index(self.tape.machine.key) + 1)
        self.tv.set_selected(int(bool(self.tape.ntsc)))
        if bauds != self.bauds:
            self.bauds = bauds
            self.baud.set_model(Gtk.StringList.new([str(baud) for baud in bauds]))
        self._filling = False

    def show_contents(self):
        """List what is on the tape, and every note in full."""
        blocks = self.tape.blocks
        page = Adw.PreferencesPage()
        if self.tape.notes:
            notes = Adw.PreferencesGroup(title="Notes")
            for note in self.tape.notes:
                notes.add(Adw.ActionRow(title=GLib.markup_escape_text(note)))
            page.add(notes)
        listed = Adw.PreferencesGroup(title="Contents")
        for block in blocks[:MOST_BLOCKS]:
            listed.add(Adw.ActionRow(title=GLib.markup_escape_text(block.label), subtitle=clock(block.start)))
        if len(blocks) > MOST_BLOCKS:
            listed.add(Adw.ActionRow(title=f"{len(blocks) - MOST_BLOCKS:,} more"))
        page.add(listed)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        self.dialog = Adw.Dialog(title=self.tape.title, child=view, content_width=520, content_height=560)
        self.dialog.present(self)

    # Reading a tape

    def pick_tape(self):
        if self.job:
            return
        kinds = Gtk.FileFilter(name="Tape images", suffixes=[suffix[1:] for suffix in SUFFIXES])
        everything = Gtk.FileFilter(name="All files", patterns=["*"])
        filters = Gio.ListStore(item_type=Gtk.FileFilter)
        filters.append(kinds)
        filters.append(everything)
        dialog = Gtk.FileDialog(title="Choose a Tape Image", modal=True, filters=filters, default_filter=kinds)
        if self.path:
            dialog.set_initial_folder(Gio.File.new_for_path(str(self.path.parent)))
        dialog.open(self, None, lambda source, result: self._picked(source.open_finish, result, self.open))

    def _picked(self, finish, result, chosen):
        try:
            path = finish(result).get_path()
        except GLib.Error:
            return  # cancelled
        chosen(path)

    def _dropped(self, _target, value, _x, _y):
        files = value.get_files()
        if self.job or not files:
            return False
        self.open(files[0].get_path())
        return True

    def open(self, path):
        if self.job:
            return
        if not path:
            self._finish("That place cannot be used", "Choose a file on this computer or on a mounted share.")
            return
        self.path = Path(path)
        self._show("start")
        self.pages.set_visible_child_name("tape")
        self.about_tape.set_visible(False)
        self._filling = True
        self.machine.set_selected(0)
        self._filling = False
        self.ntsc = None  # that was the last tape's
        self._machine_chosen()

    def _machine_chosen(self):
        if not self._filling:
            chosen = self.machine.get_selected()
            self.wanted = KEYS[chosen - 1] if chosen else None
            self.bauds = ()  # the format may change, so start from its usual rate
            self.reload()

    def _tv_chosen(self):
        if not self._filling:
            self.ntsc = self.tv.get_selected() == 1
            self.reload()

    def reload(self):
        """Read the tape again shortly, so that a run of changes reads it once."""
        if not self.path or self._filling:
            return
        self.tape, self.problem = None, ""
        self._serial += 1
        if self._delay:
            GLib.source_remove(self._delay)
        self._delay = GLib.timeout_add(150, self._read)
        self._refresh()

    def _read(self):
        self._delay = 0
        baud = self.bauds[self.baud.get_selected()] if self.bauds else None
        options = Options(machine=self.wanted, baud=baud,
                          ntsc=self.ntsc, stop_gap=self.stop_gap.get_value())
        path, serial = self.path, self._serial
        job = Job(lambda _job: load(path, options))
        job.start()
        GLib.timeout_add(50, self._have_read, job, serial)
        return GLib.SOURCE_REMOVE

    def _have_read(self, job, serial):
        if job.running:
            return GLib.SOURCE_CONTINUE
        if serial == self._serial:  # otherwise a newer choice is on its way
            self.tape, self.problem = job.result, job.error or ""
            if self.tape:
                self._tape_read()
            self._refresh()
        return GLib.SOURCE_REMOVE

    # The deck

    def chosen_output(self):
        index = self.output.get_selected()
        return self.outputs[index] if index < len(self.outputs) else None

    def _output_chosen(self):
        if not self._filling:
            self._refresh()

    def _look_for_outputs(self):
        """Notice sound cards and plugs that come and go."""
        if not self._output_job and not self.job:
            self._output_job = Job(lambda _job: output.outputs())
            self._output_job.start()
            GLib.timeout_add(50, self._have_outputs)
        return GLib.SOURCE_CONTINUE

    def _have_outputs(self):
        if self._output_job.running:
            return GLib.SOURCE_CONTINUE
        found, self._output_job = self._output_job.result or [], None
        if found != self.outputs:
            before = self.chosen_output()
            self._filling = True
            self.outputs = found
            self.output.set_model(Gtk.StringList.new([item.name for item in found]))
            keys = [item.key for item in found]
            # Stay with the user's choice, unless another has just been plugged in.
            if before and before.key in keys and (found[keys.index(before.key)].plugged is not False
                                                  or found[0].plugged is False):
                self.output.set_selected(keys.index(before.key))
            self._filling = False
            self._refresh()
        return GLib.SOURCE_REMOVE

    def to_computer(self):
        return self.target.get_selected() == 1

    def start_playing(self):
        """A deck is started by hand, but a computer has to be waiting for the tape."""
        if not self.to_computer():
            self.play()
            return
        self.dialog = Adw.AlertDialog(
            heading="Start the computer loading",
            body=f"{self.tape.machine.name}: {self.tape.load}\n\nPress Play once it is waiting for the tape.")
        self.dialog.add_response("cancel", "Cancel")
        self.dialog.add_response("play", "Play")
        self.dialog.set_response_appearance("play", Adw.ResponseAppearance.SUGGESTED)
        self.dialog.set_default_response("play")
        self.dialog.connect("response::play", lambda *_: self.play())
        self.dialog.present(self)

    def play(self, tone=False):
        chosen = self.chosen_output()
        if self.job or not self.tape or not chosen:
            return
        recording, level = self.recording(), self.level.get_active()
        tape = output.level_tone(self.tape) if tone else self.tape
        self.job = Job(lambda job: output.play(tape, chosen, recording, job.progress, level,
                                               lambda: setattr(job, "started", True)))
        self.job.started = False
        self.heading.set_text("Playing the level tone" if tone else f"Playing {tape.title}")
        self.stop_button.set_sensitive(True)
        self._inhibited = self.get_application().inhibit(
            self, Gtk.ApplicationInhibitFlags.SUSPEND, "Playing a tape")
        self._show("progress")
        self.job.start()
        GLib.timeout_add(100, self._listen, tape, tape.running_time(recording), recording, tone)

    def _listen(self, tape, total, recording, tone):
        job, running = self.job, self.job.running
        self.bar.set_fraction(job.fraction)
        if not job.started:
            self.step.set_text("Getting ready")
        else:
            at = job.fraction * total
            on_tape = (at - recording.lead) * recording.speed
            block = next((b.label for b in reversed(tape.blocks) if b.start <= on_tape), "")
            self.step.set_text(f"{clock(at)} of {clock(total)}" + (f"\n{block}" if block else ""))
        if running:
            return GLib.SOURCE_CONTINUE
        self.job = None
        if self._inhibited:
            self.get_application().uninhibit(self._inhibited)
            self._inhibited = 0
        if self._closing:
            self.close()
        elif job.error:
            self._finish("The tape could not be played", job.error)
        elif job.stopped or tone:
            self._show("start")
        elif self.to_computer():
            self._finish("The tape has finished", "If the computer is still waiting, or gave an error, see "
                         "If It Will Not Load in the User Guide.")
        else:
            self._finish("Stop the deck", f"The recording is finished.\n\nTo load it: {tape.load}")
        return GLib.SOURCE_REMOVE

    # Saving

    def pick_wav(self):
        dialog = Gtk.FileDialog(title="Save the Recording", modal=True, initial_name=f"{self.path.stem}.wav")
        dialog.save(self, None, lambda source, result: self._picked(source.save_finish, result, self.save))

    def save(self, path):
        if not path:
            self._finish("That place cannot be used", "Choose a folder on this computer or on a mounted share.")
            return
        if self.job or not self.tape:
            return
        tape, recording, target = self.tape, self.recording(), Path(path)
        self.job = Job(lambda job: write(tape, target, recording, job.progress))
        self.heading.set_text(f"Recording {tape.title}")
        self.stop_button.set_sensitive(True)
        self.step.set_text("")
        self._show("progress")
        self.job.start()
        GLib.timeout_add(50, self._look_in, target)

    def _look_in(self, target):
        job, running = self.job, self.job.running
        self.bar.set_fraction(min(job.fraction, 1))
        if running:
            return GLib.SOURCE_CONTINUE
        self.job = None
        if self._closing:
            self.close()
        elif job.stopped:
            self._show("start")
        elif job.error:
            self._finish("The recording could not be saved", job.error)
        else:
            self.saved = target
            self._finish("Ready to record", f"{target}\n\nTo load it: {self.tape.load}", folder=True)
        return GLib.SOURCE_REMOVE

    def _progress_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, valign=Gtk.Align.CENTER,
                      margin_start=36, margin_end=36)
        self.heading = Gtk.Label(css_classes=["title-2"], wrap=True, justify=Gtk.Justification.CENTER)
        self.step = Gtk.Label(css_classes=["dim-label", "numeric"], wrap=True, justify=Gtk.Justification.CENTER)
        self.bar = Gtk.ProgressBar()
        self.stop_button = _button("Stop", "destructive-action", clicked=self.stop, halign=Gtk.Align.CENTER)
        for part in (self.heading, self.step, self.bar, self.stop_button):
            box.append(part)
        return box

    def stop(self):
        if self.job:
            self.job.stop()
            self.stop_button.set_sensitive(False)

    # Afterwards

    def _finish(self, title, text, folder=False):
        """Go back to the tape, and say how it went."""
        self._show("start")
        self.dialog = Adw.AlertDialog(heading=title, body=text)
        self.dialog.add_response("ok", "OK")
        if folder:
            self.dialog.add_response("folder", "Open the Folder")
            self.dialog.connect("response::folder", lambda *_: self.open_folder())
        self.dialog.set_default_response("ok")
        self.dialog.present(self)

    def open_folder(self):
        Gtk.FileLauncher.new(Gio.File.new_for_path(str(self.saved))).open_containing_folder(self, None, None)

    # The window itself

    def _show(self, name):
        self.stack.set_visible_child_name(name)
        self.switcher.set_sensitive(name == "start")

    def show_guide(self):
        self.guide = self.guide or Guide(self)
        self.guide.present()

    def show_about(self):
        self.about = Adw.AboutDialog(
            application_name=NAME, version=__version__, application_icon=APPLICATION_ID,
            developer_name="Pete Clarke", copyright="© 2026 Pete Clarke", license_type=Gtk.License.MIT_X11,
            website=HOMEPAGE, issue_url=f"{HOMEPAGE}/issues",
            comments="Turns 8-bit tape images into audio for a real cassette")
        add_to(self.about, self.updater)
        self.about.present(self)

    def _close_requested(self, _window):
        self.updater.stop()
        if not self.job:
            if self._looking:
                GLib.source_remove(self._looking)
                self._looking = 0
            return False
        self._closing = True  # it closes by itself once the recording has stopped
        self.stop()
        return True
