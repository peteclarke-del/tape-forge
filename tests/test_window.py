"""Drive the real window. It opens on the current display, so it only runs when WINDOW_TESTS is set."""

import os
import struct
import subprocess
import time
import wave

import pytest

if not os.environ.get("WINDOW_TESTS"):
    pytest.skip("WINDOW_TESTS is not set", allow_module_level=True)
pytest.importorskip("gi")

try:
    from gi.repository import Gio, GLib

    from tapeforge.ui import window
except (ImportError, ValueError):
    pytest.skip("GTK 4 and libadwaita are not installed", allow_module_level=True)
from gi.repository import Adw, Gtk  # noqa: E402

from github import github, pkexec  # noqa: E402,F401

SHOTS = os.environ.get("WINDOW_SHOTS")
HEADER = b"\x00\x00HELLO     " + struct.pack("<HHH", 600, 10, 600)
BLOCKS = [block + bytes([0]) for block in (HEADER, b"\xff" + bytes(600))]
TAP = b"".join(struct.pack("<H", len(b)) + b for b in BLOCKS)


def settle(until=lambda: True, seconds=20):
    context, end = GLib.MainContext.default(), time.monotonic() + seconds
    while time.monotonic() < end:
        while context.pending():
            context.iteration(False)
        if until():
            return
        time.sleep(0.01)
    raise AssertionError("timed out")


def shot(name):
    if SHOTS:
        after = time.monotonic() + 0.6
        settle(lambda: time.monotonic() > after)
        subprocess.run(["import", "-window", "root", f"{SHOTS}/{name}.png"], check=True)


@pytest.fixture(scope="module")
def application():
    Adw.init()
    application = Adw.Application(application_id="org.example.TapeForgeTest", flags=Gio.ApplicationFlags.NON_UNIQUE)
    application.register(None)
    return application


@pytest.fixture
def win(application):
    win = window.MainWindow(application)
    win.present()
    settle()
    yield win
    if win.guide:
        win.guide.destroy()
    win.destroy()
    settle()


@pytest.fixture
def tap(tmp_path):
    path = tmp_path / "hello.tap"
    path.write_bytes(TAP)
    return path


def opened(win, path):
    win.open(str(path))
    settle(lambda: win.tape or win.problem)


def test_nothing_can_be_saved_without_a_tape(win):
    shot("empty")
    assert not win.save_button.get_sensitive()
    assert not win.about_tape.get_visible()


def test_open_and_save(win, tap):
    opened(win, tap)
    assert win.tape.title == "HELLO"
    assert win.machine.get_selected_item().get_string() == "ZX Spectrum"
    assert win.machine.get_subtitle() == "Found from the tape image"
    assert "ZX Spectrum" in win.hint.get_text()
    assert not win.baud.get_visible() and not win.stop_gap.get_visible()
    shot("tape")
    win.show_contents()
    shot("contents")
    win.dialog.force_close()
    win.pages.set_visible_child_name("sound")
    shot("sound")
    win.volume.set_value(50)
    win.lead.set_value(10)
    assert win.recording().volume == 0.5
    target = tap.with_suffix(".wav")
    win.save(str(target))
    settle(lambda: win.job is None)
    shot("done")
    assert win.stack.get_visible_child_name() == "start"
    assert win.dialog.get_heading() == "Ready to record"
    assert str(target) in win.dialog.get_body() and win.dialog.has_response("folder")
    with wave.open(str(target)) as wav:
        assert wav.getnframes() / 44100 == pytest.approx(win.tape.running_time(win.recording()), abs=0.01)


def test_wrong_computer_is_explained(win, tap):
    opened(win, tap)
    win.machine.set_selected(window.KEYS.index("c64") + 1)
    settle(lambda: win.problem)
    shot("refused")
    assert "Commodore 64 and 128 cannot load it" in win.hint.get_text()
    assert not win.save_button.get_sensitive() and win.machine.get_subtitle() == ""
    opened(win, tap)  # a tape opened afresh is not held to the last choice
    assert win.tape


def test_choices_only_show_where_they_matter(win, tmp_path):
    msx = tmp_path / "a.cas"
    msx.write_bytes(bytes.fromhex("1FA6DEBACC137D74") + bytes(50))
    opened(win, msx)
    assert win.baud.get_visible()
    slow = win.tape.seconds
    win.baud.set_selected(1)
    settle(lambda: win.tape and win.tape.seconds < slow)
    stops = tmp_path / "b.tzx"
    stops.write_bytes(b"ZXTape!\x1a\x01\x14" + b"\x20\0\0".join([b"\x12\x78\x08\x00\x10"] * 2))
    opened(win, stops)
    assert win.stop_gap.get_visible() and win.notes_row.get_visible()


