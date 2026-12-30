"""Oric TAP: the bytes of each program, with only a stub of the leader."""

import numpy as np

from ..signal import HIGH, Signal, cycles
from .reader import serial_bits, size, text

SYNC, START = 0x16, 0x24
UNIT = 1 / 4800
LEADER = 512


def matches(data):
    return _start(data, 0) == 0


def _start(data, position):
    """Where the next run of at least three sync bytes and a start byte is."""
    while (position := data.find(b"\x16\x16\x16", position)) >= 0:
        end = position
        while data[end:end + 1] == b"\x16":
            end += 1
        if data[end:end + 1] == b"\x24":
            return position
        position = end
    return -1


def read(data, options):
    signal, title, position = Signal(), "", 0
    table = [cycles(UNIT, 2 * UNIT), cycles(UNIT, UNIT)]

    def send(part):
        signal.symbols(serial_bits(part, [0], [1] * 4, parity="O"), table)

    while (position := _start(data, position)) >= 0:
        head = data.index(START, position) + 1
        end = data.find(0, head + 9)
        if end < 0:
            break
        name = text(data[head + 9:end])
        last, first = (int.from_bytes(data[head + at:head + at + 2], "big") for at in (4, 6))
        length = (last - first & 0xFFFF) + 1
        kind = "Machine code" if data[head + 2] & 0x80 else "BASIC"
        title = title or name
        signal.mark(f"{kind}: {name or 'unnamed'}, {size(length)}")
        body = data[end + 1:end + 1 + length]
        if len(body) < length:
            signal.note(f"{name or 'The last program'} is shorter than its header says.")
        signal.silence(0.25)
        send(bytes([SYNC]) * LEADER + data[head - 1:end + 1])
        signal.symbols([1] * 100, table)
        send(body)
        signal.level = HIGH
        signal.symbols([1] * 8, table)
        signal.silence(0.75)
        # A few loaders leave more on the tape than they declare.
        position = end + 1 + length
        following = _start(data, position)
        extra = data[position:following if following >= 0 else len(data)]
        if extra.strip(b"\0"):
            verb = "is" if len(extra) == 1 else "are"
            signal.note(f"{size(len(extra))} after {name or 'a program'} {verb} not part of it, and left out.")
    return signal, None, title
