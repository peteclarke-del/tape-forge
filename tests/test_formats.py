"""Formats that hold bytes, checked by decoding the audio."""

import struct
from pathlib import Path

import deck
import numpy as np
import pytest

from tapeforge.convert import Options
from tapeforge.errors import TapeError
from tapeforge.formats import FORMATS, suffixes_for
from tapeforge.machines import MACHINES

BODY = bytes(np.random.default_rng(8).integers(0, 256, 300, dtype=np.uint8))


def chunk(kind, data=b"", extra=0):
    return kind + struct.pack("<HH", len(data), extra) + data


@pytest.mark.parametrize("worn", (False, True), ids=("clean", "cassette"))
def test_atari(record, worn):
    blocks = [b"\x55\x55\xfc" + BODY[at:at + 128] + b"\x00" for at in (0, 128)]
    image = chunk(b"FUJI", b"Game") + chunk(b"baud", extra=600)
    image += chunk(b"data", blocks[0], 20000) + chunk(b"data", blocks[1], 250)
    pcm, rate, tape = record(image, "a.cas")
    assert deck.atari(deck.cassette(pcm, rate, noise=0.01) if worn else pcm, rate) == b"".join(blocks)
    assert tape.machine.key == "atari8" and tape.seconds > 20


@pytest.mark.parametrize("machine, medium, long", (
    ("c64", 456, 608), ("vic20", 424, 576), ("pet", 432, 592), ("c16", 636, 1272)))
@pytest.mark.parametrize("ntsc", (False, True), ids=("PAL", "NTSC"))
def test_program_file_as_the_computer_saves_it(record, machine, medium, long, ntsc):
    pcm, rate, tape = record(b"\x01\x10" + BODY, "my game.prg", Options(machine=machine, ntsc=ntsc))
    first, again, body, body_again = deck.kernal(pcm, rate, MACHINES[machine].clocks[ntsc], medium, long)
    assert first[:9] == body[:9] == bytes(range(0x89, 0x80, -1))
    assert again[:9] == body_again[:9] == bytes(range(9, 0, -1))
    assert first[9:] == again[9:] and body[9:] == body_again[9:]
    assert first[10:14] == struct.pack("<HH", 0x1001, 0x1001 + len(BODY))
    assert first[14:30] == b"MY GAME".ljust(16)
    assert body[9:-1] == BODY and body[-1] == np.bitwise_xor.reduce(np.frombuffer(BODY, np.uint8))
    assert tape.machine.key == machine


def test_t64_with_a_wrong_end_address(record):
    entry = bytes([1, 0x82]) + struct.pack("<HHHI", 0x0801, 0xC3C6, 0, 96) + bytes(4) + b"ONE".ljust(16)
    image = b"C64 tape image file".ljust(32, b"\0") + struct.pack("<HHH", 0x100, 30, 1) + bytes(2) + bytes(24)
    pcm, rate, _ = record(image + entry + BODY, "a.t64")
    assert deck.kernal(pcm, rate, 985248, 456, 608)[2][9:-1] == BODY


def test_atom_checksum_counts_the_whole_block(record):
    image = b"GAME".ljust(16, b"\0") + struct.pack("<HHH", 0x2900, 0xCE86, len(BODY)) + BODY
    pcm, rate, _ = record(image, "a.tap", Options(machine="atom"))
    blocks = deck.atom(pcm, rate)
    assert [len(block) for block in blocks] == [17, 257, 17, 45]
    for head, body, part in zip(blocks[::2], blocks[1::2], (BODY[:256], BODY[256:])):
        assert head[:9] == b"****GAME\r"
        assert body == part + bytes([sum(head + part) & 0xFF])


def test_zx81(record):
    program = bytes(11) + (0x4009 + len(BODY)).to_bytes(2, "little") + BODY[13:]
    pcm, rate, tape = record(program, "maze.p")
    assert deck.bursts(pcm, rate) == bytes([0x32, 0x26, 0x3F, 0x2A | 0x80]) + program
    assert tape.machine.key == "zx81"


def test_coco_puts_leaders_back(record):
    def block(kind, data):
        body = bytes([kind, len(data)]) + data
        return b"\x55\x3c" + body + bytes([sum(body) & 0xFF]) + b"\x55"
    parts = [block(0, b"GAME    " + bytes([2, 0, 0, 0x0E, 0, 0x0E, 0])), block(1, BODY[:200]), block(255, b"")]
    pcm, rate, tape = record(b"\x55" * 128 + b"".join(parts), "a.cas")
    bits = deck.tones(pcm, rate, 1700)
    streams = [np.packbits(bits[at:], bitorder="little").tobytes() for at in range(8)]
    for part in parts:
        assert any(part in stream for stream in streams)
    assert tape.machine.key == "coco"


def test_jr200(record):
    head = b"\x02\x2a\x00\x1a\xff\xff" + b"GAME".ljust(16, b"\0") + b"\x01\x00" + b"\xff" * 8
    head = head.ljust(32, b"\xff") + b"\x55"
    body = b"\x02\x2a\x01\x80\x00\x10" + BODY[:128] + b"\x77"
    pcm, rate, _ = record(head + body + b"\x02\x2a\xff\xff\x00\x10", "a.cjr")
    bits = "".join(map(str, deck.biphase(pcm, rate, 1 / 4800)))

    def framed(data, repeat):
        return "".join(bit * repeat for byte in data for bit in "1110" + f"{byte:08b}"[::-1])
    assert framed(head, 4) in bits and framed(body, 1) in bits


def test_every_format_has_known_computers():
    for item in FORMATS:
        assert item.machines and set(item.machines) <= set(MACHINES), item.name
    assert set(MACHINES) == {key for item in FORMATS for key in item.machines}


def test_the_reference_lists_every_computer():
    text = (Path(__file__).parents[1] / "docs/computers.md").read_text()
    rows = [line for line in text.splitlines() if line.startswith("| ") and "| `" in line]
    for machine, row in zip(MACHINES.values(), rows, strict=True):
        files = " ".join(f"`{suffix}`" for suffix in suffixes_for(machine.key))
        load = machine.load.replace("|", "\\|")
        assert row == f"| {machine.name} | `{machine.key}` | {files} | {load} |"


def test_no_computer_is_listed_twice():
    names = [machine.name for machine in MACHINES.values()]
    assert len(set(names)) == len(names)


def test_a_file_that_suits_two_computers_says_so(record):
    image = b"\xd3" * 10 + b"GAME\0\0" + BODY
    assert "Canon X-07" in record(image, "a.cas")[2].notes[-1]
    chosen = record(image, "a.cas", Options(machine="x07"))[2]
    assert chosen.machine.key == "x07" and not any("could also" in note for note in chosen.notes)


@pytest.mark.parametrize("name, data, computer", (
    ("a.mzt", b"\x01BOMBER".ljust(18) + (300).to_bytes(2, "little") + bytes(108) + BODY, "mz700"),
    ("a.cas", b"\x55" * 256 + b"\x7f" + BODY, "trs80"),
    ("a.cas", bytes(256) + b"\xa5\xd3\xd3\xd3A" + BODY, "trs80"),
))
def test_detection(record, name, data, computer):
    assert record(data, name)[2].machine.key == computer


def test_fixed_speeds_and_foreign_program_files_are_refused(record):
    with pytest.raises(TapeError, match="fixed"):
        record(b"\x01\x08" + BODY, "a.prg", Options(baud=1200))
    with pytest.raises(TapeError, match="not a tape image"):
        record(b"PROG\1\0\0\0" + BODY, "a.prg")
