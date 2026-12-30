"""Computers that carry the data in where the signal changes level.

Most of them always change between bits, and change again inside a 1.
"""

import re

import numpy as np

from ..errors import TapeError
from ..signal import HIGH, LOW, Signal, cycles
from .reader import Reader, all_bits, bit_pulses, chain, serial_bits, size, text


def _bits(signal, bits, time):
    signal.pulses(bit_pulses(bits, time, time / 2, 1, 2))


# Exidy Sorcerer and SOL-20, which share a header and checksum

BYTE_FRAME = [0], [1, 1]


def _checksum(data):
    total = 0
    for byte in data:
        total = 0xFF - (byte - total & 0xFF)
    return total


def read_sorcerer(data, options):
    signal = Signal()
    signal.mark(f"Data, {size(len(data))}")
    _bits(signal, np.ones(6000), 1 / 1200)
    _bits(signal, serial_bits(data, *BYTE_FRAME), 1 / 1200)
    _bits(signal, np.ones(200), 1 / 1200)
    return signal, None, ""


def is_svt(data):
    return data.startswith(b"SVT")


def read_svt(data, options):
    """A text file of commands, one to a line."""
    signal, title, files = Signal(), "", []
    for line in data.decode("latin-1").splitlines()[1:]:
        kind, rest = line[:1], line[2:]
        if kind == "C" and rest.strip().isdigit():
            files.append((kind, int(rest) / 10))
        elif kind == "S" and rest.strip().isdigit():
            files.append((kind, int(rest) / 10))
        elif kind == "H":
            files.append((kind, rest, bytearray()))
        elif kind == "D" and files and files[-1][0] == "H":
            files[-1][2].extend(int(byte, 16) for byte in re.findall("[0-9A-F]{2}", rest))
        elif kind == "B" and rest.strip() != "1200":
            signal.note("The tape asks for 300 baud, but is recorded at 1200.")
    for kind, value, *body in files:
        if kind == "S":
            signal.pause(value)
        elif kind == "C":
            _bits(signal, np.ones(round(value * 1200)), 1 / 1200)
        else:
            name, rest = value[:5].split(" ")[0], value[5:]
            fields = [int(part, 16) for part in re.findall("[0-9A-F]+", rest)]
            if len(fields) < 4:
                raise TapeError("The SOL-20 tape has a damaged header.")
            title = title or name
            _, length = fields[:2]
            signal.mark(f"{name}, {size(length)}")
            head = name.encode().ljust(5) + b"\0" + bytes([fields[0] & 0xFF])
            head += b"".join((field & 0xFFFF).to_bytes(2, "little") for field in fields[1:4]) + bytes(3)
            # Each 256 bytes come with their checksum, but not the last few.
            data = bytes(body[0][:length + length // 256])
            last = data[len(data) // 257 * 257:]
            out = bytes(100) + b"\1" + head + bytes([_checksum(head)]) + data
            _bits(signal, serial_bits(out + (bytes([_checksum(last)]) if last else b""), *BYTE_FRAME), 1 / 1200)
    return signal, None, title


# Colour Genie

GENIE = b"Colour Genie - Virtual Tape File"


def _genie_start(data):
    start = data.find(b"\0") + 1 if data.startswith(GENIE) else 0
    return start, len(data[start:]) - len(data[start:].lstrip(b"\xaa"))


def is_genie(data):
    start, leader = _genie_start(data)
    return data[start + leader:start + leader + 1] == b"\x66" and (leader == 0 or leader > 100)


def read_genie(data, options):
    start, leader = _genie_start(data)
    body = data[start + leader:]
    signal = Signal()
    system = body[1:2] == b"\x55"
    name = text(body[2:8]) if system else ""
    signal.mark(f"Machine code: {name}" if system else f"BASIC, {size(len(body))}")
    if name:
        signal.load = f"SYSTEM, then {name}, then / to start it"
    signal.level = HIGH
    _bits(signal, all_bits(b"\xaa" * 256 + body + b"\0"), 1 / 1200)
    return signal, None, name


# Radio-86RK and its many relatives: 256 zeros, then E6

RK_HALVES = {"mikrosha": 22 / 44000, "sam": 60 / 44000}
RK_SUFFIXES = {".rku": "ut88", ".rk8": "sam", ".rks": "specialist", ".rko": "orion", ".rka": "apogee",
               ".rkm": "mikrosha", ".rkp": "partner"}


def read_rk(data, options):
    signal = Signal()
    machine = options.machine or RK_SUFFIXES.get(options.suffix, "rk86")
    half = RK_HALVES.get(machine, 20 / 44000)
    signal.mark(f"Data, {size(len(data))}")
    sync = b"" if options.suffix in (".gam", ".g16", ".pki") else b"\xe6"
    signal.symbols(all_bits(bytes(256) + sync + data), [cycles(half, half, level=LOW), cycles(half, half)])
    return signal, machine, ""


# PMD 85: 8N2, with files that are either one program or a package of blocks

PMD_HEAD = b"\xff" * 16 + bytes(16) + b"\x55" * 16


def _pmd_size(header):
    return int.from_bytes(header, "little")


def is_pmd(data):
    return data.startswith(PMD_HEAD) or data[2:50] == PMD_HEAD and chain(data, 2, _pmd_size)


def read_pmd(data, options):
    signal, title, reader = Signal(), "", Reader(data)
    blocks = [data[:63], data[63:]] if data.startswith(PMD_HEAD) else []
    while not blocks and reader or reader and reader.position:
        blocks.append(reader.take(reader.number(2)))
    half = 1 / 2400

    def bits(values):
        signal.symbols(values, [cycles(half, half), cycles(half, half, level=LOW)])

    bits(np.ones(3600, np.uint8))
    for block in blocks:
        if block.startswith(PMD_HEAD):
            name = f"{block[48]:02d} {text(block[54:62])}"
            title = title or name
            signal.mark(f"Program {name}")
            bits(np.ones(1200, np.uint8))
        else:
            signal.mark(f"Data, {size(len(block))}")
            bits(np.ones(600, np.uint8))
        bits(serial_bits(block, *BYTE_FRAME))
    bits(np.ones(100, np.uint8))
    return signal, None, title


# Panasonic JR-200: the header at 600 baud, and the rest usually at 2400

JR_UNIT = 1 / 4800


def is_jr200(data):
    return data[:3] == b"\x02\x2a\x00" and len(data) > 33 and data[3] == 26


def read_jr200(data, options):
    signal, reader, slow = Signal(), Reader(data), True
    name = text(data[6:22].replace(b"\0", b" "))
    baud = 600 if data[23] else 2400

    def bits(values, slow):
        signal.pulses(bit_pulses(values, JR_UNIT, 2 * JR_UNIT, 8 if slow else 2, 4 if slow else 1))

    signal.mark(f"{'Binary' if data[22] else 'BASIC'}: {name}, {baud} baud")
    if data[22]:
        signal.load = "MLOAD"
    bits(np.ones(1600, np.uint8), True)
    while reader:
        head = reader.take(6)
        if head[:2] != b"\x02\x2a":
            signal.note("There is something unreadable at the end of the file, which was left out.")
            break
        tail = head[2:4] == b"\xff\xff"
        block = head if tail else head + reader.take((head[3] or 256) + 1)
        bits(serial_bits(block, [1, 1, 1, 0], []), slow)
        slow = baud == 600
        if tail:
            bits(serial_bits(b"\xff", [1, 1, 1, 0], []), slow)
            break
        bits(np.ones(196, np.uint8), slow)
    bits(np.ones(150, np.uint8), slow)
    return signal, None, name


# Thomson MO5 and MO6

MO_BIT = 833e-6
MO_BLOCK = re.compile(rb"\x01*\x3c\x5a[\x00\x01\xff]", re.S)
MO_SPECIAL = re.compile(rb"\x01{7,}(\x3c\x5a|\xc3\x5a|\xc3\x3c|\x87\x4a|\x3c\x55)", re.S)
MO_EMULATOR = re.compile(rb"DCMOTO|DCMO[56]")


def is_mo5(data):
    return b"\x01\x3c\x5a\x00" in data[:64]


def read_mo5(data, options):
    signal, title, position = Signal(), "", 0
    data = MO_EMULATOR.sub(b"", data)
    if data[:2] == b"\xdc\x01":  # an emulator's marker before each block
        data = data.replace(b"\xdc\x01", b"\x01")

    def zeros(count):
        _bits(signal, np.zeros(count), MO_BIT)

    while position < len(data):
        found = MO_BLOCK.match(data, position)
        length = data[found.end()] - 1 & 0xFF if found and found.end() < len(data) else 0
        if length and found.end() + length < len(data):
            kind, leader = data[found.end() - 1], found.end() - 3 - found.start()
            end = found.end() + 1 + length
            block = data[found.end() - 3:end]
            zeros(300 if kind == 1 else 1200)
            name = file_mark(signal, kind, block[4:])
            title = title or name
            _bits(signal, all_bits(b"\x01" * max(leader, 10) + block), MO_BIT)
            if kind != 1:
                zeros(1800)
        else:  # something of the program's own
            found = MO_SPECIAL.search(data, position + 1)
            end = found.start() if found else len(data)
            signal.mark(f"Special data, {size(end - position)}")
            zeros(1200)
            _bits(signal, all_bits(data[position:end]), MO_BIT)
        position = end
    return signal, None, title


def file_mark(signal, kind, body):
    """Name the first block of a Thomson file; its data and end need no mention."""
    if kind:
        return ""
    name = f"{text(body[:8])}.{text(body[8:11])}".rstrip(".")
    signal.mark(f"File: {name}")
    if len(body) > 11 and body[11] == 2 and not signal.load:
        signal.load = 'LOADM "",,R'
    return name
