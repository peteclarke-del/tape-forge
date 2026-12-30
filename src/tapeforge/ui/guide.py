"""The User Guide window. It shows guide/manual.md, of which it knows as much Markdown as that uses."""

import html
import re
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk, Pango  # noqa: E402

from ..formats import suffixes_for  # noqa: E402
from ..machines import MACHINES  # noqa: E402

GUIDE = Path(__file__).resolve().parent.parent / "guide"
PICTURE = re.compile(r"!\[(.*)\]\((.*)\)")
ITEM = re.compile(r"\d+\. ")


def topics(text):
    """List the (title, blocks) of a guide. A block is a kind and its content."""
    found = []
    for part in re.split(r"^## ", text, flags=re.M)[1:]:
        title, _, body = part.partition("\n")
        found.append((title, [_block(chunk) for chunk in body.strip().split("\n\n")]))
    return found


def _block(chunk):
    lines = chunk.strip().splitlines()
    if lines[0].startswith("### "):
        return "heading", lines[0][4:]
    if picture := PICTURE.fullmatch(lines[0]):
        return "picture", picture.groups()
    if lines[0].startswith("|"):
        rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in lines]
        return "table", [rows[0], *rows[2:]]
    if ITEM.match(lines[0]):
        steps = re.split(r"^\d+\. ", chunk.strip(), flags=re.M)[1:]
        return "steps", [" ".join(step.split()) for step in steps]
    return "text", " ".join(chunk.split())


def markup(text):
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)  # links are for the repository
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]*)`", r"<tt>\1</tt>", text)
    return re.sub(r"\*\*([^*]*)\*\*", r"<b>\1</b>", text)


def _label(text, *classes, **properties):
    label = Gtk.Label(xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, selectable=True,
                      valign=Gtk.Align.START, css_classes=classes, **properties)
    label.set_markup(markup(text))
    return label


def _table(rows):
    grid = Gtk.Grid(column_spacing=18, row_spacing=8)
    for number, row in enumerate(rows):
        for column, text in enumerate(row):
            classes = ("caption-heading", "dim-label") if number == 0 else ("heading",) if column == 0 else ()
            last = column == len(row) - 1
            grid.attach(_label(text, *classes, max_width_chars=60 if last else 24, hexpand=last), column, number, 1, 1)
    return grid


def _steps(steps):
    grid = Gtk.Grid(column_spacing=12, row_spacing=8)
    for number, step in enumerate(steps):
        grid.attach(_label(str(number + 1), "heading"), 0, number, 1, 1)
        grid.attach(_label(step, hexpand=True), 1, number, 1, 1)
    return grid


def picture_file(name, dark):
    """The dark version of a picture, if one is wanted and there is one."""
    path = GUIDE / name
    other = path.with_stem(f"{path.stem}-dark")
    return other if dark and other.is_file() else path


def _picture(caption, name):
    dark = Adw.StyleManager.get_default().get_dark()
    picture = Gtk.Picture.new_for_filename(str(picture_file(name, dark)))
    picture.set_alternative_text(caption)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=6, margin_bottom=6)
    box.append(picture)
    box.append(_label(caption, "caption", "dim-label"))
    return box


class Computers(Gtk.Box):
    """Every computer with its files and load command, and a search."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.search = Gtk.SearchEntry(placeholder_text="Computer or file type")
        self.rows = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        self.rows.set_placeholder(Gtk.Label(label="No computer matches", margin_top=18, margin_bottom=18))
        for machine in MACHINES.values():
            files = " ".join(suffixes_for(machine.key))
            row = Adw.ActionRow(title=html.escape(machine.name), subtitle_selectable=True,
                                subtitle=html.escape(f"{files}\nTo load: {machine.load}", quote=False))
            row.words = f"{machine.name} {files}".lower()
            self.rows.append(row)
        self.rows.set_filter_func(lambda row: self.search.get_text().strip().lower() in row.words)
        self.search.connect("search-changed", lambda _entry: self.rows.invalidate_filter())
        self.append(self.search)
        self.append(self.rows)


class Guide(Adw.Window):
    """A window of its own, so that it can stay open beside the deck's."""

    def __init__(self, parent):
        super().__init__(title="User Guide", default_width=1000, default_height=720, transient_for=parent,
                         hide_on_close=True)
        self.set_size_request(480, 360)
        self.topics = topics((GUIDE / "manual.md").read_text(encoding="utf-8"))
        self.computers = None
        self.list = Gtk.ListBox(css_classes=["navigation-sidebar"])
        for title, _blocks in self.topics:
            self.list.append(Gtk.Label(label=title, xalign=0, margin_top=10, margin_bottom=10,
                                       margin_start=8, margin_end=8))
        self.list.connect("row-selected", lambda _list, row: row and self._show(*self.topics[row.get_index()]))
        side = Gtk.ScrolledWindow(child=self.list, width_request=210, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.article = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=24, margin_bottom=32,
                               margin_start=32, margin_end=32)
        self.scroller = Gtk.ScrolledWindow(child=Adw.Clamp(child=self.article, maximum_size=760), hexpand=True,
                                           hscrollbar_policy=Gtk.PolicyType.NEVER)
        # Pictures are as tall as their width needs, not as small as they can go.
        self.scroller.get_child().set_vscroll_policy(Gtk.ScrollablePolicy.NATURAL)
        box = Gtk.Box()
        for part in (side, Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), self.scroller):
            box.append(part)
        view = Adw.ToolbarView(content=box)
        view.add_top_bar(Adw.HeaderBar())
        self.set_content(view)
        keys = Gtk.ShortcutController()
        keys.add_shortcut(Gtk.Shortcut.new(Gtk.ShortcutTrigger.parse_string("Escape"),
                                           Gtk.NamedAction.new("window.close")))
        self.add_controller(keys)
        # The pictures have a light and a dark version.
        self._style = Adw.StyleManager.get_default()
        self._watching = self._style.connect("notify::dark", lambda *_: self.show_topic(self.showing))
        self.connect("destroy", lambda _window: self._style.disconnect(self._watching))
        self.show_topic(self.topics[0][0])

    def show_topic(self, title):
        row = self.list.get_row_at_index([name for name, _blocks in self.topics].index(title))
        self.list.unselect_all()
        self.list.select_row(row)

    def _show(self, title, blocks):
        self.showing = title
        while child := self.article.get_first_child():
            self.article.remove(child)
        self.article.append(_label(title, "title-1"))
        for kind, content in blocks:
            if kind == "heading":
                self.article.append(_label(content, "title-3", margin_top=12))
            elif kind == "picture":
                self.article.append(_picture(*content))
            elif kind == "table":
                self.article.append(_table(content))
            elif kind == "steps":
                self.article.append(_steps(content))
            else:
                self.article.append(_label(content))
        if title == "Computers":
            self.computers = Computers()
            self.article.append(self.computers)
        self.scroller.get_vadjustment().set_value(0)
