"""Command line."""

import argparse
import signal
import sys
from pathlib import Path

from . import __version__, output, update
from .convert import Options, Recording, cassette, clock, load, write
from .errors import TapeError
from .formats import suffixes_for
from .machines import MACHINES, connection


DESCRIPTION = "Turn 8-bit computer tape images into audio for a real cassette."


def number(low, high):
    def parse(value):
        result = float(value)
        if not low <= result <= high:
            raise argparse.ArgumentTypeError(f"must be from {low:g} to {high:g}")
        return result
    parse.__name__ = "number"
    return parse


def parser():
    top = argparse.ArgumentParser(prog="tapeforge", description=DESCRIPTION)
    top.add_argument("--version", action="version", version=__version__)
    commands = top.add_subparsers(dest="command")

    source = argparse.ArgumentParser(add_help=False)
    source.add_argument("files", nargs="+", type=Path, help="tape images")
    source.add_argument("-m", "--machine", choices=MACHINES, metavar="COMPUTER",
                        help="target computer, from 'computers' (default: from the file)")
    source.add_argument("--baud", type=int, help="for an MSX, a TRS-80 or an NEC: another speed than the usual one")
    source.add_argument("--tv", choices=("pal", "ntsc"), help="for a Commodore (default: from the file, or PAL)")
    source.add_argument("--stop-gap", type=number(0, 60), default=5.0, metavar="SECONDS",
                        help="gap where the tape should be stopped (default 5)")

    audio = argparse.ArgumentParser(add_help=False)
    audio.add_argument("--wave", choices=("auto", "square", "sine"), default="auto",
                       help="shape of the signal (default: what suits the computer)")
    audio.add_argument("--volume", type=number(1, 100), metavar="PERCENT",
                       help="loudness of the recording (default 80); to play, it needs --keep-volume")
    audio.add_argument("--invert", action="store_true", help="swap the polarity of the signal")
    audio.add_argument("--speed", type=number(80, 120), default=100, metavar="PERCENT",
                       help="correct for a deck that records or plays off speed")
    audio.add_argument("--lead", type=number(0, 60), default=3, metavar="SECONDS",
                       help="silence before the tape (default 3)")
    audio.add_argument("--tail", type=number(0, 60), default=2, metavar="SECONDS",
                       help="silence after it (default 2)")

    commands.add_parser("info", parents=[source], help="show what is on a tape")
    commands.add_parser("computers", help="list the computers and their tape images")
    commands.add_parser("outputs", help="list where a cassette deck or a computer could be connected")
    play = commands.add_parser("play", parents=[source, audio], help="play tapes into a cassette deck or a computer")
    play.add_argument("--to", choices=("deck", "computer"), default="deck",
                      help="'computer' says how to connect it and what to type, then waits for Enter")
    play.add_argument("-d", "--device", metavar="OUTPUT", help="number or part of the name, from 'outputs'")
    play.add_argument("--tone", action="store_true", help="play a tone to set the deck's level by, not the tape")
    play.add_argument("--keep-volume", action="store_true", help="leave the computer's volume alone")
    convert = commands.add_parser("convert", parents=[source, audio], help="write a WAV file")
    convert.add_argument("-o", "--output", type=Path, help="WAV file, or a folder")
    convert.add_argument("-f", "--force", action="store_true", help="replace an existing WAV file")
    convert.add_argument("--rate", type=int, choices=(44100, 48000, 96000), default=44100,
                         help="samples a second (default 44100)")
    newer = commands.add_parser("update", help="install the newest release from GitHub")
    newer.add_argument("--check", action="store_true", help="only say whether there is one")
    window = commands.add_parser("gui", help="open the window (the default)")
    window.add_argument("files", nargs="?", type=Path)
    return top


def describe(tape, seconds):
    size = cassette(seconds)
    fits = f"one side of a {size}" if size else "too long for one side of any cassette"
    print(f"{tape.path.name}: {tape.title}")
    print(f"  {tape.format.name} for {tape.machine.name}, {clock(seconds)}, {fits}")
    for note in tape.notes:
        print(f"  Note: {note}")