def test_television_standard_is_asked_once(win, tmp_path):
    names = [machine.name for machine in window.MACHINES.values()]
    assert len(names) == len(set(names)) and not any("NTSC" in name for name in names)
    program = tmp_path / "game.prg"
    program.write_bytes(b"\x01\x10" + bytes(200))
    opened(win, program)
    assert win.tape.machine.key == "c16" and win.tv.get_visible() and not win.baud.get_visible()
    pal = win.tape.seconds
    assert win.tv.get_selected_item().get_string() == "PAL"
    win.tv.set_selected(1)
    settle(lambda: win.tape and win.tape.seconds < pal)
    shot("commodore")
    win.machine.set_selected(window.KEYS.index("pet") + 1)
    settle(lambda: win.tape and win.tape.machine.key == "pet")
    assert not win.tv.get_visible() and win.machine.get_subtitle() == ""
    win.machine.set_selected(0)  # back to what the image says
    settle(lambda: win.tape and win.tape.machine.key == "c16")
    assert win.machine.get_selected() == window.KEYS.index("c16") + 1


def scrolls(widget):
    """Anything below that cannot show all of its height."""
    if isinstance(widget, Gtk.ScrolledWindow) and widget.get_mapped():
        bar = widget.get_vadjustment()
        if bar.get_upper() > bar.get_page_size() + 1:
            yield widget
    child = widget.get_first_child()
    while child:
        yield from scrolls(child)
        child = child.get_next_sibling()


def test_each_page_fits_without_scrolling(deck, win, tmp_path):
    msx = tmp_path / "a.cas"
    msx.write_bytes(bytes.fromhex("1FA6DEBACC137D74") + bytes(50))
    opened(win, msx)
    for name, _title, _icon in window.PAGES:
        win.pages.set_visible_child_name(name)
        after = time.monotonic() + 0.5
        settle(lambda: time.monotonic() > after)
        shot(f"fits-{name}")
        assert not list(scrolls(win.pages)), name


def test_the_computer_list_shows_whole_names(win):
    popover = next(w for w in descendants(win.machine) if isinstance(w, Gtk.Popover))
    popover.popup()
    settle()
    longest = max(window.MACHINES.values(), key=lambda machine: len(machine.name))
    listed = next(w for w in descendants(popover) if isinstance(w, Gtk.ListView))
    listed.scroll_to(window.KEYS.index(longest.key) + 1, Gtk.ListScrollFlags.NONE, None)
    after = time.monotonic() + 0.8
    settle(lambda: time.monotonic() > after)
    shot("computers")
    labels = [w for w in descendants(popover) if isinstance(w, Gtk.Label) and w.get_mapped()]
    assert longest.name in [label.get_text() for label in labels]
    assert not any(label.get_layout().is_ellipsized() for label in labels)
    assert all(label.get_width() >= label.get_layout().get_pixel_size()[0] for label in labels)
    popover.popdown()


def test_guide(win):
    win.activate_action("win.guide", None)
    settle()
    book = win.guide
    for title, blocks in book.topics:
        book.show_topic(title)
        settle()
        pictures = [w for w in descendants(book.article) if isinstance(w, Gtk.Picture)]
        assert len(pictures) == sum(kind == "picture" for kind, _content in blocks)
        assert all(picture.get_paintable() for picture in pictures)
    book.show_topic("Making a Cassette")
    shot("guide-cassette")
    book.show_topic("Computers")
    book.computers.search.set_text("atari")
    after = time.monotonic() + 0.8
    settle(lambda: time.monotonic() > after)
    shot("guide-computers")
    rows = [w for w in descendants(book.computers.rows) if isinstance(w, Adw.ActionRow)]
    assert [row.get_title() for row in rows if row.get_mapped()] == [
        "Atari 400/800, XL and XE", "Atari 2600 with Supercharger"]
    book.close()
    win.show_guide()
    assert win.guide is book and book.get_visible()


def descendants(widget):
    child = widget.get_first_child()
    while child:
        yield child
        yield from descendants(child)
        child = child.get_next_sibling()


def test_stopping_leaves_no_file(win, tap):
    opened(win, tap)
    target = tap.with_suffix(".wav")
    win.save(str(target))
    win.job.stop()
    settle(lambda: win.job is None)
    assert win.stack.get_visible_child_name() == "start"
    assert [path.name for path in tap.parent.iterdir()] == ["hello.tap"]


def test_a_failed_save_is_reported(win, tap):
    opened(win, tap)
    win.save("/proc/nowhere.wav")
    settle(lambda: win.job is None)
    assert "Cannot write" in win.dialog.get_body()
    assert not win.dialog.has_response("folder")


USB = window.output.Output("usb", "USB Audio: Line Out", True, True)
EARS = window.output.Output("ears", "Built-in: Headphones", False, True)


@pytest.fixture
def deck(monkeypatch):
    """Sockets that can be changed, and a note of what was played to them."""
    class Deck:
        sockets, played, seconds = [EARS], [], 0.3

        def play(self, tape, chosen, recording, progress, level, started):
            self.played.append((tape.title, chosen.key, level))
            started()
            for step in range(20):
                progress(step / 20)
                time.sleep(self.seconds / 20)
    deck = Deck()
    deck.played = []
    monkeypatch.setattr(window.output, "outputs", lambda: list(deck.sockets))
    monkeypatch.setattr(window.output, "play", deck.play)
    return deck


