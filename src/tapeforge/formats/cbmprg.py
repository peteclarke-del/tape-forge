"""Commodore program files, recorded as the computer's own SAVE would.

A byte is a long and a medium cycle, then for each bit a short and a medium
one in either order, then the same for odd parity. Everything is sent twice.
"""

import numpy as np

from ..errors import TapeError
from ..machines import MACHINES
from ..signal import LOW, Signal, cycles
from .reader import all_bits, size, text

SHORT, MEDIUM, LONG = range(3)
WIDTHS = {  # timer cycles, as measured from tapes that each one saved
    "c64": (384, 528, 688), "vic20": (352, 496, 656), "pet": (352, 512, 672), "c16": (424, 848, 1696)}
LEADERS = {"c64": (27136, 5376), "vic20": (27136, 5376), "pet": (27136, 5376), "c16": (16382, 16382)}
# What follows the first copy of a block, and the second.
ENDS = {"c64": ([LONG] + [SHORT] * 80, [LONG] + [SHORT] * 79),
        "c16": ([MEDIUM] + [SHORT] * 193 + [MEDIUM] + [SHORT] * 242, [MEDIUM] + [SHORT] * 193 + [MEDIUM])}
STARTS = {0x0801: "c64", 0x0401: "pet", 0x1001: "c16", 0x1201: "vic20"}
BASIC = {"c64": (0x0801,), "pet": (0x0401,), "c16": (0x1001,), "vic20": (0x1001, 0x0401, 0x1201)}
P00 = b"C64File\0"


def is_program(data):
    start = int.from_bytes(data[:2], "little")
    # PROG heads a JR-100 file, which has the same suffix.
    return 3 < len(data) and start >= 0x0200 and start + len(data) - 2 <= 0x10000 and not data.startswith(b"PROG")


def is_p00(data):
    return data.startswith(P00)


def is_t64(data):
    return data[:3] == b"C64" and data[3:4] in b"S " and len(data) > 96


def _t64_files(data):
    count = max(int.from_bytes(data[34:36], "little"), 1)
    entries = [data[at:at + 32] for at in range(64, min(64 + 32 * count, len(data)), 32)]
    entries = [entry for entry in entries if len(entry) == 32 and entry[0]]
    offsets = sorted(int.from_bytes(entry[8:12], "little") for entry in entries) + [len(data)]
    for entry in entries:
        start, end, offset = (int.from_bytes(entry[a:b], "little") for a, b in ((2, 4), (4, 6), (8, 12)))
        # The end address is often wrong, so it only counts if it fits.
        room = next(other for other in offsets if other > offset) - offset if offset < len(data) else 0
        length = min(end - start, room) if end > start else room
        yield entry[16:32].rstrip(b" \xa0\0"), start, data[offset:offset + length]


def _tokens(data):
    bits = all_bits(data, False).reshape(-1, 8)
    bits = np.concatenate([bits, 1 ^ (bits.sum(axis=1, keepdims=True) & 1)], axis=1)
    pairs = np.stack([np.where(bits, MEDIUM, SHORT), np.where(bits, SHORT, MEDIUM)], axis=2).reshape(len(bits), -1)
    return np.insert(pairs, 0, [[LONG], [MEDIUM]], axis=1).ravel()


def _twice(data, leader, ends):
    data += bytes([np.bitwise_xor.reduce(np.frombuffer(data, np.uint8))])
    return np.concatenate([
        [SHORT] * leader, _tokens(bytes(range(0x89, 0x80, -1)) + data), ends[0],
        _tokens(bytes(range(9, 0, -1)) + data), ends[1]])


def read(data, options):
    if is_t64(data):
        files = list(_t64_files(data))
    elif is_p00(data):
        files = [(data[8:24].split(b"\0")[0], int.from_bytes(data[26:28], "little"), data[28:])]
    else:
        files = [(options.name[:16].upper().encode("ascii", "replace"), int.from_bytes(data[:2], "little"), data[2:])]
    files = [entry for entry in files if entry[2]]
    if not files:
        raise TapeError("There are no programs in this file.")
    machine = options.machine or STARTS.get(files[0][1], "c64")
    clock = MACHINES[machine].clocks[bool(options.ntsc)]
    table = [cycles(width / clock / 2, width / clock / 2, level=LOW) for width in WIDTHS[machine]]
    leaders, ends = LEADERS[machine], ENDS.get(machine, ENDS["c64"])
    signal = Signal()
    signal.ntsc = bool(options.ntsc)
    for name, start, body in files:
        label = text(name.lower().title() if name.isupper() else name)
        basic = start in BASIC[machine]
        signal.mark(f"{'BASIC' if basic else 'Machine code'}: {label}, {size(len(body))}")
        head = bytes([1 if basic else 3]) + start.to_bytes(2, "little")
        head += (start + len(body) & 0xFFFF).to_bytes(2, "little") + name.ljust(16)
        signal.symbols(_twice(head.ljust(192), leaders[0], ends), table)
        signal.level = LOW
        signal.silence(0.4)
        signal.symbols(_twice(body, leaders[1], ends), table)
        signal.silence(1.5)
    if files[0][1] not in BASIC[machine]:
        signal.load = 'LOAD "",1,1' if machine != "pet" else "LOAD, then SYS and its address"
    signal.note("Made from a program file, as if the computer had saved it.")
    return signal, machine, text(files[0][0])
