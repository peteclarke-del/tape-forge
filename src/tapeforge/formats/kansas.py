"""Computers that record bytes as whole cycles, in the Kansas City manner.

A 1 is a number of short cycles and a 0 a smaller number of long ones, with
start and stop bits round each byte.
"""

import numpy as np

from ..errors import TapeError
from ..signal import HIGH, LOW, Signal
from .reader import Reader, all_bits, bit_pulses, chain, serial_bits, size, text


class Tones:
    def __init__(self, signal, zero, one, zeros, ones, stop=2, level=HIGH, **frame):
        """Frequencies of a 0 and a 1 in Hz, and how many cycles make each bit."""
        self.signal, self.level, self.frame = signal, level, dict(frame, stop=[1] * stop)
        self.zero, self.one, self.zeros, self.ones = 1 / (2 * zero), 1 / (2 * one), zeros, ones

    def bits(self, bits):
        self.signal.level = self.level
        self.signal.pulses(bit_pulses(bits, self.zero, self.one, 2 * self.zeros, 2 * self.ones))

    def carrier(self, seconds):
        self.signal.level = self.level
        self.signal.tone(self.one, 2 * round(seconds / (2 * self.one)))

    def bytes(self, data):
        self.bits(serial_bits(data, [0], **self.frame))


# Acorn Atom: files with a 22-byte header each, as its emulators store them.

def _atom_size(header):
    return int.from_bytes(header[20:22], "little")


def is_atom(data):
    return chain(data, 22, _atom_size) and 32 < data[0] < 127 and _atom_size(data)


def read_atom(data, options):
    reader, signal, title = Reader(data), Signal(), ""
    out = Tones(signal, 1200, 2400, 4, 8, stop=1)
    while reader:
        name = text(reader.take(16).split(b"\0")[0])[:13]
        load, start, length = reader.unpack("HHH")
        body = reader.take(length)
        title = title or name
        signal.mark(f"{name}, {size(length)}")
        last = (length - 1) // 256
        for block in range(last + 1):
            part = body[block * 256:(block + 1) * 256]
            flags = 0x40 | (block < last) << 7 | (block > 0) << 5
            head = b"****" + name.encode() + b"\r" + bytes([flags]) + block.to_bytes(2, "big") + bytes([len(part) - 1])
            head += start.to_bytes(2, "big") + (load + block * 256 & 0xFFFF).to_bytes(2, "big")
            out.carrier(4 if block == 0 else 2)
            out.bytes(head)
            out.carrier(0.5)
            out.bytes(part + bytes([sum(head + part) & 0xFF]))
        signal.pause(2)
    return signal, None, title


# Mattel Aquarius

def is_aquarius(data):
    return data.startswith(bytes([0xFF] * 12 + [0]))


def read_aquarius(data, options):
    signal = Signal()
    name = text(data[13:19].replace(b"\0", b" ")) if data[13:19] != b"######" else ""
    signal.mark(f"Array, {size(len(data))}" if not name else f"BASIC: {name}")
    Tones(signal, 900, 1800, 2, 2, msb_first=True).bytes(data)
    return signal, None, name


# NEC, Canon and Sanyo: plain bytes, headed by ten copies of one byte and a name.

NAMED = 16  # bytes in that header


def is_d3(data):
    return data.startswith(b"\xd3" * 10)


def _named(signal, out, data, leader, gap, tail=0.5):
    """A header on its own, time for the computer to act on it, then the rest."""
    name = text(data[10:16].replace(b"\0", b" "))
    signal.mark(f"BASIC: {name}")
    out.carrier(leader)
    out.bytes(data[:NAMED])
    out.carrier(gap)
    signal.mark(f"Data, {size(len(data) - NAMED)}")
    out.bytes(data[NAMED:])
    out.carrier(tail)
    return name


