"""Convert small tapes, then read them back as the computers would."""

import gzip
import random
import shutil
import struct
import subprocess
import wave
import zlib

import deck
import numpy as np
import pytest

from tapeforge.convert import Options

BYTES = bytes(random.Random(5).randrange(256) for _ in range(600))
T = 3_500_000


def zx(flag, body):
    block = bytes([flag]) + body
    return block + bytes([np.bitwise_xor.reduce(np.frombuffer(block, np.uint8))])


HEADER = zx(0, b"\x00" + b"HELLO     " + struct.pack("<HHH", 600, 10, 600))
DATA = zx(255, BYTES)


def tzx(*blocks):
    return b"ZXTape!\x1a\x01\x14" + b"".join(blocks)


def uef(*chunks):
    return b"UEF File!\0\x0a\x00" + b"".join(struct.pack("<HI", k, len(b)) + b for k, b in chunks)


def replay(pcm, rate, worn):
    return deck.cassette(pcm, rate) if worn else pcm


worn = pytest.mark.parametrize("worn", (False, True), ids=("clean", "cassette"))
polarity = pytest.mark.parametrize("invert", (False, True), ids=("normal", "inverted"))


@worn
@polarity
@pytest.mark.parametrize("rate", (44100, 48000))
def test_spectrum_tap(record, worn, invert, rate):
    image = b"".join(struct.pack("<H", len(b)) + b for b in (HEADER, DATA))
    pcm, rate, tape = record(image, "a.tap", rate=rate, invert=invert)
    assert deck.spectrum(replay(pcm, rate, worn), rate) == [HEADER, DATA]
    assert (tape.machine.key, tape.title) == ("spectrum", "HELLO")
    assert [b.label for b in tape.blocks] == ["Program: HELLO", "Data, 600 bytes"]


@pytest.mark.parametrize("percent", (97, 103))
def test_speed_changes_the_pitch(record, percent):
    image = struct.pack("<H", len(DATA)) + DATA
    plain = len(record(image, "a.tap", lead=0, tail=0)[0])
    assert len(record(image, "a.tap", lead=0, tail=0, speed=percent / 100)[0]) == pytest.approx(
        plain * 100 / percent, abs=2)


def turbo(data):
    return b"\x11" + struct.pack("<HHHHHHBH", 2168, 667, 735, 855, 1710, 3223, 8, 50) + len(data).to_bytes(3, "little") + data


def spelled_out(data):
    """The same block from a pure tone, a pulse list and pure data."""
    return (b"\x12" + struct.pack("<HH", 2168, 3223) + b"\x13\x02" + struct.pack("<HH", 667, 735)
            + b"\x14" + struct.pack("<HHBH", 855, 1710, 8, 50) + len(data).to_bytes(3, "little") + data)


def general(data):
    body = struct.pack("<HIBBIBB", 50, 2, 2, 2, 8 * len(data), 2, 2)
    body += struct.pack("<BHHBHH", 0, 2168, 0, 0, 667, 735) + struct.pack("<BHBH", 0, 3223, 1, 1)
    body += struct.pack("<BHHBHH", 0, 855, 855, 0, 1710, 1710) + data
    return b"\x19" + struct.pack("<I", len(body)) + body


def csw_runs():
    widths = [2168] * 3223 + [667, 735]
    widths += [w for bit in np.unpackbits(np.frombuffer(DATA, np.uint8)) for w in [1710 if bit else 855] * 2]
    at = np.rint(np.cumsum([0, *widths]) * 44100 / T).astype(int)
    return bytes(np.diff(at).astype(np.uint8))


def recording(compression):
    runs = csw_runs() if compression == 1 else zlib.compress(csw_runs())
    body = struct.pack("<H", 50) + (44100).to_bytes(3, "little") + struct.pack("<BI", compression, 0) + runs
    return b"\x18" + struct.pack("<I", len(body)) + body


def sampled():
    level, bits = 0, []
    for run in csw_runs():
        level ^= 1
        bits += [level] * run
    bits += [0] * (-len(bits) % 8)
    data = np.packbits(bits).tobytes()
    return b"\x15" + struct.pack("<HHB", 79, 50, 8) + len(data).to_bytes(3, "little") + data


@worn
@pytest.mark.parametrize("block", (
    turbo(DATA), spelled_out(DATA), general(DATA), recording(1), recording(2), sampled()),
    ids=("turbo", "tone and data", "generalised", "csw", "csw zipped", "direct"))
def test_tzx_blocks(record, block, worn):
    pcm, rate, _ = record(tzx(block), "a.tzx")
    assert deck.spectrum(replay(pcm, rate, worn), rate) == [DATA]


