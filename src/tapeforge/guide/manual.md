# Tape Forge User Guide

The same guide opens in the window: choose User Guide in the main menu, or press F1. The
pictures use made-up tapes.

## Getting Started

Tape Forge turns a tape image for an 8-bit computer into sound that a real cassette can hold
and the real computer can load. The sound is saved as a WAV file, or played straight into a
cassette deck or the computer itself.

![The window before a tape is chosen](images/empty.png)

### The first tape

1. Choose a tape image: press the folder button, press Ctrl+O, or drop a file on the window.
2. Check that the right computer was found.
3. Press **Save WAV** for a file to record later, or **Play to Deck** to record it now.

The rest of the settings are right for most tapes. If the deck has not been used with Tape Forge
before, read Making a Cassette first. To do without a cassette, read Playing to the Computer.

### The window

| Page | What it is for |
| --- | --- |
| Tape | The tape image, the computer it is for, and what is on it. |
| Sound | The shape and loudness of the recording, and the silence around it. |
| Output | What the tape is played to, where it is connected, and how loud. |

The two buttons at the bottom stay in reach from every page. The line under them names the tape,
or says what is wrong with it.

## The Tape Page

![A ZX Spectrum tape, with its length, load command and contents](images/tape.png)

### The computer

The computer is found from the image where possible, and the box changes to show it. Choose
another to override it, or "From the tape image" to go back. Open the list and type to search it.

![The computer list, searched for Commodore](images/computers.png)

Some images do not say enough to be sure. The most likely computer is chosen, and the notes name
the others.

### What was found

| Row | What it shows |
| --- | --- |
| Length | The running time, with the silence at each end, and the shortest common cassette with a side long enough. |
| To load it | What to type or press on the real computer. |
| Contents | How many parts the tape has. Click it to list them. |
| Notes | Anything unusual, such as a damaged part or a turbo loader. |

![The contents of a tape: each part, and when it starts](images/contents.png)

### Settings for some tapes only

These rows appear when the tape has a use for them.

| Setting | When it appears |
| --- | --- |
| Television standard | For a Commodore. PAL and NTSC models run at different speeds, and so their tapes do. It is PAL if the image does not say. |
| Baud rate | For MSX, TRS-80 and NEC images that leave it open. The usual rate comes first. |
| Gap where the tape should stop | For games that ask for the tape to be stopped between parts. It is how long you get to press pause. |

![A Commodore program, with the television standard to choose](images/commodore.png)

### When a file is refused

The line at the bottom says why, and the buttons stay grey. The usual reasons are a ZIP file that
has not been unpacked, a damaged image, or a computer that cannot load that kind of tape.

![A Spectrum tape refused because the Commodore 64 was chosen](images/refused.png)

## The Sound Page

![The Sound page](images/sound.png)

| Setting | What it does |
| --- | --- |
| Volume | Sets how loud the WAV is, as a percentage of the most it can hold. 80 leaves room for the sound card's own filters. |
| Wave | Chooses square or sine. "Best for the computer" picks the shape that its loader copes with best. |
| Sample rate | Applies to saved files. 44.1 kHz is enough for every format. |
| Invert the signal | Swaps high and low, for a deck or lead that does the same. |
| Speed | Makes up for a deck that runs fast or slow. 102 makes the recording 2% quicker. |
| Silence before | Lets the plastic leader of the cassette go past the head. |
| Silence after | Leaves a gap before whatever comes next. |

## The Output Page

![The Output page, with a USB sound card connected](images/output.png)

### Playing to

Choose a cassette deck, or the computer itself. The button at the bottom and the instructions change
to suit.

### Connected to

Choose the output that the deck or computer is plugged into. Headphone, line and Bluetooth outputs
are listed; speakers and HDMI are not. A USB sound card or a Bluetooth receiver appears once it is
connected.

### Set the best level

The output is turned up to 0 dB, the loudest it goes without distortion, while the tape plays. The
old volume is put back afterwards, even if you press Stop. Switch it off for a recorder that has
only a microphone socket, or a computer that finds it too loud, and set the volume yourself.

### Level tone

**Play Tone** plays a minute of steady tone with the pitch and loudness of the tape. Set the deck's
recording level by it. A tape has to be open first. A computer has no use for it, so it is hidden
when playing to one.

## Making a Cassette

![The sound card's output goes to the deck's line input](images/connections.svg)

1. Connect a USB sound card or the headphone socket to the deck's line input. Take off any
   headphones: the output goes to full volume.
2. Put in a normal (type I) cassette. Turn off Dolby and tone controls on the deck, and any sound
   effects on the PC.
3. On the Output page, choose the output and press **Play Tone**. Set the deck's recording level so
   that the meters sit at about 0 dB. Some recorders set their own level.
4. Rewind the cassette, start the deck recording, then press **Play to Deck**.
5. Stop the deck when the window says so.

![A tape playing, with the time and the part that has been reached](images/playing.png)

![The end of a recording, with the load command](images/played.png)

### Other programs

Their sounds are recorded too if they use the same output, so keep notifications on another one. A
USB sound card kept for the deck is ideal.

### A recorder with only a microphone socket

Use a lead with an attenuator. Without one, switch off Set the best level and turn Volume down to
about 20.

### Recording a saved WAV

Any program can play it. Do not turn it into an MP3, which is made for ears and not for loaders.

![A saved recording, with a button that opens its folder](images/saved.png)

## Playing to the Computer

