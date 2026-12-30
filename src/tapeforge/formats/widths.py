"""Computers that tell a 1 from a 0 by the length of a cycle, mostly without framing."""

import numpy as np

from ..errors import TapeError
from ..signal import HIGH, LOW, Signal, cycles
from .reader import Reader, all_bits, chain, size, text

CD = 1 / 44100  # several of these are only documented as samples of a 44.1 kHz recording
QUIET = 0


def _even(half, level=HIGH):
    return cycles(half, half, level=level)


# VTech Laser and VZ: each bit is a short cycle, then two short or one long

VZ_SHORT = 1 / 3600
VZ_TABLE = [_even(VZ_SHORT) + _even(2 * VZ_SHORT), _even(VZ_SHORT) * 3]
VZ_LEADER = b"\x80" * 255 + b"\xfe" * 5
VZ_KINDS = {0xF0: "BASIC", 0xF1: "Machine code", 0xF2: "Data"}


def is_vtech(data):
    start = len(data) - len(data.lstrip(b"\x80"))
    return start > 20 and data[start:start + 3] == b"\xfe" * 3


def is_vz(data):
    return len(data) > 24 and data[21] in VZ_KINDS and data[:4] in (b"VZF0", b"VZFO", b"  \0\0", b"VZF1")


def read_vz(data, options):
    """A program file: give it the leader, addresses and checksum of a tape."""
    name = data[4:21].split(b"\0")[0]
    start, body = data[22:24], data[24:]
    end = (int.from_bytes(start, "little") + len(body) & 0xFFFF).to_bytes(2, "little")
    total = (sum(start + end + body) & 0xFFFF).to_bytes(2, "little")
    return read_vtech(VZ_LEADER + data[21:22] + name + b"\0" + start + end + body + total + bytes(20), options)


def read_vtech(data, options):
    signal, first = Signal(), len(data) - len(data.lstrip(b"\x80"))
    while data[first] == 0xFE:
        first += 1
    end = data.find(0, first)
    if end < 0:
        raise TapeError("The tape has no end to its name; it is probably damaged.")
    name = text(data[first + 1:end])
    signal.mark(f"{VZ_KINDS.get(data[first], 'File')}: {name}")
    if len(data[:first]) < 200:
        data = VZ_LEADER + data[first:]
        end += len(VZ_LEADER) - first
    signal.symbols(all_bits(data[:end + 1]), VZ_TABLE)
    signal.silence(12 * VZ_SHORT)  # while the name is printed
    signal.symbols(all_bits(data[end + 1:]), VZ_TABLE)
    return signal, None, name


# Spectravideo

SVI_MARK = b"\x55" * 16 + b"\x7f"
SVI_KINDS = {0xD3: "BASIC", 0xD0: "Binary", 0xEA: "ASCII"}


def is_svi(data):
    return data.startswith(SVI_MARK)


def read_svi(data, options):
    signal, title = Signal(), ""
    table = [cycles(18 * CD, 19 * CD), cycles(9 * CD, 9 * CD), cycles(21 * CD, 19 * CD)]
    for block in data.split(SVI_MARK)[1:]:
        kind = SVI_KINDS.get(block[0]) if len(set(block[:10])) == 1 and len(block) >= 16 else None
        if kind:
            name = text(block[10:16])
            title = title or name
            signal.mark(f"{kind}: {name}")
        else:
            signal.mark(f"Data, {size(len(block))}")
        signal.symbols(np.tile([2, 1, 0, 1, 0, 1, 0, 1], 400), table)
        signal.symbols([2] + [1] * 7, table)
        bits = all_bits(block).reshape(-1, 8)
        signal.symbols(np.insert(bits, 0, 2, axis=1).ravel(), table)
        signal.level = HIGH
        signal.pause(0.55)
    return signal, None, title


# Orao

def is_orao(data):
    return data[:3] == b"\x68\x01\x00" and len(data) > 720


def read_orao(data, options):
    signal = Signal()
    name = text(data[3:15].split(b"\0")[0]) if is_orao(data) else ""
    signal.mark(f"File: {name}" if name else f"Data, {size(len(data))}")
    bits = all_bits(data[360:], False) if is_orao(data) else all_bits(data)
    signal.symbols(bits, [_even(9 * CD), _even(17 * CD)])
    return signal, None, name


