"""Commodore TAP: C64, C16, Plus/4, VIC-20 and PET pulse recordings.

The computer times falling edges, so each recorded cycle starts low. Version 2
files store each half-wave, starting high.
"""

import numpy as np

from ..errors import TapeError
from ..machines import MACHINES
from ..signal import HIGH, LOW, Signal
from .reader import Reader, run_lengths

MAGICS = (b"C64-TAPE-RAW", b"C16-TAPE-RAW")
PLATFORMS = {0: "c64", 1: "vic20", 2: "c16", 3: "pet"}
V0_OVERFLOW = 20_000  # cycles; version 0 only says "too long to store"
GAP = 0.05


def matches(data):
    return data.startswith(MAGICS)


def read(data, options):
    reader = Reader(data, 12)
    version, platform, video, _, size = reader.unpack("BBBBI")
    if version > 2:
        raise TapeError(f"Commodore TAP version {version} is not supported.")
    # Older C16 files leave the platform byte at zero.
    machine = "c16" if data.startswith(MAGICS[1]) else PLATFORMS.get(platform)
    if machine is None:
        raise TapeError("This TAP file is for a CBM-II, which is not supported.")
    ntsc = video in (1, 2) if options.ntsc is None else options.ntsc
    # Many VIC-20 tapes leave it at zero too, though their times are in VIC-20
    # cycles, so the user's choice of computer wins, and sets the clock.
    if options.machine == "vic20" and platform == 0 and version < 2:
        machine = "vic20"

    signal = Signal()
    signal.ntsc = ntsc
    body = reader.rest()
    if size > len(body):
        signal.note("The file is shorter than its header says; the end of the tape may be missing.")
    elif size:
        body = body[:size]
    if version == 0:
        lengths = np.frombuffer(body, np.uint8).astype(np.int64) * 8
        lengths[lengths == 0] = V0_OVERFLOW
    else:
        values = np.frombuffer(body, np.uint8)
        lengths = _exact_lengths(body) if (values == 0).any() else values.astype(np.int64) * 8
    seconds = lengths / MACHINES[machine].clocks[ntsc]

    if version == 2:
        signal.level = HIGH
        halves, per = seconds, 1
    else:
        signal.level = LOW
        halves, per = np.repeat(seconds / 2, 2), 2
    # Split at the gaps, so that each part can be listed.
    cuts = [0, *(np.flatnonzero(seconds > GAP) + 1), len(seconds)]
    part = 0
    for begin, end in zip(cuts, cuts[1:]):
        if end - begin > 50:
            part += 1
            signal.mark(f"Part {part}, {end - begin:,} pulses")
        signal.pulses(halves[begin * per:end * per])
    signal.level = LOW
    return signal, machine, ""


def _exact_lengths(body):
    """Bytes count in eights, but the long form is in single cycles."""
    lengths = run_lengths(body, 3)
    exact = np.zeros(len(lengths), dtype=bool)
    position = index = 0
    while (zero := body.find(0, position)) >= 0 and zero + 4 <= len(body):
        index += zero - position
        exact[index] = True
        index += 1
        position = zero + 4
    return np.where(exact, lengths, lengths * 8)
