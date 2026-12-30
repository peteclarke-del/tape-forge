# Tape Forge

<img src="src/tapeforge/icons/hicolor/scalable/apps/com.github.pclarke.TapeForge.svg" alt="" width="96">

Tape Forge turns a tape image for an 8-bit computer into a WAV file that can be
recorded onto a real cassette, or plays it straight into the deck or the computer
from a USB sound card, the headphone socket or Bluetooth. It has a window and a command line.

![A ZX Spectrum tape, with its length, load command and contents](src/tapeforge/guide/images/tape.png)

The [User Guide](src/tapeforge/guide/manual.md) goes through the window page by
page, with pictures. It also opens in the window, with F1.

The usual ones:

| Computer | Tape images |
| --- | --- |
| Acorn Electron, BBC Micro | `.uef`, `.csw` |
| Acorn Atom | `.uef`, `.tap`, `.csw` |
| ZX Spectrum | `.tap`, `.tzx`, `.csw` |
| ZX81, ZX80 | `.p`, `.p81`, `.tzx`, `.o` |
| Amstrad CPC | `.cdt`, `.tzx`, `.csw` |
| MSX | `.cas`, `.tsx` |
| Commodore 64, 16, Plus/4, VIC-20 and PET | `.tap`, `.t64`, `.p00`, `.prg` |
| Atari 400/800, XL and XE | `.cas` |
| Dragon, Color Computer, MC-10 | `.cas`, `.c10` |
| TRS-80 | `.cas` |
| Oric | `.tap`, `.csw` |

About fifty more, from the Jupiter Ace to the Sharp X1, are in
[docs/computers.md](docs/computers.md), with how to load a tape on each.

Custom and turbo loaders are recorded as the image describes them. A program
file (`.t64`, `.p00`, `.prg`) has no tape signal of its own, so it is recorded as
the computer's own `SAVE` would have done it.

## Requirements

Linux, Python 3.11 or newer and NumPy. The window also needs GTK 4, libadwaita
1.6 and PyGObject; the command line works without them. Playing needs
PipeWire and its command-line tools.

    sudo apt install python3-numpy python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 pipewire-bin

## Installing