The sound that goes to a deck is what a computer expects from its tape input, so the cassette can be
left out.

![Two ways in: the cassette socket, or a cassette adapter in the recorder](images/direct.svg)

1. Connect the PC to the computer in the way the table below gives. Take off any headphones: the output
   goes to full volume.
2. On the Output page, set Playing to to "The computer itself", and choose the output.
3. Press **Play to Computer**. The window says what to type.
4. Start the computer loading. Once it is waiting for the tape, press **Play**.

![The Output page, set to play to the computer](images/computer.png)

![What to type before the tape is played](images/start.png)

### How to connect each computer

| Computer | Connection |
| --- | --- |
| Most, such as the Spectrum, BBC, Electron, MSX, Oric and Dragon | A lead to the cassette or EAR socket. Many are DIN sockets, so check the pins. |
| Built-in recorder, such as the Amstrad CPC 464 and Sharp X1 | A cassette adapter in the recorder, the kind made for car stereos. |
| Commodore 64, 16, Plus/4, VIC-20 and PET | A cassette adapter in the Datasette. |
| Atari 400/800, XL and XE | A cassette adapter in the Atari recorder, which does the decoding. |
| Thomson TO7 and MO5 | A cassette adapter in the Thomson recorder. |
| Atari 2600 | The Supercharger's own lead, straight into the output. |

The Output page gives the connection for the tape that is open.

Never connect sound straight to the tape port of a Commodore, Atari or Thomson. It expects a digital
signal from its own recorder.

### Bluetooth

Pair a Bluetooth receiver with a line output, or a Bluetooth cassette adapter, in the desktop's
settings. It is then listed on the Output page.

The compression that Bluetooth uses does no harm: tapes at normal speed, and turbo loaders at three
times that, were read back without a fault after it. A break in the link is another matter, as it spoils
the tape. Keep the receiver close, and use a lead if loads fail now and then. No Bluetooth receiver has
been tried yet.

### Tapes that stop between parts

The computer needs time to deal with one part before the next arrives. If a game asks for the tape to be
stopped, make the gap on the Tape page long enough for that.

## If It Will Not Load

Try these in order. The heads, the deck's speed and the recording level only matter for a cassette.

1. Change the playback volume. Start at about two thirds, and try either side. When playing to the
   computer, switch off Set the best level and use Volume on the Sound page.
2. Clean the heads, and check that the deck and the computer's recorder agree on the head angle. If
   the tape sounds dull in one of them, they do not.
3. Switch on Invert the signal. A Commodore times falling edges only, so a deck or lead that flips
   the signal can stop it loading.
4. Check the computer. Many VIC-20 images are marked as C64 ones, and play 12% slow unless the
   VIC-20 is chosen. A Sharp MZ-80B or MZ-2000 must always be chosen, as its images look like MZ-700
   ones.
5. For a Commodore, check the television standard.
6. Correct the speed of the deck.
7. Go back to the usual baud rate. The quicker ones need a good cassette.
8. Record it again at another level. Too high distorts, and too low is lost in the hiss.

## Computers

Every computer is listed with its files and its load command. In the repository the list is
[Computers and tape images](../../../docs/computers.md).

### Program files

A `.prg`, `.p00` or `.t64` file holds programs and no tape signal. It is recorded as the computer's
own `SAVE` would have done it. ZX81 `.p`, ZX80 `.o`, Sharp `.mzf` and several others work in the
same way.

### Turbo loaders

A tape image keeps its own loader and timing, and is recorded as it stands. The exception is an
Atari tape for a turbo recorder, which needs the same recorder to load.

## The Command Line

`tapeforge` does everything that the window does. From the source tree, use `./run.sh` in its place.

| Command | What it does |
| --- | --- |
| `tapeforge info game.tzx` | Shows the computer, length, notes and contents. |
| `tapeforge convert game.uef` | Writes `game.wav` beside the image. |
| `tapeforge convert -o wavs/ *.tap` | Converts several tapes into a folder. |
| `tapeforge convert -m vic20 game.tap` | Chooses the computer. |
| `tapeforge computers` | Lists the computers, their names for `-m`, and their files. |
| `tapeforge outputs` | Lists where a deck or a computer can be connected. |
| `tapeforge play --tone -d usb game.uef` | Plays the level tone for that tape. |
| `tapeforge play -d usb game.uef` | Plays the tape into the deck. |
| `tapeforge play --to computer game.tap` | Says how to connect and load, waits for Enter, then plays. |
| `tapeforge update` | Installs the newest version; with `--check` it only looks. |

`tapeforge convert --help` and `tapeforge play --help` list every option.

## Updating

![The About window with an update to install](images/update.png)

Open About Tape Forge from the main menu and press Check for Application Updates. Nothing is
sent to GitHub until you do.

1. If there is a newer version, press the Update button. A question shows what is new in it.
2. Press Download and Install. The package is checked against the checksum published with it.
3. Enter your password when the system asks for it.
4. Press Restart Tape Forge.

You can close the About window meanwhile. Stop ends the download, but not an installation that has begun.
An update cannot be installed while a tape is being recorded or played.

If the system cannot install the package, the message gives a command to do it in a terminal. A copy that
was not installed from the package opens the release page instead.

## Keyboard Shortcuts

| Keys | Action |
| --- | --- |
| `Ctrl+O` | Open a tape image |
| `F1` | User Guide |
| `F10` | Main menu |
| `Ctrl+Q` | Close the window; a recording in progress is stopped first |
