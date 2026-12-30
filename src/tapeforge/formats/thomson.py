"""Thomson TO7, TO8 and TO9: the bytes that the ROM reads, as FSK.

The gaps where the motor stops are not in the file, so they are put back.
"""

import re

from ..signal import LOW, Signal
from .kansas import Tones
from .phase import file_mark
from .reader import size

ONE = 1.0 / 900  # seconds that a bit of the leader lasts
# The filler is FF, but old copies have the odd bit wrong.
NEARLY_FF = b"".join(re.escape(bytes([byte])) for byte in range(256) if byte.bit_count() >= 5)
BLOCK = re.compile(b"([" + NEARLY_FF + rb"]*)\x01\x3c([\x00\x01\xff])", re.S)
FILLER = re.compile(rb"\xff{5,}\x01(\x3c[\x00\x01]|\x3d\x00|\x57\x49)", re.S)


def matches(data):
    return b"\xff\x01\x3c\x00" in data[:64]


def read(data, options):
    signal, title = Signal(), ""
    out = Tones(signal, 4500, 6300, 5, 7, level=LOW)
    position = max(data.find(b"\xff"), 0)
    while position < len(data):
        found = BLOCK.match(data, position)
        if found and found.end() < len(data):
            kind = found[2][0]
            end = min(found.end() + data[found.end()] + 2, len(data))
            block = data[found.end() - 3:end]
            if kind != 1:
                out.carrier(1000 * ONE)
            title = title or file_mark(signal, kind, block[4:])
            out.bytes(b"\xff" * len(found[1]) + block)
            if kind != 1:
                out.carrier(1000 * ONE)
        else:  # something of the program's own
            found = FILLER.search(data, position + 1)
            end = found.start() if found else len(data)
            signal.mark(f"Special data, {size(end - position)}")
            out.carrier(500 * ONE)
            out.bytes(data[position:end])
        position = end
    return signal, None, title