def test_tzx_flow(record):
    standard = lambda data: b"\x10" + struct.pack("<HH", 100, len(data)) + data
    pcm, rate, _ = record(tzx(
        b"\x23\x02\x00", standard(HEADER),              # jump over a block
        b"\x24\x02\x00", standard(DATA), b"\x25",       # play one twice
        b"\x26\x01\x00\x03\x00", standard(HEADER), b"\x23\x03\x00",  # call past the end, then leave
        standard(DATA), b"\x27"), "a.tzx")
    assert deck.spectrum(pcm, rate) == [DATA, DATA, DATA, HEADER]


def test_tzx_stop_leaves_a_gap(record):
    lengths = [len(record(tzx(turbo(DATA), b"\x20\0\0", turbo(DATA)), "a.tzx", Options(stop_gap=gap))[0])
               for gap in (0, 4)]
    assert lengths[1] - lengths[0] == pytest.approx(4 * 44100, abs=2)


def test_tzx_stray_bytes_at_the_end(record):
    pcm, rate, tape = record(tzx(turbo(DATA), b"\x10\x03\0\x40"), "a.tzx")
    assert deck.spectrum(pcm, rate) == [DATA]
    assert "incomplete" in tape.notes[0]


def test_tzx_stop_at_the_end_is_ignored(record):
    pcm, _, tape = record(tzx(turbo(DATA), b"\x20\0\0"), "a.tzx")
    assert not tape.notes
    assert len(pcm) == len(record(tzx(turbo(DATA)), "a.tzx")[0])


@pytest.mark.parametrize("block", (b"\x23\0\0", b"\x23\x01\0\x23\xff\xff"), ids=("itself", "pair"))
def test_tzx_endless_jump(record, block):
    with pytest.raises(Exception, match="jump"):
        record(tzx(block), "a.tzx")


@worn
@polarity
def test_uef(record, worn, invert):
    image = gzip.compress(uef((0x0005, b"\x10"), (0x0110, struct.pack("<H", 2000)), (0x0100, BYTES),
                              (0x0111, struct.pack("<HH", 200, 200)), (0x0112, struct.pack("<H", 1200)),
                              (0x0110, struct.pack("<H", 500)), (0x0100, b"end"), (0x0110, struct.pack("<H", 50))))
    pcm, rate, tape = record(image, "a.uef", invert=invert)
    assert deck.serial(replay(pcm, rate, worn), rate) == [BYTES, b"\xaa", b"end"]
    assert tape.machine.key == "electron"


def test_uef_in_several_gzip_members(record):
    whole = uef((0x0110, struct.pack("<H", 500)), (0x0100, BYTES))
    pcm, rate, _ = record(gzip.compress(whole[:12]) + gzip.compress(whole[12:]), "a.uef")
    assert deck.serial(pcm, rate) == [BYTES]


def test_uef_starts_low_and_phase_flips_it(record):
    tone = (0x0110, struct.pack("<H", 10))
    first = lambda pcm: np.sign(pcm[np.flatnonzero(pcm)[0]])
    assert first(record(uef(tone), "a.uef")[0]) == -1
    assert first(record(uef((0x0115, b"\0\0"), tone), "a.uef")[0]) == 1


def test_uef_300_baud(record):
    slow, rate, _ = record(uef((0x0117, struct.pack("<H", 300)), (0x0100, b"U")), "a.uef", lead=0, tail=0)
    assert len(slow) == pytest.approx(rate * 10 / 300, abs=2)


def test_uef_serial_formats(record):
    chunk = lambda *frame: uef((0x0104, struct.pack("<BcB", *frame) + b"\x41"))
    lengths = [round(len(record(chunk(*frame), "a.uef", lead=0, tail=0)[0]) * 1200 / 44100, 1)
               for frame in ((8, b"N", 1), (7, b"E", 1), (7, b"O", 2), (8, b"N", 255))]
    assert lengths == [10, 10, 11, 10.5]


def test_uef_security_cycles(record):
    # Fast, slow, slow, fast; the first loses its low half.
    pcm, rate, _ = record(uef((0x0114, b"\x04\0\0PW\x90")), "a.uef", lead=0.1, tail=0.1)
    assert (np.diff(deck.edges(pcm, rate)[0]) * 4800).round().tolist() == [2, 2, 2, 2, 1]


@worn
@pytest.mark.parametrize("baud", (1200, 2400))
def test_msx_cas(record, worn, baud):
    marker = bytes.fromhex("1FA6DEBACC137D74")
    name = b"\xd0" * 10 + b"GAME  "
    pcm, rate, tape = record(marker + name + marker + BYTES, "a.cas", Options(baud=baud), rate=48000)
    assert deck.serial(replay(pcm, rate, worn), rate, stops=2, baud=baud) == [name, BYTES]
    assert (tape.machine.key, tape.title) == ("msx", "GAME")


