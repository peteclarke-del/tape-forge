"""Tandy's computers and the Dragon."""

import numpy as np

from ..signal import HIGH, LOW, Signal, cycles
from .kansas import Tones
from .reader import all_bits, size, text

# TRS-80. The 500-baud format has a pulse to start each bit, and another in the
# middle of a 1. The 1500-baud one of the Model III is a long or a short cycle.

SYNC, FAST_SYNC = 0xA5, 0x7F


def _leader(data, filler):
    return len(data) - len(data.lstrip(filler))


def is_trs80(data):
    slow, fast = _leader(data, b"\0"), _leader(data, b"\x55")
    return data[slow:slow + 1] == b"\xa5" and slow > 7 or fast > 16 and data[fast:fast + 1] == b"\x7f"


def read_trs80(data, options):
    signal = Signal()
    fast = data[:1] == b"\x55"
    start = data.find(FAST_SYNC if fast else SYNC) + 1
    if not start:
        signal.note("The tape has no leader, and may not load.")
    body, name = data[start:], ""
    system = body[8:9] == b"\x55" if fast else body[:1] == b"\x55"
    if system and not fast:
        name = text(body[1:7])
        signal.mark(f"Machine code: {name}")
        signal.load = f"SYSTEM, then {name}, then / to start it"
    elif not fast and body[:3] == b"\xd3" * 3:
        name = text(body[3:4])
        signal.mark(f"BASIC: {name}")
        signal.load = "CLOAD, then RUN"
    else:
        signal.mark(f"Data, {size(len(body))}")
    if fast:
        table = [cycles(16 / 44100, 16 / 44100), cycles(8 / 44100, 8 / 44100)]
        signal.symbols(all_bits(data[:start]), table)
        signal.silence(0.001)  # while the ROM gets ready
        signal.symbols(all_bits(body), table)
        signal.note("Recorded at 1500 baud: only a Model III or 4 can load it.")
    else:
        scale = 500 / options.baud
        cell = [(735e-6 * scale, 0), (132.5e-6 * scale, HIGH), (132.5e-6 * scale, LOW)]
        table = [cell + [(0.001 * scale, 0)], cell * 2]
        leader = data[:start] if start > 200 else bytes(255) + data[start - 1:start]
        signal.symbols(all_bits(leader), table)
        signal.silence(0.001 * scale)
        signal.symbols(all_bits(body), table)
    return signal, None, name


# Color Computer, Dragon and MC-10. The files are often from emulators that need
# no leaders, so those are put back, with time for the computer to use a header.

LEADER = b"\x55" * 128
NAME_BLOCK, DATA_BLOCK, END_BLOCK = 0, 1, 0xFF


def _blocks(data):
    """Yield (leader length, block) wherever its checksum is right, then what is left."""
    bits = all_bits(data, False)
    # The bytes, as read from each of the eight bits that they could start at.
    whole = [np.packbits(bits[shift:], bitorder="little").tobytes() for shift in range(8)]
    position = 0
    while True:
        at = min((found for shift in range(8)
                  if (found := _next(whole[shift], (position - shift + 7) // 8, shift)) is not None), default=None)
        if at is None:
            rest = whole[position % 8][position // 8:]
            if rest.strip(b"\x55\x00\xff"):
                yield None, rest
            return
        stream = whole[at % 8][at // 8:]
        block = stream[1:stream[2] + 4]
        yield (at - position) // 8, block
        position = at + 8 * (len(block) + 1)


def _next(stream, start, shift):
    """The bit where the next good block starts, among bytes at one bit offset."""
    at = max(start, 0) - 1
    while (at := stream.find(b"\x3c", at + 1)) >= 0:
        if at + 3 <= len(stream):
            end = at + 3 + stream[at + 2]
            if end < len(stream) and sum(stream[at + 1:end]) & 0xFF == stream[end]:
                return at * 8 + shift
    return None


def is_coco(data):
    start = _leader(data[:4096], b"\x55")
    if data[start:start + 1] == b"\x7f":  # a fast TRS-80 tape
        return False
    return (start or data[:1] == b"\x3c") and next(_blocks(data[:4096]), (None,))[0] is not None


def read_coco(data, options):
    signal, title, last = Signal(), "", NAME_BLOCK
    out = Tones(signal, 1200, 2400, 1, 1)
    gap = 15 if options.machine == "mc10" or options.suffix == ".c10" else 1

    def send(part):
        out.bits(all_bits(part, False))

    for leader, block in _blocks(data):
        if leader is None:
            signal.mark(f"Special data, {size(len(block))}")
            signal.note("Part of the tape is not in the normal format; it is recorded as it is.")
            send(LEADER + block)
            break
        kind = block[0]
        if kind == NAME_BLOCK:
            name = text(block[2:10])
            title = title or name
            what = {0: "BASIC", 1: "Data", 2: "Machine code"}.get(block[10] if len(block) > 10 else 0, "File")
            signal.mark(f"{what}: {name}")
            if what == "Machine code":
                signal.load = signal.load or "CLOADM, then EXEC"
        if last in (NAME_BLOCK, END_BLOCK) or kind == NAME_BLOCK:
            signal.silence(gap if last != NAME_BLOCK or signal.seconds == 0 or gap == 1 else 1)
            send(LEADER)
        else:
            send(b"\x55" * max(leader, 1))
        send(b"\x55\x3c" + block + b"\x55")
        last = kind
    return signal, None, title