On Debian and Ubuntu, download the `.deb` from the
[latest release](https://github.com/peteclarke-del/tape-forge/releases/latest) and
install it:

    sudo apt install ./tapeforge_*_all.deb

It adds Tape Forge to the applications menu and the `tapeforge` command, and brings
in what it needs. `sudo apt remove tapeforge` takes it off again.

### Updating

Open About Tape Forge from the main menu and press Check for Application Updates, or run
`tapeforge update` (`--check` only looks). It downloads the package from the latest
release, checks it against `SHA256SUMS` and installs it with `apt-get` through
`pkexec`, which asks for your password. GitHub is not contacted until you ask.
Version 0.1.0 has no updater: install the newer package over it.

### From the source tree

`./run.sh` runs it without installing and takes the same arguments as `tapeforge`.

## The window

`./run.sh` opens it, and `./run.sh gui game.tzx` opens it with a tape. Choose a
tape image, or drop one on the window, then press **Save WAV** or **Play to
Deck**. Everything else is optional. F1 opens the User Guide, which also has a
searchable list of the computers.

![The User Guide, open beside its list of topics](src/tapeforge/guide/images/guide.png)

### Tape

This page shows what was found: the computer, how long the tape runs and which
cassette it fits, how to load it, what is on it, and notes on anything unusual.

| Setting | Use |
| --- | --- |
| Computer | Set from the image where possible. Choosing another overrides it, and "From the tape image" goes back. Type in the list to search it. |
| Television standard | For a Commodore. PAL and NTSC models run at different speeds, and so their tapes do. PAL if the image does not say. |
| Baud rate | For MSX, TRS-80 and NEC formats that leave it open. The usual rate comes first. |
| Gap where the tape should stop | For games that ask for the tape to be stopped between parts: how long you get to press pause. |

The last three appear only for tapes that need them.

![The computer list, searched for Commodore](src/tapeforge/guide/images/computers.png)

### Sound

![The Sound page](src/tapeforge/guide/images/sound.png)

| Setting | Use |
| --- | --- |
| Volume | Loudness of the WAV, as a percentage of full scale. |
| Wave | Square or sine. By default, Acorn, Atari, MSX and Tandy tapes get sine waves, and most others square ones. |
| Sample rate | 44.1 kHz is enough for every format. |
| Invert the signal | For a deck or lead that swaps high and low. |
| Speed | For a deck that runs fast or slow. 102 makes the recording 2% quicker. |
| Silence before, after | The first lets the plastic leader go past the head. |

### Output

![The Output page, with a USB sound card connected](src/tapeforge/guide/images/output.png)

| Setting | Use |
| --- | --- |
| Playing to | A cassette deck, or the computer itself. The button and the instructions change to suit. |
| Connected to | Headphone, line and Bluetooth outputs are listed; speakers and HDMI are not. |
| Set the best level | Turns the output up to 0 dB while it plays, and puts the old volume back afterwards. |
| Level tone | A minute of steady tone to set the deck's recording level by. |

## Making the cassette

![The sound card's output goes to the deck's line input](src/tapeforge/guide/images/connections.svg)

1. Connect a USB sound card or the headphone socket to the deck's line input.
   Take off any headphones: the output goes to full volume.
2. Use a normal (type I) cassette. Turn off Dolby, tone controls, loudness and
   any sound effects on the PC and the deck.
3. Play the level tone, and set the deck's recording level so that the meters
   sit at about 0 dB. The PC cannot see the meters, so this is by hand, except on
   recorders that set their own level.
4. Start the deck recording, then play the tape. Stop the deck when it ends.

![A tape playing, with the time and the part that has been reached](src/tapeforge/guide/images/playing.png)

A recorder with only a microphone socket needs an attenuating lead, or a lower
volume: switch **Set the best level** off and turn the volume down to about 20
(`--keep-volume --volume 20`).

Other programs' sounds are recorded too if they use the same output, so keep
notifications on another one. A USB sound card just for the deck is ideal. A
saved WAV can be played by any program, but do not turn it into an MP3.

## Playing to the computer

The sound that goes to a deck is what a computer expects from its tape input, so
the cassette can be left out.

![Two ways in: the cassette socket, or a cassette adapter in the recorder](src/tapeforge/guide/images/direct.svg)

Most computers take a lead from the headphone socket to their cassette or EAR
socket. A Commodore, an Atari or a Thomson needs a cassette adapter in its own
recorder: never connect sound straight to its tape port, which expects a digital
signal. The User Guide has a table, and the window says what the open tape needs.

Set **Playing to** to the computer, press **Play to Computer**, start the computer
loading, then press **Play**. On the command line, `play --to computer` does the
same.

A Bluetooth receiver or cassette adapter is listed once it is paired. Bluetooth's
compression does no harm to a tape, and a test checks that, but a break in the
link does. No receiver has been tried yet.

## If a cassette will not load

Try these in order:

1. Change the playback volume. Start at about two thirds, and try either side.
2. Clean the heads, and check that both machines agree on the head angle.
3. Invert the signal (`--invert`). Commodore machines time falling edges only, so
   a deck or lead that flips the signal can stop them.
4. Check the computer. Many VIC-20 images are marked as C64 ones and play 12% slow
   unless the VIC-20 is chosen (`-m vic20`). Sharp MZ-80B and MZ-2000 tapes always
   need it chosen, as they look like MZ-700 ones but run faster. For a Commodore,
   check PAL or NTSC too.
5. Correct the deck's speed (`--speed`).
6. Go back to the usual baud rate, and record again at another level.

If an image is refused, the message says why. ZIP files have to be unpacked first.
A file over 64 MB, or a tape of over three hours, is taken to be damaged.

## The command line

    ./run.sh info game.tzx
    ./run.sh convert game.uef
    ./run.sh convert -m electron -o game.wav game.uef
    ./run.sh convert -o wavs/ tapes/*.tap
    ./run.sh convert -m c16 --tv ntsc game.prg
    ./run.sh play --tone -d usb game.uef
    ./run.sh play -d usb game.uef

| Command | What it does |
| --- | --- |
| `info` | shows the format, computer, length, notes and contents |
| `convert` | writes a WAV beside each image, or where `-o` says |
| `play` | plays tapes into a deck or a computer |
| `computers` | lists the computers, their names for `-m`, and their files |
| `outputs` | lists where a deck or a computer can be connected |
| `update` | installs the newest release; `--check` only looks |
| `gui` | opens the window; also the default |

`info`, `convert` and `play` take:

| Option | Use |
| --- | --- |
| `-m`, `--machine` | the computer, by its name from `computers` |
| `--tv pal`, `--tv ntsc` | the television standard of a Commodore |
| `--baud` | MSX 1200 or 2400, TRS-80 500 or 250, NEC 1200 or 600; the first is usual |
| `--stop-gap` | seconds of silence where the tape should be stopped (5) |

`convert` and `play` also take:

| Option | Use |
| --- | --- |
| `--wave` | `auto`, `square` or `sine` |
| `--volume` | percent of full scale (80); `play` only accepts it with `--keep-volume` |
| `--invert` | swap high and low |
| `--speed` | percent, from 80 to 120 |
| `--lead`, `--tail` | seconds of silence before (3) and after (2) |

`convert` alone has `-o` for a file or folder, `-f` to replace an existing WAV and
`--rate` for 44100, 48000 or 96000 samples a second. `play` alone has `-d` for the
output, as its number or part of its name from `outputs`, `--to computer` to be told
how to connect and load before it starts, `--tone` to play the level
tone instead of the tape, and `--keep-volume` to leave the PC's volume alone.

The exit code is 0 if every tape worked, 1 if any failed, 2 for a mistake in the
command and 130 if it was interrupted.

## How it works

Each format's reader turns the image into a list of pulses, each with a length and
a level. The renderer draws them as a 16-bit mono WAV and carries fractions of a
sample forward, so long tapes do not drift. Playing goes through the same renderer.

| Path | Contents |
| --- | --- |
| `src/tapeforge/formats/` | a reader for each format; `__init__.py` registers them |
| `src/tapeforge/machines.py` | the computers |
| `src/tapeforge/signal.py`, `render.py` | the pulses, and the audio made from them |
| `src/tapeforge/convert.py` | recognising, loading and writing a tape |
| `src/tapeforge/output.py` | playing through PipeWire |
| `src/tapeforge/update.py` | updating from the latest release |
| `src/tapeforge/cli.py`, `ui/` | the command line and the window |
| `src/tapeforge/guide/` | the User Guide and its pictures |
| `tools/screenshots.py` | takes the pictures again, after a change to the window |

To add a format, write a function that recognises it and one that returns a
`Signal`, add it to `FORMATS`, and add its computer to `machines.py` and
`docs/computers.md`. A test checks that the document matches.

## Tests

    python3 -m pytest
    WINDOW_TESTS=1 python3 -m pytest tests/test_window.py
    AUDIO_TESTS=1 python3 -m pytest tests/test_output.py

The tests decode the audio with loaders of their own; many also do so after a
simulated cassette with hiss, wobble and lost treble. The window tests open on the
current display. The audio test plays to a silent sink of its own. How far each
format has been checked is in [docs/computers.md](docs/computers.md).

## Releasing

Set the version in `src/tapeforge/__init__.py`, add it to the releases in
`data/com.github.pclarke.TapeForge.metainfo.xml`, commit, then push a tag such as
`v0.1.0`. The release workflow runs the tests, builds the package and publishes it.
`packaging/build-deb.sh` builds the package by hand.

Installed copies update from the release marked as latest. They look for a tag of
the form `vX.Y.Z`, the package under the name `build-deb.sh` gives it, and `SHA256SUMS`.

## Licence

Tape Forge is released under the [MIT Licence](LICENSE).