@worn
def test_msx_tsx(record, worn):
    body = struct.pack("<HHHHHBB", 100, 729, 4000, 1458, 729, 0x24, 0x54) + BYTES
    pcm, rate, tape = record(tzx(b"\x4b" + struct.pack("<I", len(body)) + body), "a.tsx")
    assert deck.serial(replay(pcm, rate, worn), rate, stops=2) == [BYTES]
    assert tape.machine.key == "msx"


def commodore(pulses, version=1, platform=0, magic=b"C64"):
    return magic + b"-TAPE-RAW" + struct.pack("<BBBBI", version, platform, 0, 0, len(pulses)) + pulses


@worn
def test_c64(record, worn):
    pulses = bytes(random.Random(2).choice((0x30, 0x42, 0x56)) for _ in range(5000))
    pcm, rate, tape = record(commodore(pulses), "a.tap")
    # The tape's edge effects spoil the first and last few pulses, not the rest.
    seen = deck.falling(replay(pcm, rate, worn), rate, 985248) / 8
    want = np.frombuffer(pulses, np.uint8)[:len(seen)]
    assert len(pulses) - 2 <= len(seen) <= len(pulses)
    assert np.abs(seen - want)[5:-5].max() < (5 if worn else 0.5)
    assert tape.machine.key == "c64"


def test_c64_long_pulse_keeps_both_edges(record):
    gap = b"\0" + (985248).to_bytes(3, "little")
    pcm, rate, _ = record(commodore(b"\x30" * 100 + gap + b"\x30" * 100), "a.tap")
    seen = deck.falling(pcm, rate, 985248)
    # The first falling edge comes out of silence, so timing starts at the second.
    assert seen[99] == pytest.approx(985248, abs=40)
    assert (np.abs(pcm) < 10).sum() > 0.95 * 6 * rate - 40000


def test_exact_lengths_mix_with_short_ones(record):
    exact = b"\0" + (3001).to_bytes(3, "little")
    pcm, rate, _ = record(commodore(b"\x30" * 9 + exact * 2 + b"\x50" * 9), "a.tap")
    assert np.abs(deck.falling(pcm, rate, 985248) - ([384] * 8 + [3001] * 2 + [640] * 8)).max() < 8


def test_c16_half_waves(record):
    pulses = bytes([0x20, 0x40] * 500)
    pcm, rate, tape = record(commodore(pulses, 2, 2, b"C16"), "a.tap")
    times, up = deck.edges(pcm, rate)
    assert tape.machine.key == "c16"
    assert not up[0]  # the first half-wave is high, so the first edge falls
    assert np.abs(np.diff(times)[:200] * 886724 / 8 - [0x40, 0x20] * 100).max() < 0.5


def test_a_vic20_tape_marked_as_c64(record):
    marked = commodore(b"\x2c" * 9000)
    chosen, _, tape = record(marked, "a.tap", Options(machine="vic20"))
    right, _, _ = record(commodore(b"\x2c" * 9000, platform=1), "a.tap")
    assert tape.machine.key == "vic20"
    assert np.array_equal(chosen, right)
    with pytest.raises(Exception, match="cannot load"):
        record(commodore(b"\x2c" * 9000, platform=1), "a.tap", Options(machine="c64"))


def test_video_standard_and_choice(record):
    pal, ntsc = (len(record(commodore(b"\x40" * 9000), "a.tap", Options(machine="c64", ntsc=ntsc))[0])
                 for ntsc in (False, True))
    assert pal > ntsc


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is not installed")
@pytest.mark.parametrize("name, data, baud, decode", (
    ("a.tap", None, None, lambda pcm, rate: deck.spectrum(pcm, rate)),
    ("a.cas", bytes.fromhex("1FA6DEBACC137D74") + bytes(range(256)) * 4, 2400,
     lambda pcm, rate: deck.serial(pcm, rate, 2, 2400)),
), ids=("Spectrum", "MSX at 2400 baud"))
def test_bluetooth_compression_does_no_harm(record, tmp_path, name, data, baud, decode):
    body = bytes(range(256)) * 4
    if data is None:
        block = b"\xff" + body + bytes([0xFF])
        data = struct.pack("<H", len(block)) + block
    record(data, name, Options(baud=baud), rate=48000)
    for source, target, options in (("out.wav", "a.sbc", ("-ac", "2", "-c:a", "sbc", "-b:a", "200k")),
                                    ("a.sbc", "heard.wav", ("-ac", "1"))):
        subprocess.run(["ffmpeg", "-v", "error", "-i", tmp_path / source, *options, tmp_path / target], check=True)
    with wave.open(str(tmp_path / "heard.wav")) as wav:
        pcm, rate = np.frombuffer(wav.readframes(wav.getnframes()), "<i2"), wav.getframerate()
    assert any(body in block for block in decode(deck.cassette(pcm, rate, noise=0.01), rate))
