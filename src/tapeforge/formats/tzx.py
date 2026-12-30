"""TZX, and its relatives CDT (Amstrad CPC) and TSX (MSX)."""

import numpy as np

from ..errors import TapeError
from ..signal import HIGH, LOW, Signal
from . import csw
from .reader import Reader, bit_pulses, serial_bits, text
from .zxtap import T, data_pulses, label, rom_block

MAGIC = b"ZXTape!\x1a"
MAX_STEPS = 200_000

# Bytes in each block body: a fixed count, or (offset, size, extra) for a length
# field and the size of what surrounds the counted data.
SIZES = {
    0x10: (2, 2, 4), 0x11: (15, 3, 18), 0x12: 4, 0x14: (7, 3, 10), 0x15: (5, 3, 8),
    0x18: (0, 4, 4), 0x19: (0, 4, 4), 0x20: 2, 0x21: (0, 1, 1), 0x22: 0, 0x23: 2,
    0x24: 2, 0x25: 0, 0x27: 0, 0x28: (0, 2, 2), 0x2A: 4, 0x2B: 5, 0x30: (0, 1, 1),
    0x31: (1, 1, 2), 0x32: (0, 2, 2), 0x34: 8, 0x35: (16, 4, 20), 0x40: (1, 3, 4),
    0x5A: 9,
}
COUNTED = {0x13: (1, 2), 0x26: (2, 2), 0x33: (1, 3)}  # count size, item size
SOUNDS = {0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x18, 0x19, 0x4B}
COMPUTERS = {0x15: "cpc", 0x16: "cpc", 0x17: "cpc", 0x18: "cpc", 0x19: "cpc",
             0x0D: "zx81", 0x1A: "ace"}
OTHER = {0x1C: "Commodore 64", 0x1D: "Commodore 128"}


def matches(data):
    return data.startswith(MAGIC)


def split(data):
    """List the blocks as (id, body), and say whether the last one is all there."""
    reader = Reader(data, len(MAGIC) + 2)
    blocks = []
    while reader:
        kind = reader.number(1)
        try:
            blocks.append((kind, reader.take(body_size(kind, Reader(data, reader.position)))))
        except TapeError:
            if not blocks:
                raise
            return blocks, False  # some files have stray bytes at the end
    return blocks, True


def body_size(kind, field):
    if kind in COUNTED:
        count_size, item = COUNTED[kind]
        return count_size + field.number(count_size) * item
    # Any block added since version 1.10 starts with a four-byte length.
    size = SIZES.get(kind, (0, 4, 4))
    if isinstance(size, tuple):
        offset, width, extra = size
        field.take(offset)
        return field.number(width) + extra
    return size


def signed(value):
    return value - 0x10000 if value & 0x8000 else value


def read(data, options):
    blocks, whole = split(data)
    tape = _Player(options)
    if not whole:
        tape.signal.note("The last block is incomplete and is left out: stray bytes, or a truncated file.")
    tape.play(blocks)
    return tape.signal, tape.machine, tape.title


