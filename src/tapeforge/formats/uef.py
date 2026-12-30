"""UEF: Acorn Electron, BBC Micro and Atom tapes.

A cycle is a low pulse then a high one, unless the phase is changed.
"""

import zlib

import numpy as np

from ..errors import TapeError
from ..signal import HIGH, LOW, Signal
from .reader import Reader, bit_pulses, serial_bits, text

MAGIC = b"UEF File!\0"
MAX_SIZE = 64 << 20
TARGETS = {0: "bbc", 1: "electron", 2: "bbc", 3: "bbc", 4: "atom"}


def unpack(data):
    if data[:2] != b"\x1f\x8b":
        return data
    out = b""
    while data[:2] == b"\x1f\x8b":  # some tools write one gzip member per chunk
        inflater = zlib.decompressobj(31)
        try:
            out += inflater.decompress(data, MAX_SIZE - len(out) + 1)
        except zlib.error as error:
            raise TapeError("The compressed UEF is damaged and cannot be unpacked.") from error
        if len(out) > MAX_SIZE:
            raise TapeError("The UEF unpacks to more than 64 MB, which cannot be right.")
        if not inflater.eof:
            raise TapeError("The compressed UEF is truncated.")
        data = inflater.unused_data
    return out


def matches(data):
    if data[:2] == b"\x1f\x8b":
        try:
            return zlib.decompressobj(31).decompress(data, 64).startswith(MAGIC)
        except zlib.error:
            return False
    return data.startswith(MAGIC)


class _Writer:
    def __init__(self, signal):
        self.signal = signal
        self.base = 1200.0
        self.cycles_per_zero = 1
        self.phase = 180

    def set_level(self):
        self.signal.level = LOW if 90 <= self.phase < 270 else HIGH

    @property
    def slow(self):
        return 1 / (2 * self.base)

    @property
    def fast(self):
        return 1 / (4 * self.base)

    def bits(self, bits):
        n = self.cycles_per_zero
        self.signal.pulses(bit_pulses(bits, self.slow, self.fast, 2 * n, 4 * n))

    def carrier(self, cycles):
        self.signal.tone(self.fast, 2 * cycles)

    def framed(self, data, extra_wave=False, last_too=True, **frame):
        """Bytes with start and stop bits, optionally a short wave after each."""
        if not extra_wave:
            self.bits(serial_bits(data, [0], **frame))
            return
        for index in range(len(data)):
            self.bits(serial_bits(data[index:index + 1], [0], **frame))
            if last_too or index < len(data) - 1:
                self.carrier(1)


def acorn_label(data):
    """Name a standard Acorn filing-system block."""
    if data[:1] == b"\x2a":
        end = data.find(b"\0", 1, 13)
        if end > 0 and len(data) >= end + 18:
            number = int.from_bytes(data[end + 9:end + 11], "little")
            length = int.from_bytes(data[end + 11:end + 13], "little")
            return f"{text(data[1:end])} block {number:02X}, {length} bytes"
    return f"Data, {len(data)} bytes"


def read(data, options):
    data = unpack(data)
    reader = Reader(data, len(MAGIC) + 2)
    signal = Signal()
    out = _Writer(signal)
    targets, title, multiplexed = [], "", False
    while reader:
        kind, length = reader.unpack("HI")
        body = Reader(reader.take(length))
        if kind == 0x0105 or kind in (0x0100, 0x0104) and b"****" in body.data[:7]:
            targets.append("atom")
        if kind == 0x0005 and length:
            targets.append(TARGETS.get(body.number(1) >> 4))
        elif kind == 0x0009:
            title = text(body.rest())
        elif kind == 0x0100:
            signal.mark(acorn_label(body.data))
            out.framed(body.rest(), stop=[1])
        elif kind == 0x0102:
            unused = body.number(1)
            bits = np.unpackbits(np.frombuffer(body.rest(), np.uint8), bitorder="little")
            signal.mark("Raw bits")
            out.bits(bits[:max(len(bits) - unused, 0)])
        elif kind == 0x0104:
            data_bits, parity, stop = body.unpack("BBb")
            if not 1 <= data_bits <= 8 or chr(parity) not in "NEO":
                raise TapeError("The UEF has a data block in an unknown serial format.")
            signal.mark(f"Data, {length - 3} bytes, {data_bits}{chr(parity)}{abs(stop)}")
            out.framed(body.rest(), extra_wave=stop < 0, stop=[1] * abs(stop),
                       data_bits=data_bits, parity=chr(parity))
        elif kind == 0x0105:
            signal.mark(f"Atom data, {length} bytes")
            out.framed(body.rest(), extra_wave=True, last_too=False, stop=[1])
        elif kind == 0x0110:
            out.carrier(body.number(2))
        elif kind == 0x0111:
            before, after = body.unpack("HH")
            out.carrier(before)
            out.bits(serial_bits(b"\xaa", [0], [1]))
            out.carrier(after)
        elif kind == 0x0112:
            signal.silence(body.number(2) / (2 * out.base))
            out.set_level()
        elif kind == 0x0116:
            seconds, = body.unpack("f")
            if not 0 <= seconds < 3600:
                raise TapeError("The UEF has an impossible gap length.")
            signal.silence(seconds)
            out.set_level()
        elif kind == 0x0113:
            base, = body.unpack("f")
            if not 300 <= base <= 9600:
                raise TapeError(f"The UEF asks for an impossible base frequency ({base:g} Hz).")
            out.base = base
        elif kind == 0x0114:
            security_cycles(out, body)
        elif kind == 0x0115:
            out.phase = body.number(2) % 360
            if out.phase not in (0, 180):
                signal.note(f"Recorded phase of {out.phase} degrees rounded to 0 or 180.")
            out.set_level()
        elif kind == 0x0117:
            baud = body.number(2)
            if baud not in (300, 1200):
                raise TapeError(f"The UEF asks for {baud} baud; only 300 and 1200 exist.")
            out.cycles_per_zero = 1200 // baud
        elif kind == 0x0120:
            signal.mark(text(body.rest()) or "Marker")
        elif kind in (0x0101, 0x0103):
            multiplexed = True
        elif kind == 0x0131:
            signal.mark("Start of a tape side")
        elif 0x0100 <= kind < 0x0200 and kind != 0x0130:
            signal.note(f"Skipped unknown tape chunk &{kind:04X}.")
    if multiplexed:
        signal.note("Ignored multiplexed copies of the data.")
    machine = next((t for t in targets if t), None)
    return signal, machine, title


def security_cycles(out, body):
    count = body.number(3)
    first, last = body.unpack("BB")
    bits = np.unpackbits(np.frombuffer(body.rest(), np.uint8))
    if count > len(bits):
        raise TapeError("A security-cycle chunk in the UEF is truncated.")
    if not count:
        return
    durations = np.repeat(np.where(bits[:count], out.fast, out.slow), 2)
    if first == ord("P"):
        # The high half only: the low half before it is missing.
        durations = durations[1:]
        out.signal.level = -out.signal.level
    elif last == ord("P"):
        durations = durations[:-1]
    out.signal.pulses(durations)
