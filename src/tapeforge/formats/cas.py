"""MSX CAS: the bytes of each tape block behind an eight-byte marker."""

from ..signal import HIGH, Signal
from .reader import bit_pulses, serial_bits, text

MARKER = bytes.fromhex("1FA6DEBACC137D74")
KINDS = {0xEA: "ASCII", 0xD0: "Binary", 0xD3: "BASIC"}


def matches(data):
    return MARKER in data[:4096]


def read(data, options):
    baud = options.baud
    zero, one = 1 / (2 * baud), 1 / (4 * baud)
    signal = Signal()
    title = ""
    starts = []
    position = data.find(MARKER)
    while position >= 0:
        starts.append(position + len(MARKER))
        position = data.find(MARKER, position + len(MARKER))
    for index, start in enumerate(starts):
        end = starts[index + 1] - len(MARKER) if index + 1 < len(starts) else len(data)
        block = data[start:end]
        kind = KINDS.get(block[0]) if len(block) >= 16 and len(set(block[:10])) == 1 else None
        if kind:
            name = text(block[10:16])
            title = title or name
            signal.mark(f"{kind}: {name}")
        else:
            signal.mark(f"Data, {len(block)} bytes")
        if index:
            signal.silence(2.0 if kind else 1.0)
        signal.level = HIGH
        # The BIOS writes 16000 or 4000 short cycles at 1200 baud, and the same
        # length of time at 2400.
        signal.tone(one, 2 * (16000 if kind else 4000) * baud // 1200)
        signal.pulses(bit_pulses(serial_bits(block, [0], [1, 1]), zero, one, 2, 4))
    return signal, "msx", title