# Samsung SPC-1000: every bit of the tape, as a character or packed

SPC = b"SPC-1000.CASfmt "


def is_spc_packed(data):
    return data.startswith(SPC[:15])


def is_spc(data):
    return len(data) > 1000 and not data.strip(b"\r\n").translate(None, b"01")


def read_spc(data, options):
    if is_spc_packed(data):
        bits = all_bits(data[16:])
    else:
        bits = np.frombuffer(data.strip(b"\r\n"), np.uint8) & 1
    signal = Signal()
    signal.mark(f"Data, {size(len(bits), 'bit')}")
    signal.symbols(bits, [_even(4 / 17000, LOW), _even(9 / 17000, LOW)])
    return signal, None, ""


# Camputers Lynx

LYNX_LEADER = bytes(555) + b"\xa5"
LYNX_EXTRA = {ord("A"): 17, ord("B"): 6, ord("M"): 10}


def _lynx_files(data):
    """Yield (name or None, file); raise ValueError where it makes no sense."""
    position = 0
    while position < len(data):
        while data[position:position + 1] == b"\xa5":
            position += 1
        name = None
        if data[position:position + 1] == b'"':
            end = data.index(b'"', position + 1)
            name, position = data[position + 1:end], end + 1
        kind = data[position]
        at = position + (3 if kind == ord("A") else 1)
        if kind not in LYNX_EXTRA or at + 2 > len(data):
            raise ValueError
        length = int.from_bytes(data[at:at + 2], "little") + LYNX_EXTRA[kind]
        yield name, data[position:position + length]
        position += length
        while data[position:position + 1] == b"\0":
            position += 1


def is_lynx(data):
    if data[:1] not in (b'"', b"\xa5"):
        return False
    try:
        return next(_lynx_files(data)) is not None
    except (ValueError, IndexError, StopIteration):
        return False


def read_lynx(data, options):
    signal, title, table = Signal(), "", [_even(CD * 22.05), _even(CD * 44.1)]
    if options.machine == "lynx128":
        table = [_even(CD * 11.025), _even(CD * 22.05)]
    try:
        for name, body in _lynx_files(data):
            if name is not None:
                title = title or text(name)
                command = "MLOAD" if body[:1] == b"M" else "LOAD"
                signal.load = signal.load or f'{command} "{text(name)}"'
                signal.mark(f"{text(name)}, {size(len(body))}")
                signal.symbols(all_bits(LYNX_LEADER + b'"' + name + b'"'), table)
            else:
                signal.mark(f"Data, {size(len(body))}")
            signal.symbols(all_bits(LYNX_LEADER + body), table)
    except (ValueError, IndexError):
        signal.note("There is something unreadable at the end of the file, which was left out.")
    return signal, None, title


# Hector and Interact: blocks of a length and as many bytes

def is_hector(data):
    return len(data) > 5 and chain(data, 1, lambda head: head[0] or 256)


def read_hector(data, options):
    signal = Signal()
    table = [_even(13 * CD), _even(25 * CD), _even(38 * CD)]
    if options.suffix == ".for":  # Forth screens, always 822 bytes
        for start in range(0, len(data), 822):
            signal.mark(f"Screen {start // 822 + 1}")
            signal.symbols([2] * 768, table)
            signal.symbols(all_bits(data[start:start + 822], False), table)
    else:
        signal.mark(f"Data, {size(len(data))}")
        signal.symbols([2] * 764, table)
        position, last = 0, None
        while position < len(data):
            signal.symbols([2] * (150 if last == 0xFE else 4), table)
            end = position + 1 + (data[position] or 256)
            # A block that ends in FE starts a program, which needs time.
            last = data[position - 1] if position > 1 else None
            signal.symbols(all_bits(data[position:end], False), table)
            position = end
    signal.symbols([0] * 8, table)
    return signal, None, ""


# Primo

def _primo_file(header):
    return int.from_bytes(header[1:3], "little") - 3


def is_primo(data):
    return data[:1] == b"\xff" and data[3:4] == b"\x55" and chain(data, 3, _primo_file)


