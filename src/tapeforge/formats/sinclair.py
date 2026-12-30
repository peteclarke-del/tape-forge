"""Sinclair ZX80 and ZX81 programs, and the Jupiter Ace."""

import numpy as np

from ..signal import HIGH, Signal, cycles
from .reader import Reader, all_bits, chain, text

HALF = 150e-6
BIT_TABLE = [cycles(HALF, HALF) * count + [(1300e-6, 0)] for count in (4, 9)]
ALPHABET = ' ??????????"?$:?()><=+-*/;,.0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'


def _program(data, base, end):
    """Length of a program, from the variable that says where it ends."""
    return int.from_bytes(data[end - base:end - base + 2], "little") - base


def is_zx81(data):
    return len(data) > 116 and 100 < _program(data, 0x4009, 0x4014) <= len(data) + 1 and data[0] == 0


def _named(data):
    """Length of the name that a P81 file starts with."""
    return next((at + 1 for at, byte in enumerate(data[:128]) if byte & 0x80), 0)


def is_p81(data):
    return bool(_named(data)) and is_zx81(data[_named(data):])


def is_zx80(data):
    return len(data) > 40 and 40 <= _program(data, 0x4000, 0x400A) <= len(data) + 1


def _characters(name):
    codes = [ALPHABET.index(letter) if letter in ALPHABET else 0 for letter in name.upper()[:16]] or [0]
    codes[-1] |= 0x80
    return bytes(codes)


def read_zx81(data, options):
    if is_zx81(data):
        name, body = _characters(options.name), data
    else:
        name, body = data[:_named(data)], data[_named(data):]
    title = "".join(ALPHABET[code & 0x3F] for code in name)
    signal = Signal()
    signal.mark(f"Program: {title}")
    signal.silence(2)
    signal.symbols(all_bits(name + body[:_program(body, 0x4009, 0x4014)]), BIT_TABLE)
    return signal, None, title


def read_zx80(data, options):
    signal = Signal()
    signal.mark("Program")
    signal.silence(2)
    signal.symbols(all_bits(data[:_program(data, 0x4000, 0x400A)]), BIT_TABLE)
    return signal, None, ""


# Jupiter Ace: like the Spectrum, but with times and a type byte of its own

T = 1 / 3_250_000
ACE_TABLE = [cycles(795 * T, 801 * T), cycles(1585 * T, 1591 * T), cycles(2011 * T, 2011 * T),
             cycles(600 * T, 790 * T), cycles(903 * T, 4187 * T)]


def is_ace(data):
    return data[:2] == b"\x1a\0" and chain(data, 2, lambda head: int.from_bytes(head, "little"))


def read_ace(data, options):
    reader, signal, title = Reader(data), Signal(), ""
    while reader:
        block = reader.take(reader.number(2))
        header = len(block) == 26
        if header:
            name = text(block[1:11])
            title = title or name
            signal.mark(f"{'Bytes' if block[0] else 'Dictionary'}: {name}")
            signal.load = signal.load or (f"0 0 BLOAD {name}" if block[0] else f"LOAD {name}")
        else:
            signal.mark(f"Data, {len(block) - 1} bytes")
        if np.bitwise_xor.reduce(np.frombuffer(block, np.uint8)):
            signal.note("A checksum is wrong, so part of the tape may be damaged.")
        signal.level = HIGH
        signal.symbols([2] * (4096 if header else 512) + [3], ACE_TABLE)
        signal.symbols(all_bits((b"\0" if header else b"\xff") + block), ACE_TABLE)
        signal.symbols([4], ACE_TABLE)
        signal.silence(2)
    return signal, None, title
