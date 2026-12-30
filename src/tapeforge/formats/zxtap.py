"""ZX Spectrum TAP: ROM-format blocks, each with a two-byte length."""

import numpy as np

from ..errors import TapeError
from ..signal import Signal
from .reader import Reader, bit_pulses, text

T = 1 / 3_500_000
KINDS = ("Program", "Number array", "Character array", "Bytes")


def matches(data):
    position = blocks = 0
    while position + 2 <= len(data):
        length = int.from_bytes(data[position:position + 2], "little")
        if length < 1:
            return False
        position += 2 + length
        blocks += 1
    return blocks > 0 and position == len(data)


def label(data):
    if len(data) == 19 and data[0] == 0 and data[1] < 4:
        return f"{KINDS[data[1]]}: {text(data[2:12])}"
    return f"Data, {max(len(data) - 2, 0)} bytes"


def data_pulses(data, zero, one, used_bits=8):
    bits = np.unpackbits(np.frombuffer(data, np.uint8))
    if used_bits < 8 and len(bits):
        bits = bits[:len(bits) - 8 + used_bits]
    return bit_pulses(bits, zero * T, one * T)


def rom_block(signal, data, pause):
    signal.tone(2168 * T, 8063 if data[:1] < b"\x80" else 3223)
    signal.pulses(np.array([667, 735]) * T)
    signal.pulses(data_pulses(data, 855, 1710))
    signal.pause(pause)


def read(data, options):
    reader = Reader(data)
    signal = Signal()
    title = ""
    while reader:
        block = reader.take(reader.number(2))
        if not block:
            raise TapeError("The TAP file has an empty block; it is probably damaged.")
        name = label(block)
        if not title and ": " in name:
            title = name.split(": ", 1)[1]
        if np.bitwise_xor.reduce(np.frombuffer(block, np.uint8)):
            signal.note(f"{name}: checksum is wrong (deliberate on some protected tapes).")
        signal.mark(name)
        rom_block(signal, block, 1.0)
    return signal, "spectrum", title