def read_primo(data, options):
    reader, signal, title = Reader(data), Signal(), ""
    table = [_even(936e-6), _even(312e-6)]
    while reader:
        whole = Reader(reader.take(max(_primo_file(reader.take(3)), 0)))
        signal.silence(0.5)
        signal.symbols(all_bits(b"\xaa" * 512), table)
        while whole:
            _, length = whole.unpack("BH")
            block = whole.take(length)
            if block[:1] in (b"\x83", b"\x87") and len(block) > 4:
                name = text(block[3:3 + block[2]])
                title = title or name
                signal.mark(f"File: {name}")
            signal.symbols(all_bits(b"\xff" * 96 + b"\xd3" * 3 + block), table)
        signal.symbols([1] * 8, table)
    return signal, None, title


# Galaksija: a cycle for a 0, two in the same time for a 1

def _gtp_size(header):
    return int.from_bytes(header[1:3], "little")


def is_galaksija(data):
    return data[:1] in (b"\0", b"\x01", b"\x10") and chain(data, 5, _gtp_size)


def read_galaksija(data, options):
    reader, signal, title = Reader(data), Signal(), ""
    half = [(30 * CD, LOW), (30 * CD, HIGH)]
    zero, one = half + [(90 * CD, QUIET)], (half + [(15 * CD, QUIET)]) * 2
    zero_last, one_last = zero[:2] + [(315 * CD, QUIET)], one[:-1] + [(240 * CD, QUIET)]
    while reader:
        kind, length, _ = reader.unpack("BHH")
        body = reader.take(length)
        if kind == 0x10:
            title = title or text(body.rstrip(b"\0"))
            continue
        if kind == 1:
            signal.note("A block for a turbo loader is recorded at the normal speed.")
        signal.mark(f"Program, {size(length)}")
        signal.silence(2.3)
        bits = all_bits(bytes(100) + body, False)
        bits[7::8] += 2  # there is a pause after the last bit of a byte
        signal.symbols(bits, [zero, one, zero_last, one_last])
    return signal, None, title


# KC 85: a separator cycle after each byte, in blocks of 128

KC_AF, KC_85 = b"\xc3KC-TAPE by AF", b"KC85"


def is_kc_tap(data):
    return data.startswith((KC_AF, KC_85))


def is_kcm(data):
    """Blocks with their own numbers and checksums."""
    return len(data) >= 130 and data[0] == 1 and sum(data[1:129]) & 0xFF == data[129]


def is_kcc(data):
    return len(data) > 128 and data[16:17] and 2 <= data[16] <= 10


def _kc_blocks(data, options):
    """Yield (number, 128 bytes) for any of the layouts in use."""
    if is_kc_tap(data) or is_kcm(data):
        step = 129 if data.startswith(KC_AF) else 130
        position = 0
        while position + 129 <= len(data):
            if data[position:].startswith((KC_AF, KC_85)):
                position += 16
            yield data[position], data[position + 1:position + 129].ljust(128, b"\0")
            position += step
        return
    if options.suffix == ".sss":  # BASIC without its first eleven bytes
        data = b"\xd3" * 3 + options.name[:8].upper().encode("ascii", "replace").ljust(8) + data
    for start in range(0, len(data), 128):
        last = start + 128 >= len(data)
        yield 0xFF if last else start // 128 + 1 & 0xFF, data[start:start + 128].ljust(128, b"\0")


def read_kc(data, options):
    signal, title, first = Signal(), "", True
    table = [_even(1 / 4800), _even(1 / 2400), _even(1 / 1200)]
    for number, block in _kc_blocks(data, options):
        if first:
            name = text(block[:11].lstrip(b"\xd3\xd4\xd5\xd7"))
            title = title or name
            signal.mark(f"File: {name}")
            signal.silence(1)
            signal.symbols([1] * 8000, table)
        signal.symbols([1] * 200 + [2], table)
        bits = all_bits(bytes([number]) + block + bytes([sum(block) & 0xFF]), False).reshape(-1, 8)
        signal.symbols(np.insert(bits, 8, 2, axis=1).ravel(), table)
        first = number == 0xFF
        if first:
            signal.symbols([2], table)
    return signal, None, title


# Philips VG 5000

def is_vg5000(data):
    return len(data) > 32 and data[:3] == b"\xd3" * 3 and data[32] == 0xD6


