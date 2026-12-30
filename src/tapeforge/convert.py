"""Load a tape image and record it to a WAV file."""

from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from . import render
from .errors import TapeError
from .formats import FORMATS
from .machines import MACHINES

MAX_FILE = 64 << 20
FAMILIES = ({"electron", "bbc"}, {"coco", "dragon"}, {"pc8001", "pc8801"})  # can read each other's tapes
CASSETTES = (10, 15, 20, 30, 46, 60, 90, 120)


@dataclass
class Options:
    machine: str | None = None
    baud: int | None = None  # the usual one
    ntsc: bool | None = None  # Commodores only; what the file says, or PAL
    stop_gap: float = 5.0
    suffix: str = ""
    name: str = ""


@dataclass
class Recording:
    rate: int = 44100
    shape: str = "auto"
    volume: float = 0.8
    invert: bool = False
    lead: float = 3.0
    tail: float = 2.0
    speed: float = 1.0


@dataclass
class Tape:
    path: Path
    format: object
    machine: object
    title: str
    durations: np.ndarray
    levels: np.ndarray
    blocks: list
    notes: list
    load: str
    ntsc: bool | None = None

    @property
    def seconds(self):
        return float(self.durations.sum())

    def running_time(self, recording):
        return recording.lead + self.seconds / recording.speed + recording.tail

    def shape(self, recording):
        return self.machine.shape if recording.shape == "auto" else recording.shape


def load(path, options=None):
    path = Path(path)
    options = replace(options or Options(), suffix=path.suffix.lower(), name=path.stem)
    try:
        if path.stat().st_size > MAX_FILE:
            raise TapeError("The file is over 64 MB, far too big for a tape image.")
        data = path.read_bytes()
    except OSError as error:
        raise TapeError(f"Cannot read {path.name}: {error.strerror}") from error
    kind, others = identify(data, options)
    if kind.bauds:
        if options.baud and options.baud not in kind.bauds:
            raise TapeError(f"A {kind.name} tape can be {' or '.join(map(str, kind.bauds))} baud.")
    elif options.baud:
        raise TapeError(f"The speed of a {kind.name} tape is fixed, so a baud rate cannot be chosen.")
    signal, found, title = kind.read(data, replace(options, baud=options.baud or (kind.bauds or (None,))[0]))
    machine = MACHINES[options.machine or found or kind.machines[0]]
    if found and machine.key != found and not any({machine.key, found} <= family for family in FAMILIES):
        refuse(found, machine.key)
    if others and not options.machine:
        names = " or ".join(MACHINES[other.machines[0]].name for other in others)
        signal.note(f"It could also be a tape for the {names}. If so, choose that computer.")
    durations, levels = signal.finish()
    if not np.any(levels):
        raise TapeError("There is nothing on this tape to record.")
    return Tape(path, kind, machine, title or path.stem, durations, levels, signal.blocks, signal.notes,
                signal.load or machine.load, signal.ntsc)


def identify(data, options):
    """The format, and any others that the file could just as well be in."""
    wanted = options.machine
    if not data:
        raise TapeError("The file is empty.")
    certain = [item for item in FORMATS if item.certain and item.matches(data)]
    if certain:
        if wanted and wanted not in certain[0].machines:
            refuse(certain[0].machines[0], wanted)
        return certain[0], []
    named = [item for item in FORMATS if not item.certain and options.suffix in item.suffixes and item.matches(data)]
    if wanted:
        # Not every format can be checked, so one of those needs the right suffix.
        possible = [item for item in FORMATS if wanted in item.machines and not item.certain and item.matches(data)
                    and (item in named or item.checked)]
        if possible:
            return next((item for item in possible if item in named), possible[0]), []
        if named:
            refuse(named[0].machines[0], wanted)
    if not named:
        raise TapeError(unknown(data))
    return named[0], [item for item in named[1:] if item.machines[0] not in named[0].machines]


def refuse(found, wanted):
    raise TapeError(f"This is a tape for the {MACHINES[found].name}, so the {MACHINES[wanted].name} cannot load it.")


def unknown(data):
    if data[:4] == b"PK\x03\x04":
        return "This is a ZIP file. Unpack it first."
    if data[:4] == b"RIFF":
        return "This is a WAV file already. It can be recorded as it is."
    return "This is not a tape image that Tape Forge knows, or it is damaged."


def write(tape, path, recording=None, progress=None):
    recording = recording or Recording()
    path = Path(path)
    if path.exists() and path.samefile(tape.path):
        raise TapeError("The recording would replace the tape image itself. Choose another name.")
    durations = np.concatenate(([recording.lead], tape.durations / recording.speed, [recording.tail]))
    levels = np.concatenate(([0], tape.levels, [0])).astype(np.int8)
    keep = durations > 0
    render.write_wav(path, durations[keep], levels[keep], rate=recording.rate, progress=progress,
                     shape=tape.shape(recording), volume=recording.volume, invert=recording.invert)


def cassette(seconds):
    """The shortest common cassette with a side long enough."""
    for minutes in CASSETTES:
        if seconds <= minutes * 30:
            return f"C{minutes}"
    return None


def clock(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"