def target(args, source):
    if args.output is None:
        return source.with_suffix(".wav")
    if args.output.is_dir():
        return args.output / f"{source.stem}.wav"
    if len(args.files) > 1:
        raise TapeError("With more than one tape, --output must be an existing folder.")
    return args.output


def run(args, source):
    tape = load(source, Options(machine=args.machine, baud=args.baud, stop_gap=args.stop_gap,
                                ntsc=None if args.tv is None else args.tv == "ntsc"))
    if args.command == "info":
        describe(tape, tape.seconds)
        for block in tape.blocks:
            print(f"  {clock(block.start):>6}  {block.label}")
        return
    recording = Recording(shape=args.wave, volume=(args.volume or 80) / 100, invert=args.invert,
                          speed=args.speed / 100, lead=args.lead, tail=args.tail)
    if args.command == "play":
        play(args, tape, recording)
        return
    recording.rate = args.rate
    path = target(args, source)
    if path.exists() and not args.force:
        raise TapeError(f"{path} already exists; use --force to replace it.")
    write(tape, path, recording)
    describe(tape, tape.running_time(recording))
    print(f"  Wrote {path}")
    print(f"  To load: {tape.load}")


def play(args, tape, recording):
    if args.volume and not args.keep_volume:
        raise TapeError("--volume only counts with --keep-volume; otherwise the best level is used.")
    chosen = output.find(args.device, output.outputs())
    if args.tone:
        tape = output.level_tone(tape)
        print("Level tone: set the deck to about 0 dB. Press Ctrl+C to stop.")
    else:
        describe(tape, tape.running_time(recording))
    if args.to == "computer" and not args.tone:
        print(f"  To connect: {connection(tape.machine)}")
        print(f"  To load: {tape.load}")
        if sys.stdin.isatty():
            input("  Start the computer loading, then press Enter. ")
    print(f"  Playing on {chosen.name}")
    total = tape.running_time(recording)
    show = None
    if sys.stdout.isatty():
        show = lambda done: print(f"\r  {clock(done * total)} of {clock(total)} ", end="", flush=True)
    try:
        output.play(tape, chosen, recording, show, level=not args.keep_volume)
    finally:
        if show:
            print()


def list_outputs():
    found = output.outputs()
    if not found:
        raise TapeError("No headphone, line or Bluetooth output was found.")
    for number, item in enumerate(found, 1):
        print(f"{number}  {item.name}{' (nothing plugged in)' if item.plugged is False else ''}")


def list_computers():
    for machine in MACHINES.values():
        print(f"{machine.key:<12}{machine.name:<34}{' '.join(suffixes_for(machine.key))}")


def update_application(check_only):
    release = update.check()
    if release is None:
        print(f"Tape Forge {__version__} is the newest version.")
        return
    print(f"Tape Forge {release.version} is available; you have {__version__}.")
    if check_only:
        print(release.page)
    elif not release.installable:
        raise TapeError(f"This copy cannot update itself; see {release.page}")
    else:
        print("Downloading and installing it")
        update.install(update.download(release))
        print(f"Installed Tape Forge {release.version}.")


def main(argv=None):
    args = parser().parse_args(argv)
    if args.command in (None, "gui"):
        try:
            from .ui.app import main as window
        except (ImportError, ValueError) as error:
            print(f"tapeforge: the window needs GTK 4, libadwaita and PyGObject ({error})", file=sys.stderr)
            return 1
        return window(getattr(args, "files", None))
    if args.command == "computers":
        list_computers()
        return 0
    if args.command in ("outputs", "update"):
        try:
            if args.command == "update":
                update_application(args.check)
            else:
                list_outputs()
        except TapeError as error:
            print(f"tapeforge: {error}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            print("Stopped", file=sys.stderr)
            return 130
        return 0
    signal.signal(signal.SIGTERM, signal.default_int_handler)  # so that the volume is put back
    try:
        return convert_all(args)
    except KeyboardInterrupt:
        print("Stopped", file=sys.stderr)
        return 130


def convert_all(args):
    failed = False
    for source in args.files:
        try:
            run(args, source)
        except TapeError as error:
            print(f"{source}: {error}", file=sys.stderr)
            failed = True
    return int(failed)