def read_vg5000(data, options):
    reader, signal, title = Reader(data), Signal(), ""
    short, long = _even(5 * CD), _even(10 * CD)
    table = [long, short * 2, short * 4 + long, short]
    while reader:
        kind = data[reader.position]
        if kind == 0xD3:
            block, leader = reader.take(32), 30000
            name = text(block[10:16] if len(set(block[:10])) == 1 else block[3:16])
            title = title or name
            signal.mark(f"File: {name}")
            signal.silence(1)
        elif kind == 0xD6 and reader.position:
            length = int.from_bytes(data[reader.position - 4:reader.position - 2], "little") + 20
            if reader.position + length > len(data):
                signal.note("The last block is cut short.")
                length = len(data) - reader.position
            block, leader = reader.take(length), 7200
            signal.mark(f"Data, {size(length)}")
            signal.silence(0.23)
        else:
            reader.take(1)  # some files are longer than their header says
            continue
        signal.symbols([3] * leader + [2], table)
        signal.symbols(np.insert(all_bits(block, False).reshape(-1, 8), 8, 2, axis=1).ravel(), table)
    return signal, None, title


# Videoton TVC: a program file, given the sectors it has on tape

TVC_FILE, TVC_PROGRAM = 0x11, 0x01


def is_tvc(data):
    return len(data) > 0x90 and data[0] == TVC_FILE and data[0x80] == 0 and data[0x81] in (0, 1)


def _tvc_crc(data):
    crc = 0
    for bit in all_bits(data, False).tolist():
        carry = bit ^ crc >> 15
        crc = (crc ^ 0x0810 if carry else crc) << 1 & 0xFFFF | carry
    return crc.to_bytes(2, "little")


def read_tvc(data, options):
    length = int.from_bytes(data[0x82:0x84], "little")
    body = data[0x90:0x90 + length]
    signal = Signal()
    if len(body) < length:
        signal.note("The program is shorter than its header says.")
        length = len(body)
    table = [_even(1 / (2 * hertz)) for hertz in (1812, 2577, 2128, 1359)]

    def section(sectors, leader):
        signal.symbols([2] * leader + [3], table)
        for sector in sectors:
            signal.symbols(all_bits(sector + _tvc_crc(sector), False), table)
        signal.symbols([2] * 5, table)
        signal.silence(1)

    head = bytes([0, 0x6A, 0xFF, TVC_FILE, 0, 1, 0, 0x12, 1]) + b" " + bytes([0, data[0x81]])
    head += length.to_bytes(2, "little") + data[0x84:0x85] + bytes(12)
    signal.mark("Header")
    section([head], 10240)
    signal.mark(f"Program, {size(length)}")
    parts = [body[at:at + 256] for at in range(0, length, 256)] or [b""]
    sectors = [bytes([number, len(part) & 0xFF]) + part + (b"\xff" if number == len(parts) else b"\0")
               for number, part in enumerate(parts, 1)]
    sectors[0] = bytes([0, 0x6A, 0, TVC_FILE, 0, len(parts)]) + sectors[0]
    section(sectors, 5120)
    return signal, None, ""


# Atari 2600 Supercharger: loads of 8K, each with a header at the end

SUPERCHARGER = 8448


def is_supercharger(data):
    return len(data) % SUPERCHARGER == 0 and len(data) > 0 and all(
        1 <= data[at + 0x2003] <= 24 for at in range(0, len(data), SUPERCHARGER))


def read_supercharger(data, options):
    signal, table = Signal(), [_even(5 * CD), _even(7.5 * CD)]
    tone = [0, 1] * 2755 + [0, 0]
    for at in range(0, len(data), SUPERCHARGER):
        load = data[at:at + SUPERCHARGER]
        signal.mark(f"Load {at // SUPERCHARGER + 1}, {size(load[0x2003], 'page')}")
        out = load[0x2000:0x2008]
        for page in range(load[0x2003]):
            out += load[0x2010 + page:0x2011 + page] + load[0x2040 + page:0x2041 + page]
            out += load[page * 256:page * 256 + 256]
        signal.silence(1)
        signal.symbols(tone, table)
        signal.symbols(all_bits(out), table)
        signal.symbols(tone, table)
    return signal, None, ""
