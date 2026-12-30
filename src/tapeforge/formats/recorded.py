"""Files that hold the recorded signal itself, as levels over time."""

import numpy as np

from ..errors import TapeError
from ..signal import HIGH, LOW, Signal
from .reader import text


def _from_samples(signal, high, rate):
    """Runs of equal samples become pulses."""
    high = np.asarray(high, dtype=bool)
    if not len(high):
        raise TapeError("The tape is empty.")
    changes = np.concatenate(([0], np.flatnonzero(high[1:] != high[:-1]) + 1, [len(high)]))
    signal.level = HIGH if high[0] else LOW
    signal.pulses(np.diff(changes) / rate)


# Fujitsu FM-7: a level and a length in units of 9 microseconds

T77 = b"XM7 TAPE IMAGE 0"


def is_t77(data):
    return data.startswith(T77)


def read_t77(data, options):
    body = data[len(T77):]
    words = np.frombuffer(body[:len(body) // 2 * 2], ">u2")
    signal = Signal()
    signal.add((words & 0x7FFF) * 9e-6, np.where(words & 0x8000, HIGH, LOW))
    return signal, None, ""


# Sharp X1: one bit for each sample

def is_x1(data):
    if data.startswith(b"TAPE") and len(data) > 40:
        return 1000 <= int.from_bytes(data[28:32], "little") <= 200_000
    return data[:4] in (b"\x40\x1f\0\0", b"\x44\xac\0\0", b"\x22\x56\0\0") and len(data) > 1000


def read_x1(data, options):
    if data.startswith(b"TAPE"):
        title, rate = text(data[4:21].split(b"\0")[0]), int.from_bytes(data[28:32], "little")
        count, body = int.from_bytes(data[32:36], "little"), data[40:]
    else:
        title, rate, body = "", int.from_bytes(data[:4], "little"), data[4:]
        count = 8 * len(body)
    signal = Signal()
    if count > 8 * len(body):
        signal.note("The file is shorter than its header says.")
    _from_samples(signal, np.unpackbits(np.frombuffer(body, np.uint8))[:count], rate)
    return signal, None, "" if title.startswith("auto conv") else title


# Enterprise: samples of 1, 2, 4 or 8 bits

EP64 = bytes.fromhex("0275CD721C445126")
EP64_HEADER = 4096


def is_enterprise(data):
    return data.startswith(EP64) and len(data) > EP64_HEADER


def read_enterprise(data, options):
    bits, rate = (int.from_bytes(data[at:at + 4], "big") for at in (8, 12))
    if bits not in (1, 2, 4, 8) or not 10_000 <= rate <= 120_000:
        raise TapeError("The Enterprise tape has a damaged header.")
    # The top bit of a sample is its sign.
    high = np.unpackbits(np.frombuffer(data[EP64_HEADER:], np.uint8))[::bits]
    signal = Signal()
    _from_samples(signal, high, rate)
    return signal, None, ""