def test_play_to_the_deck(deck, win, tap):
    settle(lambda: win.outputs)
    assert not win.play_button.get_sensitive()
    opened(win, tap)
    deck.seconds = 3
    win.play()
    settle(lambda: win.bar.get_fraction() > 0.5)
    shot("playing")
    assert "of 0:16" in win.step.get_text()
    settle(lambda: win.job is None)
    shot("played")
    assert deck.played == [("HELLO", "ears", True)]
    assert win.dialog.get_heading() == "Stop the deck"
    assert not win.dialog.has_response("folder")


def test_play_to_the_computer(deck, win, tap):
    settle(lambda: win.outputs)
    opened(win, tap)
    win.pages.set_visible_child_name("output")
    win.target.set_selected(1)
    assert win.play_button.get_label() == "Play to Computer"
    assert "EAR socket" in win.connect_row.get_subtitle() and not win.tone_row.get_visible()
    win.start_playing()
    assert 'LOAD ""' in win.dialog.get_body() and not deck.played
    shot("start-loading")
    next(w for w in descendants(win.dialog) if isinstance(w, Gtk.Button) and w.get_label() == "Play").emit("clicked")
    settle(lambda: deck.played and win.job is None)
    assert win.dialog.get_heading() == "The tape has finished"


def test_bluetooth_is_warned_about(deck, win, tap):
    opened(win, tap)
    deck.sockets = [window.output.Output("bt", "Bluetooth: Tape Adapter", False, None, bluetooth=True)]
    settle(lambda: win.outputs == deck.sockets)
    assert win.play_button.get_sensitive() and "break in the link" in win.output.get_subtitle()


def test_tone_and_own_level(deck, win, tap):
    settle(lambda: win.outputs)
    opened(win, tap)
    win.level.set_active(False)
    win.play(tone=True)
    settle(lambda: win.job is None)
    win.pages.set_visible_child_name("output")
    shot("deck")
    assert deck.played == [("Level tone", "ears", False)]
    assert win.stack.get_visible_child_name() == "start"


def test_plugs_that_come_and_go(deck, win, tap):
    opened(win, tap)
    settle(lambda: win.outputs == [EARS])
    deck.sockets = [USB, EARS]
    settle(lambda: win.outputs == [USB, EARS])
    assert win.chosen_output() == EARS  # the choice is kept
    gone = window.output.Output("ears", EARS.name, False, False)
    deck.sockets = [USB, gone]
    settle(lambda: win.outputs == [USB, gone])
    assert win.chosen_output() == USB  # until it cannot be used
    deck.sockets = [gone]
    settle(lambda: win.outputs == [gone])
    assert not win.play_button.get_sensitive()
    assert win.output.get_subtitle() == "Nothing is plugged in"
    deck.sockets = []
    settle(lambda: not win.outputs)
    assert not win.play_button.get_sensitive()


def test_stopping_a_tape(deck, win, tap):
    settle(lambda: win.outputs)
    opened(win, tap)
    deck.seconds = 10
    win.play()
    settle(lambda: win.bar.get_fraction() > 0)
    win.stop()
    settle(lambda: win.job is None, 3)
    assert win.stack.get_visible_child_name() == "start"


def about(win, *labels):
    """Open About and press the update button through each label in turn."""
    win.show_about()
    settle(lambda: win.updater.controls.get_mapped())
    for label in labels:
        settle(lambda: win.updater.controls.button.get_label() == label)
        win.updater.controls.button.emit("clicked")
    return win.updater


def test_updating(github, pkexec, win):
    updater = about(win, "Check for Application Updates", "Update to 9.0.0")
    assert "Reads more tapes." in updater.dialog.get_body()
    assert not any(path.endswith(".deb") for path in github.asked)
    updater.dialog.emit("response::update", "update")
    settle(lambda: updater.phase == "installed")
    assert "install --yes" in pkexec.log.read_text()
    assert updater.controls.button.get_label() == "Restart Tape Forge"
    updater.dialog.force_close()
    shot("updated")


def test_an_update_goes_on_when_about_is_closed(github, pkexec, win):
    updater = about(win, "Check for Application Updates", "Update to 9.0.0")
    updater.install()
    updater.dialog.force_close()
    win.about.force_close()
    settle(lambda: updater.phase == "installed")
    assert updater.dialog.get_heading() == "Update installed"
    updater.dialog.force_close()


def test_a_closed_password_prompt_leaves_the_update_on_offer(github, pkexec, win):
    pkexec(126)
    updater = about(win, "Check for Application Updates", "Update to 9.0.0")
    updater.install()
    settle(lambda: "nothing was installed" in updater.message)
    assert updater.controls.button.get_label() == "Update to 9.0.0"


def test_no_update(github, win):
    github.release("v0.0.1")
    updater = about(win, "Check for Application Updates")
    settle(lambda: "newest version" in updater.message)
    github.files.clear()
    updater.check()
    settle(lambda: updater.phase == "failed")
    assert "no release" in updater.controls.status.get_label()


def test_a_copy_from_source_is_sent_to_the_release_page(github, win):
    from tapeforge import update
    update.TARGET.unlink()
    updater = about(win, "Check for Application Updates")
    settle(lambda: updater.phase == "available")
    assert updater.controls.button.get_label() == "Open the Release Page"
