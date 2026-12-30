"""A cassette deck and the computers that listen to it.

These decoders share no code with the package. They work from the audio alone,
timing zero crossings as the real loaders do.
"""

import numpy as np


def cassette(pcm, rate, seed=1, wow=0.004, noise=0.02, low=80, high=9000):
    """Record and replay: lost bass and treble, speed wobble and hiss."""
    signal = pcm.astype(float) / 32768
    size = 1 << int(np.ceil(np.log2(len(signal))))
    hertz = np.fft.rfftfreq(size, 1 / rate)
    s = 1j * hertz
    response = (s / (s + low)) / (1 + s / high)
    signal = np.fft.irfft(np.fft.rfft(signal, size) * response, size)[:len(signal)]
    time = np.arange(len(signal)) / rate
    wobble = wow * np.sin(2 * np.pi * 0.8 * time) / (2 * np.pi * 0.8)
    signal = np.interp(time + wobble, time, signal)
    return signal + np.random.default_rng(seed).normal(0, noise, len(signal))


def edges(signal, rate, threshold=0.1):
    """Times and directions of the crossings, ignoring anything near silence."""
    signal = np.asarray(signal, dtype=float)
    if np.abs(signal).max() > 2:
        signal = signal / 32768
    loud = np.flatnonzero(np.abs(signal) > threshold)
    up = signal[loud] > 0
    change = np.flatnonzero(up[1:] != up[:-1])
    before, after = loud[change], loud[change + 1]
    a, b = signal[before], signal[after]
    return (before + a / (a - b) * (after - before) + 0.5) / rate, up[change + 1]


def spectrum(signal, rate):
    """Blocks as the ROM's LD-BYTES finds them, by the time between edges."""
    widths = np.diff(edges(signal, rate)[0]) * 3_500_000
    blocks, i = [], 0
    while i < len(widths) - 2:
        run = i
        while run < len(widths) and 1800 < widths[run] < 2600:
            run += 1
        if run - i < 256:
            i = run + 1
            continue
        # The two sync pulses, then two pulses for each bit.
        i = run + 2 if widths[run] < 1100 else run + 1
        bits = []
        while i + 1 < len(widths) and widths[i] + widths[i + 1] < 5000:
            bits.append(widths[i] + widths[i + 1] > 2565)
            i += 2
        blocks.append(np.packbits(bits[:len(bits) // 8 * 8]).tobytes())
    return blocks


def serial(signal, rate, stops=1, baud=1200):
    """Kansas City bytes, as Acorn (one stop bit) and MSX (two) use them."""
    widths = np.diff(edges(signal, rate)[0]) * 4 * baud  # short pulse 1, long 2
    blocks, data, i, carrier = [], bytearray(), 0, 0
    while i < len(widths):
        if widths[i] < 1.5:
            carrier += 1
            i += 1
            continue
        if widths[i] > 3:
            carrier = 0
            i += 1
            continue
        if carrier > 4 * stops + 8 and data:
            blocks.append(bytes(data))
            data = bytearray()
        byte, at = 0, i + 2
        for bit in range(8):
            if at < len(widths) and widths[at] < 1.5:
                byte |= 1 << bit
                at += 4
            else:
                at += 2
        data.append(byte)
        carrier, i = 0, at
    return blocks + [bytes(data)] if data else blocks


def atom(signal, rate):
    """Acorn Atom bytes at 300 baud: four slow cycles for a 0, eight quick ones for a 1."""
    quick = np.diff(edges(signal, rate)[0]) * 4800 < 1.5
    blocks, data, i, carrier = [], bytearray(), 0, 0
    while i < len(quick):
        if quick[i]:
            i, carrier = i + 1, carrier + 1
            continue
        if carrier > 200 and data:
            blocks.append(bytes(data))
            data = bytearray()
        byte, at = 0, i + 8
        for bit in range(8):
            one = at < len(quick) and quick[at]
            byte |= int(one) << bit
            at += 16 if one else 8
        data.append(byte)
        i, carrier = at, 0
    return blocks + [bytes(data)] if data else blocks


def falling(signal, rate, clock):
    """Cycles between falling edges, which is all a Commodore sees."""
    times, up = edges(signal, rate)
    return np.diff(times[~up]) * clock


def atari(signal, rate, baud=600, tones=(3995, 5327)):
    """Bytes from the two tones of an Atari recorder: the lower is a 0."""
    signal = np.asarray(signal, dtype=float)
    time, window = np.arange(len(signal)) / rate, rate // 800
    low, high = (np.concatenate([[0], np.cumsum(signal * np.exp(-2j * np.pi * tone * time))]) for tone in tones)
    high, low = (abs(sums[window:] - sums[:-window]) for sums in (high, low))
    ones = (high > low) & (high > high.max() / 4)  # silence is no tone at all
    ones[:np.argmax(ones)] = True
    data, free = bytearray(), 0
    for start in np.flatnonzero(ones[:-1] & ~ones[1:]):
        if start < free or high[start] + low[start] < high.max() / 4:
            continue
        bits = ones[np.minimum((start + rate / baud * (np.arange(10) + 0.5)).astype(int), len(ones) - 1)]
        if not bits[0] and bits[9]:
            data.append(int((bits[1:9] << np.arange(8)).sum()))
            free = start + int(rate / baud * 9.3)
    return bytes(data)


def kernal(signal, rate, clock, medium, long):
    """Blocks as Commodore's own LOAD reads them, given where the pulse widths part."""
    widths = falling(signal, rate, clock)
    blocks, data, i = [], bytearray(), 0
    while i + 19 < len(widths):
        if long < widths[i] < 3 * long and medium < widths[i + 1] < long:
            bits = [a > medium for a in widths[i + 2:i + 20:2]]
            assert all((a > medium) != (b > medium) for a, b in widths[i + 2:i + 20].reshape(-1, 2))
            assert sum(bits) % 2, "parity"
            data.append(sum(bit << n for n, bit in enumerate(bits[:8])))
            i += 20
            continue
        if data:
            blocks.append(bytes(data))
            data = bytearray()
        i += 1
    return blocks + [bytes(data)] if data else blocks


def bursts(signal, rate):
    """ZX81 and ZX80 bits: nine cycles for a 1, four for a 0, with a gap after each."""
    loud = np.flatnonzero(np.abs(np.asarray(signal, dtype=float)) > 8000)
    gaps = np.flatnonzero(np.diff(loud) > 0.0008 * rate)
    lengths = loud[np.append(gaps, len(loud) - 1)] - loud[np.insert(gaps + 1, 0, 0)]
    return np.packbits(lengths > 0.0018 * rate).tobytes()


def tones(signal, rate, middle):
    """One bit for each cycle: is it quicker than this frequency?"""
    times, up = edges(signal, rate)
    return (np.diff(times[up]) < 1 / middle).astype(np.uint8)


def biphase(signal, rate, unit):
    """Bits that turn over at each end, and a 0 in the middle too."""
    widths, bits, i = np.diff(edges(signal, rate)[0]) / unit, [], 0
    while i < len(widths):
        bits.append(int(widths[i] > 1.5))
        i += 1 if bits[-1] else 2
    return bits
