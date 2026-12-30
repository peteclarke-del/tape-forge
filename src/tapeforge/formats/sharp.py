"""Sharp MZ: each part is recorded twice, with a count of its 1 bits."""

import numpy as np

from ..signal import Signal, cycles
from .reader import Reader, all_bits, size, text

HEADER = 128
KINDS = {1: "Machine code", 2: "BASIC", 3: "BASIC data", 4: "BASIC data", 5: "BASIC"}
# Seconds high and low of a short and a long pulse.
TIMES = {"mz700": ((240e-6, 264e-6), (464e-6, 494e-6)), "mz80b": ((167e-6, 167e-6), (333e-6, 333e-6))}
GAPS = {"mz700": (22000, 11000), "mz80b": (10000, 5000)}


def matches(data):
    if len(data) < HEADER or not 1 <= data[0] <= 0xA5:
        return False
    end = HEADER + int.from_bytes(data[18:20], "little")
    # The oldest programs have a name with no return to end it.
    return end <= len(data) + 1 if b"\r" in data[1:18] else abs(end - len(data)) <= 1


def read(data, options):
    machine = options.machine or "mz700"
    reader, signal, title = Reader(data), Signal(), ""
    table = [cycles(*TIMES[machine][0]), cycles(*TIMES[machine][1])]

    def section(body, gap, mark):
        signal.symbols([0] * gap + [1] * mark + [0] * mark + [1], table)
        bits = all_bits(body)
        framed = np.insert(all_bits(body + (int(bits.sum()) & 0xFFFF).to_bytes(2, "big")).reshape(-1, 8), 0, 1, axis=1)
        copy = [*framed.ravel(), 1]
        signal.symbols(copy + [0] * 256 + copy, table)
        signal.silence(1.8)

    if not options.machine:
        signal.note("If it is for an MZ-80B or MZ-2000, choose that computer: its tapes run faster.")
    while reader:
        if len(data) - reader.position < HEADER:
            signal.note("There is something unreadable at the end of the file, which was left out.")
            break
        head = reader.take(HEADER)
        length = int.from_bytes(head[18:20], "little")
        name = text(head[1:18].split(b"\r")[0])
        title = title or name
        signal.mark(f"{KINDS.get(head[0], 'File')}: {name}, {size(length)}")
        body = reader.take(min(length, len(data) - reader.position))
        if len(body) < length:
            signal.note("The last program is cut short.")
            body = body.ljust(length, b"\0")
        section(head, GAPS[machine][0], 40)
        section(body, GAPS[machine][1], 20)
    return signal, None, title
