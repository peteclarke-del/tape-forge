import struct

import numpy as np
import pytest

from tapeforge import cli
from tapeforge.convert import cassette, load
from tapeforge.errors import TapeError
from tapeforge.render import samples
from tapeforge.signal import Signal

BLOCK = b"\xff" + bytes(20) + b"\xff"
TAP = struct.pack("<H", len(BLOCK)) + BLOCK
UEF = b"UEF File!\0\x0a\x00" + struct.pack("<HIH", 0x0110, 2, 5000)


@pytest.fixture
def tap(tmp_path):
    path = tmp_path / "game.tap"
    path.write_bytes(TAP)
    return path


@pytest.mark.parametrize("data, message", (
    (b"", "empty"),
    (b"hello, world", "not a tape image"),
    (b"C64S tape image file".ljust(99, b"\0"), "no programs"),
    (b"PK\x03\x04", "ZIP"),
    (TAP[:-3], "not a tape image"),
    (UEF[:-1], "truncated"),
    (b"\x1f\x8b\x08" + b"junk" * 9, "not a tape image"),
    (b"ZXTape!\x1a\x01\x14\x11\x00", "truncated"),
    (b"ZXTape!\x1a\x01\x14\x30\x02hi", "nothing on this tape"),
    (b"ZXTape!\x1a\x01\x14" + (b"\x24\xff\xff" + b"\x12\xff\xff\xff\xff" + b"\x25"), "three hours"),
    (b"C64-TAPE-RAW" + bytes([9, 0, 0, 0]) + bytes(8), "version 9"),
))
def test_bad_files_are_explained(tmp_path, data, message):
    path = tmp_path / "bad.bin"
    path.write_bytes(data)
    with pytest.raises(TapeError, match=message):
        load(path)


@pytest.mark.parametrize("shape", ("square", "sine"))
def test_chunks_join_without_a_seam(monkeypatch, shape):
    signal = Signal()
    signal.tone(1 / 3000, 3001)
    pulses = signal.finish()
    whole = np.concatenate(list(samples(*pulses, shape=shape)))
    monkeypatch.setattr("tapeforge.render.CHUNK", 997)
    assert np.array_equal(whole, np.concatenate(list(samples(*pulses, shape=shape))))


def test_edges_do_not_drift():
    """Ten minutes of pulses that are not a whole number of samples long."""
    signal = Signal()
    signal.tone(855 / 3_500_000, 2_456_140)
    durations, levels = signal.finish()
    assert sum(map(len, samples(durations, levels))) == pytest.approx(2_456_140 * 855 / 3_500_000 * 44100, abs=1)


def test_a_long_level_becomes_silence_with_its_edges():
    signal = Signal()
    signal.pulses([0.001, 1.0, 0.001])
    durations, levels = signal.finish()
    assert levels.tolist() == [-1, 1, 0, 1, -1]
    assert durations.sum() == pytest.approx(1.002)


def test_volume_and_inversion():
    signal = Signal()
    signal.tone(0.001, 10)
    pulses = signal.finish()
    quiet, flipped = (next(samples(*pulses, volume=0.5, invert=i)) for i in (False, True))
    assert abs(quiet).max() == round(32767 * 0.5)
    assert np.array_equal(quiet, -flipped)


@pytest.mark.parametrize("seconds, size", ((299, "C10"), (301, "C15"), (2700, "C90"), (3601, None)))
def test_cassette(seconds, size):
    assert cassette(seconds) == size


def test_command_line(tap, capsys):
    assert cli.main(["convert", str(tap)]) == 0
    assert tap.with_suffix(".wav").exists()
    assert 'LOAD ""' in capsys.readouterr().out
    assert cli.main(["convert", str(tap)]) == 1
    assert "--force" in capsys.readouterr().err
    assert cli.main(["convert", "-f", str(tap)]) == 0
    assert not list(tap.parent.glob(".tapeforge-*"))


def test_wrong_machine_is_refused(tap, capsys):
    assert cli.main(["convert", "-m", "c64", str(tap)]) == 1
    assert "ZX Spectrum" in capsys.readouterr().err
    assert not tap.with_suffix(".wav").exists()


def test_the_source_is_never_overwritten(tmp_path, capsys):
    path = tmp_path / "game.wav"
    path.write_bytes(TAP)
    assert cli.main(["convert", "-f", str(path)]) == 1
    assert path.read_bytes() == TAP


def test_one_bad_tape_does_not_stop_the_rest(tap, tmp_path, capsys):
    bad = tmp_path / "bad.tap"
    bad.write_bytes(b"no")
    assert cli.main(["convert", "-o", str(tmp_path), str(bad), str(tap)]) == 1
    assert (tmp_path / "game.wav").exists()