def _nec_tones(signal, baud, stop):
    return Tones(signal, 1200, 2400, 1200 // baud, 2400 // baud, stop=stop)


def read_pc6001(data, options):
    signal = Signal()
    out = _nec_tones(signal, options.baud, 3)
    if is_d3(data):
        return signal, None, _named(signal, out, data, 3, 0.5)
    signal.mark(f"Data, {size(len(data))}")
    out.carrier(3)
    out.bytes(data)
    out.carrier(0.5)
    return signal, None, ""


def is_cmt(data):
    return is_d3(data) or data[:1] == b":" and len(data) > 4 and not sum(data[1:4]) & 0xFF


def read_cmt(data, options):
    signal, title = Signal(), ""
    default = 600 if options.machine == "pc8001" else 1200
    out = _nec_tones(signal, options.baud or default, 2)
    if is_d3(data):
        title = _named(signal, out, data, 3, 0.5)
    else:
        signal.mark(f"Machine code, {size(len(data))}")
        out.carrier(3)
        out.bytes(data)
        out.carrier(0.5)
        signal.load = 'MON, then R on a PC-8801 or L on a PC-8001'
    return signal, None if options.machine else "pc8801", title


T88 = b"PC-8801 Tape Image(T88)\0"
TICK = 1 / 4800


def is_t88(data):
    return data.startswith(T88)


def read_t88(data, options):
    reader, signal, title, bauds = Reader(data, len(T88)), Signal(), "", set()
    while reader:
        kind, length = reader.unpack("HH")
        field = Reader(reader.take(length))
        if kind == 0:
            break
        if kind == 0x0100:
            signal.pause(field.unpack("II")[1] * TICK)
        elif kind in (0x0102, 0x0103):
            tone = 1200 if kind == 0x0102 else 2400
            signal.level = HIGH
            signal.tone(1 / (2 * tone), 2 * round(field.unpack("II")[1] * TICK * tone))
        elif kind == 0x0101:
            _, _, count, mode = field.unpack("IIHH")
            body = field.take(count)
            bauds.add(1200 if mode & 0x100 else 600)
            parity = {1: "O", 3: "E"}.get(mode >> 4 & 3, "N")
            out = Tones(signal, 1200, 2400, 1 if mode & 0x100 else 2, 2 if mode & 0x100 else 4,
                        stop=1 if mode >> 6 & 3 == 1 else 2, data_bits=5 + (mode >> 2 & 3), parity=parity)
            if is_d3(body):
                name = text(body[10:16].replace(b"\0", b" "))
                title = title or name
                signal.mark(f"BASIC: {name}")
            else:
                signal.mark(f"Data, {size(count)}")
            out.bytes(body)
    return signal, "pc8801" if not options.machine else None, title


def read_x07(data, options):
    signal = Signal()
    if not is_d3(data):
        data = b"\xd3" * 10 + options.name[:6].upper().encode("ascii", "replace").ljust(6) + data.lstrip(b"\0")
    return signal, None, _named(signal, Tones(signal, 1200, 2400, 1, 2, stop=3), data, 4, 0.25)


def is_phc25(data):
    return data.startswith(b"\xa5" * 10)


def read_phc25(data, options):
    if data.endswith(b"\xff"):
        data = data[:-1]  # marks the end of the file, and is not on the tape
    signal = Signal()
    return signal, None, _named(signal, Tones(signal, 1200, 2400, 1, 2, stop=4), data, 4.9, 0.68)


# Heathkit H8: 300 baud, from a leader of its own to the end

def read_h8(data, options):
    signal = Signal()
    signal.mark(f"Data, {size(len(data))}")
    out = Tones(signal, 1200, 2400, 4, 8, stop=1)
    out.carrier(5)
    out.bytes(data)
    out.carrier(0.5)
    return signal, None, ""


# MicroBee: headers at 300 baud, each with the speed of what follows

def is_microbee(data):
    return data.startswith((b"TAP_DGOS_BEE", b"MBEE"))


def read_microbee(data, options):
    signal, title = Signal(), ""
    slow, fast = (Tones(signal, 1200, 2400, *each, level=LOW) for each in ((4, 8), (1, 2)))
    position = data.index(b"\0")
    while position < len(data):
        leader = position
        while position < len(data) and data[position] == 0:
            position += 1
        if position == len(data):
            break
        if data[position] != 1 or position + 18 > len(data):
            signal.note("There is something unreadable at the end of the file, which was left out.")
            break
        name = text(data[position + 1:position + 7])
        length = int.from_bytes(data[position + 8:position + 10], "little")
        title = title or name
        signal.mark(f"{name}, {size(length)}")
        if leader:
            signal.pause(1)
        slow.bytes(data[leader:position + 18])
        out = fast if data[position + 15] else slow
        end = position + 18 + length + (length + 255) // 256
        if end > len(data):
            signal.note("The last program is cut short.")
        out.bytes(data[position + 18:end])
        position = end
    return signal, None, title


# Sega SC-3000: a text file of the bits themselves

def is_sega(data):
    return len(data) > 100 and not data[:100_000].translate(None, b"01 \r\n") and b"1" in data


def read_sega(data, options):
    signal = Signal()
    zero, one = 1 / 2400, 1 / 4800
    values = np.frombuffer(data.translate(None, b"\r\n"), np.uint8)
    quiet = [(1 / 1200, 0)]
    signal.mark(f"Data, {size(len(values), 'bit')}")
    signal.symbols(np.where(values == 32, 2, values & 1),
                   [[(zero, HIGH), (zero, LOW)], [(one, HIGH), (one, LOW)] * 2, quiet])
    return signal, None, ""


# Sord M5

SORD = b"SORDM5"


def is_sord(data):
    return data.startswith(SORD)


def read_sord(data, options):
    reader, signal, title = Reader(data, 16), Signal(), ""
    out = Tones(signal, 1575, 3150, 1, 1)
    while reader:
        kind, length = reader.take(2)
        if kind not in b"HDEF":
            raise TapeError("The Sord M5 tape has a block of an unknown kind; it is probably damaged.")
        body = reader.take((length or 256) + 1)
        if kind == ord("H"):
            name = text(body[1:10])
            title = title or name
            signal.mark(f"File: {name}")
            signal.pause(1)
        seconds = {"H": 2.4, "D": 0.15}.get(chr(kind), 0.8)
        out.carrier(seconds)
        framed = serial_bits(bytes([kind, length]) + body, [1, 0], [])
        out.bits(np.append(framed, 1))
    return signal, None, title


# Lviv PC-01

def is_lviv(data):
    return data.startswith(b"LVOV/2.0/") and len(data) > 16


def read_lviv(data, options):
    signal = Signal()
    out = Tones(signal, 44100 / 60, 44100 / 30, 1, 2)
    name = text(data[10:16])
    signal.mark(f"File: {name}")
    out.carrier(7)
    out.bytes(data[9:10] * 10 + data[10:16])
    signal.pause(1.57)
    signal.mark(f"Data, {size(len(data) - 16)}")
    out.carrier(1.77)
    out.bytes(data[16:])
    out.carrier(0.1)
    return signal, None, name


# APF Imagination Machine: the screen and the program, 7.5K in all

APF_SIZE = 0x1E00


def is_apf(data):
    return len(data) == APF_SIZE or data.startswith(b"\xff" * 16) and 0xFE in data[:-APF_SIZE]


def read_apf(data, options):
    if len(data) != APF_SIZE:
        start = data.index(0xFE) + 1
        data = data[start:start + APF_SIZE]
    signal = Signal()
    signal.mark(f"Program, {size(len(data))}")
    out = Tones(signal, 2000, 1000, 1, 1)
    out.carrier(11)
    out.bits([0])
    out.bits(all_bits(data + bytes([sum(data) & 0xFF])))
    return signal, None, ""


# KIM-1: each bit is a high tone, a tone that tells which, and a low one

def is_kim(data):
    return data.startswith(b"KIM1") and len(data) > 9


def read_kim(data, options):
    address, length, name = Reader(data, 4).unpack("HHB")
    body = data[9:9 + length]
    if len(body) < length:
        raise TapeError("The KIM-1 file is truncated.")
    total = sum(data[4:6]) + sum(body)
    digits = (bytes([name]) + address.to_bytes(2, "little") + body).hex().upper()
    out = b"\x16" * 100 + b"*" + digits.encode() + b"/"
    out += total.to_bytes(4, "little")[:2].hex().upper().encode() + b"\4\4"
    signal = Signal()
    signal.mark(f"Program {name:02X}, {size(length)}")
    bits = np.stack([np.zeros(len(out) * 8, np.uint8), all_bits(out, False), np.ones(len(out) * 8, np.uint8)], 1)
    signal.level = HIGH
    signal.pulses(bit_pulses(bits.ravel(), 6 / 44100, 9 / 44100, 18, 12))
    return signal, None, f"Program {name:02X}"
