"""Atari 8-bit CAS: records for the 410 and 1010, or raw pulses for turbo decks.

The normal recorder uses two tones that are not multiples of the baud rate, so
the phase has to run on from one bit to the next.
"""

import numpy as np

from ..errors import TapeError
from ..signal import HIGH, LOW, Signal, cycles
from .reader import Reader, serial_bits, size, text

MARK, SPACE = 5327.0, 3995.0  # Hz of a 1 and a 0
NEW_PART = 3000  # ms of leader


def matches(data):
    return data.startswith(b"FUJI")


class _Tones:
    def __init__(self, signal):
        self.signal = signal
        self.half = 0.0  # how far through a half cycle the last bit ended
        self.held = 0.0  # seconds since the last crossing

    def send(self, ones, seconds):
        """A tone for each entry, of the given lengths."""
        seconds = np.asarray(seconds, dtype=float)
        halves = np.cumsum(2 * np.where(ones, MARK, SPACE) * seconds) + self.half
        if not len(halves):
            return
        times = np.concatenate(([0], np.cumsum(seconds)))
        crossings = np.interp(np.arange(1, int(halves[-1]) + 1), np.concatenate(([self.half], halves)), times)
        self.signal.pulses(np.diff(crossings, prepend=-self.held))
        self.held = times[-1] - crossings[-1] if len(crossings) else self.held + times[-1]
        self.half = halves[-1] % 1

    def flush(self):
        if self.held:
            self.signal.pulses([self.held])
        self.half = self.held = 0.0


def _how_to_load(record):
    """What the first record of a file is meant for."""
    if len(record) < 9 or record[:2] != b"UU":
        return ""
    body = record[3:]
    if body[:2] == b"\0\0":
        return "CLOAD, press RETURN, then RUN"
    if body[0] in b"0123456789":
        return 'ENTER "C:", press RETURN, then RUN'
    return ""


def read(data, options):
    reader, signal, title = Reader(data), Signal(), ""
    out, baud, rate = _Tones(signal), 600, 0
    records = parts = 0
    first_level, msb_first = LOW, False

    def leader(milliseconds):
        nonlocal parts
        if milliseconds >= NEW_PART or not parts:
            parts += 1
            signal.mark(f"Part {parts}")
        if milliseconds:
            out.send([True], [milliseconds / 1000])

    while reader:
        kind = reader.take(4)
        length, aux = reader.unpack("HH")
        body = reader.take(min(length, len(data) - reader.position))
        if len(body) < length:
            signal.note("The file is cut short, so the end of the tape is missing.")
        if kind == b"FUJI":
            title = title or text(body)
        elif kind == b"baud":
            if not 50 <= aux <= 5000:
                raise TapeError(f"The Atari tape asks for {aux} baud, which cannot be right.")
            baud = aux
        elif kind == b"data":
            leader(aux)
            bits = serial_bits(body, [0], [1])
            out.send(bits, np.full(len(bits), 1 / baud))
            if not records:
                signal.load = _how_to_load(body)
            records += 1
        elif kind == b"fsk ":
            leader(aux)
            lengths = np.frombuffer(body[:length // 2 * 2], "<u2") / 10_000
            out.send(np.arange(len(lengths)) % 2 == 1, lengths)
        elif kind == b"pwms":
            out.flush()
            rate = int.from_bytes(body[:2], "little")
            first_level, msb_first = HIGH if aux & 3 == 2 else LOW, bool(aux & 4)
        elif kind in (b"pwmc", b"pwmd", b"pwml"):
            if not rate:
                raise TapeError("The Atari tape has turbo data with no sample rate.")
            out.flush()
            signal.note("Part of it is for a turbo recorder, and will not load with a normal one.")
            signal.level = first_level
            if kind == b"pwmc":
                signal.silence(aux / 1000)
                for at in range(0, length - 2, 3):
                    signal.tone(body[at] / rate / 2, 2 * int.from_bytes(body[at + 1:at + 3], "little"))
            elif kind == b"pwml":
                signal.silence(aux / 1000)
                signal.pulses(np.frombuffer(body[:length // 2 * 2], "<u2") / rate)
            else:
                halves = [aux & 0xFF, aux >> 8]
                bits = np.unpackbits(np.frombuffer(body, np.uint8), bitorder="big" if msb_first else "little")
                signal.symbols(bits, [cycles(*[half / rate / 2] * 2, level=first_level) for half in halves])
        else:
            signal.note("Skipped a chunk of an unknown kind.")
    if records:
        out.send([True], [0.5])
        signal.mark(f"End, after {size(records, 'record')}")
    out.flush()
    return signal, None, title