class _Player:
    def __init__(self, options):
        self.signal = Signal()
        self.options = options
        self.machine = "msx" if options.suffix == ".tsx" else "cpc" if options.suffix == ".cdt" else None
        self.title = ""
        self.stopped = None

    def play(self, blocks):
        index = steps = 0
        loop = None  # (first block, passes left)
        calls, back = [], 0
        while 0 <= index < len(blocks):
            steps += 1
            if steps > MAX_STEPS:
                raise TapeError("The TZX file jumps around for ever; it is probably damaged.")
            kind, body = blocks[index]
            field = Reader(body)
            if kind == 0x23:
                jump = signed(field.number(2))
                if not jump:
                    raise TapeError("The TZX file has a block that jumps to itself.")
                index += jump
                continue
            if kind == 0x24:
                loop = (index + 1, field.number(2))
            elif kind == 0x25 and loop:
                start, left = loop
                if left > 1:
                    loop = (start, left - 1)
                    index = start
                    continue
                loop = None
            elif kind == 0x26:
                calls = [index + signed(field.number(2)) for _ in range(field.number(2))]
                back = index + 1
                if calls:
                    index = calls.pop(0)
                    continue
            elif kind == 0x27 and back:
                index = calls.pop(0) if calls else back
                if index == back:
                    back = 0
                continue
            else:
                self.block(kind, field)
            index += 1

    def block(self, kind, field):
        handler = getattr(self, f"block_{kind:02x}", None)
        if handler:
            if self.stopped and kind in SOUNDS:
                self.stop()
            handler(field)
        elif kind == 0x28:
            self.signal.note("The tape offers a choice of parts; all of them are recorded in order.")
        elif kind in (0x16, 0x17):
            raise TapeError("The TZX file holds Commodore 64 blocks, which are obsolete. Use a TAP file.")
        elif kind not in SIZES:
            self.signal.note(f"Skipped unknown block &{kind:02X}.")

    def name(self, data):
        name = label(data)
        if self.machine in (None, "spectrum"):
            if not self.title and ": " in name:
                self.title = name.split(": ", 1)[1]
            return name
        if self.machine == "cpc" and len(data) >= 29 and data[0] == 0x2C:
            filename = text(data[1:17])
            self.title = self.title or filename
            return f"Header: {filename or 'unnamed'} block {data[17]}"
        return f"Data, {len(data)} bytes"

    def block_10(self, field):
        pause, length = field.unpack("HH")
        data = field.take(length)
        self.signal.mark(self.name(data))
        rom_block(self.signal, data, pause / 1000)

    def block_11(self, field):
        pilot, sync1, sync2, zero, one, tone, used, pause = field.unpack("HHHHHHBH")
        data = field.take(field.number(3))
        self.signal.mark(self.name(data))
        self.signal.tone(pilot * T, tone)
        self.signal.pulses(np.array([sync1, sync2]) * T)
        self.signal.pulses(data_pulses(data, zero, one, used or 8))
        self.signal.pause(pause / 1000)

    def block_12(self, field):
        length, count = field.unpack("HH")
        self.signal.tone(length * T, count)

    def block_13(self, field):
        count = field.number(1)
        self.signal.pulses(np.array(field.unpack(f"{count}H")) * T)

    def block_14(self, field):
        zero, one, used, pause = field.unpack("HHBH")
        data = field.take(field.number(3))
        self.signal.mark(f"Data, {len(data)} bytes")
        self.signal.pulses(data_pulses(data, zero, one, used or 8))
        self.signal.pause(pause / 1000)

    def block_15(self, field):
        step, pause, used = field.unpack("HHB")
        data = field.take(field.number(3))
        self.signal.mark("Direct recording")
        bits = np.unpackbits(np.frombuffer(data, np.uint8))
        bits = bits[:max(len(bits) - 8 + (used or 8), 0)]
        self.signal.add(np.full(len(bits), step * T), np.where(bits, HIGH, LOW))
        if len(bits):
            self.signal.level = HIGH if bits[-1] else LOW
        self.after_recording(pause)

    def block_18(self, field):
        field.take(4)
        pause, = field.unpack("H")
        rate = field.number(3)
        compression, _ = field.unpack("BI")
        self.signal.mark("CSW recording")
        self.signal.pulses(csw.decode(field.rest(), compression, rate))
        self.signal.level = -self.signal.level
        self.after_recording(pause)

    def after_recording(self, pause):
        """Recordings leave the level where it was, so the pause makes the edge."""
        if pause:
            self.signal.level = -self.signal.level
            self.signal.pause(pause / 1000)

    def block_19(self, field):
        _, pause, pilots, pilot_max, pilot_kinds, count, data_max, data_kinds = field.unpack("IHIBBIBB")
        self.signal.mark("Generalised data")
        if pilots:
            flags, table = self.symbols(field, pilot_kinds or 256, pilot_max)
            runs = np.frombuffer(field.take(3 * pilots), dtype=[("s", "u1"), ("n", "<u2")])
            self.play_symbols(flags, table, np.repeat(runs["s"], runs["n"]))
        if count:
            kinds = data_kinds or 256
            flags, table = self.symbols(field, kinds, data_max)
            if table.shape == (2, 18) and round(table[0, 0] / T) == 530:  # how a ZX81 bit starts
                self.machine = self.machine or "zx81"
            width = max((kinds - 1).bit_length(), 1)
            bits = np.unpackbits(np.frombuffer(field.take((width * count + 7) // 8), np.uint8))
            bits = bits[:width * count].reshape(count, width)
            self.play_symbols(flags, table, bits @ (1 << np.arange(width)[::-1]))
        self.signal.pause(pause / 1000)

    @staticmethod
    def symbols(field, kinds, longest):
        rows = [field.unpack(f"B{longest}H") for _ in range(kinds)]
        table = np.array([row[1:] for row in rows], dtype=np.float64).reshape(kinds, longest)
        # A zero ends the symbol, whatever follows it.
        table[np.cumsum(table == 0, axis=1) > 0] = 0
        return np.array([row[0] & 3 for row in rows]), table * T

    def play_symbols(self, flags, table, sequence):
        if len(sequence) and sequence.max() >= len(table):
            raise TapeError("The TZX file uses a symbol it does not define.")
        used = table > 0
        if not flags.any():
            self.signal.pulses(table[sequence][used[sequence]])
            return
        counts = used.sum(axis=1)
        for symbol in sequence:
            flag = flags[symbol]
            if flag == 1:
                self.signal.level = -self.signal.level
            elif flag:
                self.signal.level = HIGH if flag == 3 else LOW
            self.signal.pulses(table[symbol, :counts[symbol]])

    def block_20(self, field):
        pause = field.number(2)
        if pause:
            self.signal.pause(pause / 1000)
        else:
            self.stopped = "Stop the tape"

    def block_2a(self, field):
        self.stopped = "Stop the tape (48K only)"

    def stop(self):
        """Leave a gap for a stop, once it is known that more follows it."""
        self.signal.mark(self.stopped)
        self.stopped = None
        self.signal.note(f"The tape should be stopped by hand where marked; "
                         f"a {self.options.stop_gap:g} second gap is left there.")
        self.signal.pause(self.options.stop_gap)

    def block_2b(self, field):
        self.signal.level = HIGH if field.unpack("IB")[1] else LOW

    def block_32(self, field):
        _, count = field.unpack("HB")
        for _ in range(count):
            kind, length = field.unpack("BB")
            value = text(field.take(length))
            if kind == 0:
                self.title = value

    def block_33(self, field):
        for _ in range(field.number(1)):
            kind, computer, runs = field.unpack("BBB")
            if kind == 0 and runs != 3:
                if computer in COMPUTERS:
                    self.machine = COMPUTERS[computer]
                elif computer in OTHER:
                    self.signal.note(f"The tape says it is for the {OTHER[computer]}.")

    def block_4b(self, field):
        """Kansas City Standard data, as MSX uses."""
        self.machine = "msx"
        length, pause, pilot, pulses, zero, one, bit_shape, byte_shape = field.unpack("IHHHHHBB")
        data = field.rest()
        if byte_shape & 2:
            raise TapeError("The TSX file has a data block in an unknown byte format.")
        kind = {0xEA: "ASCII", 0xD0: "Binary", 0xD3: "BASIC"}.get(data[0]) if len(data) == 16 else None
        if kind:
            name = text(data[10:16])
            self.title = self.title or name
        self.signal.mark(f"{kind}: {name}" if kind else f"Data, {len(data)} bytes")
        start = [byte_shape >> 5 & 1] * (byte_shape >> 6)
        stop = [byte_shape >> 2 & 1] * (byte_shape >> 3 & 3)
        self.signal.tone(pilot * T, pulses)
        bits = serial_bits(data, start, stop, msb_first=bool(byte_shape & 1))
        self.signal.pulses(bit_pulses(bits, zero * T, one * T, bit_shape >> 4 or 16, bit_shape & 15 or 16))
        self.signal.pause(pause / 1000)
