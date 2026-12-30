"""Shared parts of the format readers."""

import struct

import numpy as np

from ..errors import TapeError


class Reader:
    """Little-endian fields from bytes, with a readable error at the end."""

    def __init__(self, data, position=0):
        self.data = data
        self.position = position

    def __bool__(self):
        return self.position < len(self.data)

    def take(self, count):
        end = self.position + count
        if end > len(self.data):
            raise TapeError("The file ends part-way through a block; it is probably truncated.")
        part = self.data[self.position:end]
        self.position = end
        return part

    def number(self, size):
        return int.from_bytes(self.take(size), "little")

    def unpack(self, layout):
        return struct.unpack("<" + layout, self.take(struct.calcsize("<" + layout)))

    def rest(self):
        return self.take(len(self.data) - self.position)


def run_lengths(data, long_size):
    """Byte-sized lengths, where 0 means the real one follows in long_size bytes."""
    parts, position = [], 0
    while position < len(data):
        zero = data.find(0, position)
        if zero < 0:
            zero = len(data)
        parts.append(np.frombuffer(data, np.uint8, zero - position, position).astype(np.int64))
        if zero + 1 + long_size > len(data):
            break
        parts.append(np.array([int.from_bytes(data[zero + 1:zero + 1 + long_size], "little")], dtype=np.int64))
        position = zero + 1 + long_size
    return np.concatenate(parts) if parts else np.zeros(0, dtype=np.int64)


def text(raw):
    return "".join(chr(b) if 32 <= b < 127 else " " for b in raw).strip()


def serial_bits(data, start, stop, data_bits=8, parity="N", msb_first=False):
    """Frame bytes as a flat array of bits: start bits, data, parity, stop bits."""
    values = np.frombuffer(bytes(data), dtype=np.uint8)
    order = "big" if msb_first else "little"
    bits = np.unpackbits(values[:, None], axis=1, bitorder=order)[:, :data_bits]
    columns = [np.tile(np.array(start, np.uint8), (len(values), 1)), bits]
    if parity in "EO":
        odd = bits.sum(axis=1, dtype=np.uint8) & 1
        columns.append((odd if parity == "E" else odd ^ 1)[:, None])
    columns.append(np.tile(np.array(stop, np.uint8), (len(values), 1)))
    return np.concatenate(columns, axis=1).astype(np.uint8).ravel()


def bit_pulses(bits, zero, one, zero_count=2, one_count=2):
    """Each bit becomes a number of equal pulses that depends on its value."""
    bits = np.asarray(bits, dtype=bool)
    return np.repeat(np.where(bits, one, zero), np.where(bits, one_count, zero_count))


def all_bits(data, msb_first=True):
    """The bits of some bytes, with no framing."""
    return np.unpackbits(np.frombuffer(bytes(data), np.uint8), bitorder="big" if msb_first else "little")


def size(count, noun="byte"):
    return f"{count:,} {noun}{'' if count == 1 else 's'}"


def chain(data, header, length):
    """Whether length-prefixed blocks fill the data exactly."""
    position = 0
    while position + header <= len(data):
        position += header + length(data[position:position + header])
    return position == len(data) > 0
