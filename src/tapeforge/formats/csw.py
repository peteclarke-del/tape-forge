"""CSW: run lengths of a square wave at a fixed sample rate."""

import zlib

from ..errors import TapeError
from ..signal import HIGH, LOW, Signal
from .reader import Reader, run_lengths

MAGIC = b"Compressed Square Wave\x1a"
MAX_SIZE = 64 << 20


def matches(data):
    return data.startswith(MAGIC)


def decode(data, compression, rate):
    """Run-length data to pulse durations in seconds."""
    if not rate:
        raise TapeError("The CSW data has a sample rate of zero.")
    if compression == 2:
        inflater = zlib.decompressobj()
        try:
            data = inflater.decompress(data, MAX_SIZE)
        except zlib.error as error:
            raise TapeError("The compressed CSW data is damaged.") from error
        if inflater.unconsumed_tail:
            raise TapeError("The CSW data unpacks to more than 64 MB, which cannot be right.")
    elif compression != 1:
        raise TapeError("The CSW data uses an unknown compression type.")
    return run_lengths(data, 4) / rate


def read(data, options):
    reader = Reader(data, len(MAGIC))
    major, _ = reader.unpack("BB")
    if major == 1:
        rate, compression, flags = reader.unpack("HBB")
        reader.take(3)
    elif major == 2:
        rate, _, compression, flags, extra = reader.unpack("IIBBB")
        reader.take(16 + extra)
    else:
        raise TapeError(f"CSW version {major} is not supported.")
    signal = Signal()
    signal.level = HIGH if flags & 1 else LOW
    signal.mark("Recording")
    signal.pulses(decode(reader.rest(), compression, rate))
    return signal, None, ""
