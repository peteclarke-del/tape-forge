# Computers and tape images

The second column is the name to give `--machine`. `tapeforge computers` prints
the same list without the load commands.

| Computer | Name | Files | To load |
| --- | --- | --- | --- |
| Acorn Electron | `electron` | `.uef` `.csw` | CHAIN "" (type *TAPE first if a disc system is fitted) |
| BBC Micro | `bbc` | `.uef` `.csw` | CHAIN "" (type *TAPE first if a disc system is fitted) |
| Acorn Atom | `atom` | `.uef` `.csw` `.tap` `.atm` | LOAD "name" then RUN, or *RUN "name" for machine code |
| Amstrad CPC | `cpc` | `.tzx` `.cdt` `.tsx` `.csw` | RUN" (type \|TAPE first if a disc drive is fitted) |
| APF Imagination Machine | `apf` | `.cpf` `.apt` `.cas` | CLOAD |
| Apogee BK-01 | `apogee` | `.rk` `.rkr` `.rku` `.rk8` `.rks` `.rko` `.rka` `.rkm` `.rkp` `.gam` `.g16` `.pki` | I in the monitor, or the load command of the ROM |
| Atari 400/800, XL and XE | `atari8` | `.cas` | hold START (and OPTION on an XL or XE) while switching on, press PLAY, then RETURN |
| Atari 2600 with Supercharger | `a2600` | `.a26` `.bin` | switch on, then press PLAY |
| Camputers Lynx 48K | `lynx48` | `.tap` | LOAD "name", or MLOAD "name" for machine code |
| Camputers Lynx 96K and 128K | `lynx128` | `.tap` | LOAD "name", or MLOAD "name" for machine code |
| Canon X-07 | `x07` | `.k7` `.cas` `.lst` | CLOAD |
| Colour Genie | `genie` | `.cas` | CLOAD, or SYSTEM and the name for machine code |
| Commodore 64 and 128 | `c64` | `.tap` `.t64` `.p00` `.p01` `.prg` | SHIFT + RUN/STOP |
| Commodore 16 and Plus/4 | `c16` | `.tap` `.t64` `.p00` `.p01` `.prg` | SHIFT + RUN/STOP |
| Commodore PET | `pet` | `.tap` `.t64` `.p00` `.p01` `.prg` | SHIFT + RUN/STOP |
| Commodore VIC-20 | `vic20` | `.tap` `.t64` `.p00` `.p01` `.prg` | SHIFT + RUN/STOP |
| Dragon 32 and 64 | `dragon` | `.cas` `.c10` `.k7` | CLOAD, or CLOADM then EXEC for machine code |
| Enterprise 64 and 128 | `enterprise` | `.tap` | START, or press F1 |
| Exidy Sorcerer | `sorcerer` | `.tape` | CLOAD, or LO in the monitor |
| Fujitsu FM-7 | `fm7` | `.t77` | RUN "CAS0:", or LOADM "CAS0:",,R for machine code |
| Galaksija | `galaksija` | `.gtp` | OLD, then RUN |
| Heathkit H8 and H88 | `h8` | `.h8t` | LOAD on the front panel or in the monitor |
| Hector and Interact | `hector` | `.k7` `.cin` `.for` | press the L key, or T from the start menu |
| Jupiter Ace | `ace` | `.tzx` `.cdt` `.tsx` `.csw` `.tap` | LOAD "name", or 0 0 BLOAD "name" for bytes |
| KC 85 and Z 1013 | `kc85` | `.tap` `.tp2` `.853` `.854` `.855` `.kcm` `.kcc` `.kcb` `.sss` | LOAD, or CLOAD in BASIC |
| KIM-1 | `kim1` | `.kim` `.kim1` | set the ID at 17F9, then run the loader at 1873 |
| Lviv PC-01 | `lviv` | `.lvt` `.lvr` `.lv0` `.lv1` `.lv2` `.lv3` | BLOAD, or CLOAD for BASIC |
| Mattel Aquarius | `aquarius` | `.caq` | CLOAD, and CLOAD* for its data part |
| MicroBee | `microbee` | `.tap` | CLOAD, or press M in the monitor |
| Mikrosha | `mikrosha` | `.rk` `.rkr` `.rku` `.rk8` `.rks` `.rko` `.rka` `.rkm` `.rkp` `.gam` `.g16` `.pki` | I in the monitor, or the load command of the ROM |
| MSX | `msx` | `.tzx` `.cdt` `.tsx` `.csw` `.cas` | RUN"CAS:", BLOAD"CAS:",R or CLOAD |
| NEC PC-6001 and PC-6601 | `pc6001` | `.p6` `.cas` | CLOAD, then RUN |
| NEC PC-8001 | `pc8001` | `.t88` `.cmt` `.cas` | CLOAD, or L in the monitor |
| NEC PC-8801 | `pc8801` | `.t88` `.cmt` `.cas` | LOAD "CAS:", or R in the monitor |
| Orao | `orao` | `.tap` | LMEM "" for machine code, or LOAD "" |
| Oric-1 and Atmos | `oric` | `.csw` `.tap` | CLOAD "" |
| Orion-128 | `orion` | `.rk` `.rkr` `.rku` `.rk8` `.rks` `.rko` `.rka` `.rkm` `.rkp` `.gam` `.g16` `.pki` | I in the monitor, or the load command of the ROM |
| Panasonic JR-200 | `jr200` | `.cjr` | LOAD, or MLOAD for machine code |
| Partner 01.01 | `partner` | `.rk` `.rkr` `.rku` `.rk8` `.rks` `.rko` `.rka` `.rkm` `.rkp` `.gam` `.g16` `.pki` | I in the monitor, or the load command of the ROM |
| Philips VG 5000 | `vg5000` | `.k7` | CLOAD |
| PMD 85 | `pmd85` | `.ptp` `.pmd` `.tap` | MGLD and the program number |
| Primo | `primo` | `.ptp` | LOAD |
| Radio-86RK | `rk86` | `.rk` `.rkr` `.rku` `.rk8` `.rks` `.rko` `.rka` `.rkm` `.rkp` `.gam` `.g16` `.pki` | I in the monitor, or the load command of the ROM |
| Samsung SPC-1000 | `spc1000` | `.cas` `.tap` | LOAD |
| Sanyo PHC-25 | `phc25` | `.phc` | CLOAD |
| Sega SC-3000 | `sc3000` | `.bit` | LOAD |
| Sharp MZ-80K, 80A, 700, 800, 1500 | `mz700` | `.mzf` `.mzt` `.m12` | LOAD in BASIC, or L in the monitor |
| Sharp MZ-80B and MZ-2000 | `mz80b` | `.mzf` `.mzt` `.m12` | LOAD in BASIC, or L in the monitor |
| Sharp X1 | `x1` | `.tap` | press C at the start menu |
| SOL-20 | `sol20` | `.svt` | GET, or XEQ to load and run |
| Sord M5 | `sordm5` | `.cas` | LOAD, or CHAIN "" to load and run |
| Specialist | `specialist` | `.rk` `.rkr` `.rku` `.rk8` `.rks` `.rko` `.rka` `.rkm` `.rkp` `.gam` `.g16` `.pki` | I in the monitor, or the load command of the ROM |
| Spectravideo SVI-318 and 328 | `svi` | `.cas` | CLOAD, or BLOAD "CAS:",R |
| Tandy Color Computer | `coco` | `.cas` `.c10` `.k7` | CLOAD, or CLOADM then EXEC for machine code |
| Tandy MC-10 | `mc10` | `.cas` `.c10` `.k7` | CLOAD, or CLOADM then EXEC for machine code |
| Thomson TO7, TO8 and TO9 | `to7` | `.k7` | RUN "", or LOADM "",,R for machine code |
| Thomson MO5 and MO6 | `mo5` | `.k5` `.k7` | RUN "", or LOADM "",,R for machine code |
| TRS-80 Model I, III and 4 | `trs80` | `.cas` | CLOAD, or SYSTEM and the name for machine code (Cass? L on a Model III) |
| UT-88 | `ut88` | `.rk` `.rkr` `.rku` `.rk8` `.rks` `.rko` `.rka` `.rkm` `.rkp` `.gam` `.g16` `.pki` | I in the monitor, or the load command of the ROM |
| Vector-06C and SKB VM | `sam` | `.rk` `.rkr` `.rku` `.rk8` `.rks` `.rko` `.rka` `.rkm` `.rkp` `.gam` `.g16` `.pki` | I in the monitor, or the load command of the ROM |
| Videoton TVC | `tvc` | `.cas` | LOAD, or press F1 |
| VTech Laser 110 to 310, VZ200 | `vz200` | `.cas` `.vz` `.cvz` | CLOAD, or CRUN to load and run |
| VTech Laser 350 to 750 | `vz700` | `.cas` `.vz` `.cvz` | CLOAD, or CRUN to load and run |
| ZX80 | `zx80` | `.o` `.80` | LOAD |
| ZX81 | `zx81` | `.tzx` `.cdt` `.tsx` `.csw` `.p` `.81` `.p81` | LOAD "" |
| ZX Spectrum | `spectrum` | `.tzx` `.cdt` `.tsx` `.csw` `.tap` | LOAD "" |

The load command is the usual one. A tape that needs another, such as a Commodore
machine code program, says so when it is opened.

## How a file is recognised

Most formats have a signature or a structure that proves what they are, whatever
the file is called. The rest are only consistent with a format, so the suffix or
the chosen computer has to agree. If a file suits more than one computer, the most
likely is used and a note names the others.

Some files need the computer to be chosen by hand:

- About a third of VIC-20 `.tap` images are marked as C64 ones. They play 12% slow
  unless the VIC-20 is chosen.
- Sharp MZ-80B and MZ-2000 images look the same as MZ-700 ones, but the tapes run
  faster.
- NEC PC-8801 `.cas` images look the same as PC-6001 and Canon X-07 ones.

## Program files

`.prg`, `.p00` and `.t64` files hold programs and no tape signal. They are recorded
as the computer's own `SAVE` would have done it, with the header and both copies of
the data. Wrong end addresses, common in `.t64` files, are put right.

ZX81 `.p`, ZX80 `.o`, Sharp `.mzf` and several others work in the same way.

## Limits

- Atari tapes with parts for a turbo recorder are recorded in full, but those parts
  need the same turbo hardware to load.
- A TRS-80 tape at 1500 baud loads only on a Model III or 4.
- TZX tapes that offer a choice of parts have all of them recorded in order.
- Disk and cartridge images are not supported, apart from Supercharger ones for the
  Atari 2600.

These have no support:

| Computer | Reason |
| --- | --- |
| Philips P2000T, Coleco Adam | They use special cassettes that an ordinary deck cannot record. |
| Commodore CBM-II, Goldstar FC-100, Panasonic JR-100, Tesla Ondra | Images exist, but there is no dependable description of the signal. |
| Apple II, Memotech MTX, Nascom, Tandy 100, TI-99 | No common tape image format was found; most are kept as WAV files. |

## How each format was checked

The recordings were compared with those of MAME's `castool`, pulse by pulse or bit by
bit, where it knows the format.

| Checked with | Formats |
| --- | --- |
| Real tape images, against `castool` | Aquarius, Color Computer, FM-7, Galaksija, Jupiter Ace, Lynx, MO5, Oric, Primo, Sharp X1, Sord M5, SVI, TO7, TRS-80, TVC, ZX80, ZX81 |
| Made-up files, against `castool` | APF, Hector, KC 85, KIM-1, MicroBee, PMD 85, RK family, SC-3000, SOL-20, SPC-1000, Supercharger, VG 5000, X-07 |
| Real tape images, with a separate decoder | Atari, Atom, Commodore, CPC, Electron and BBC, MSX, Sharp MZ, Spectrum |
| Made-up files, with a separate decoder | JR-200 |
| Against `castool`, matching apart from the ends or fine timing | Colour Genie, Enterprise, H8, Lviv, Orao, PHC-25, Sorcerer, VTech |
| Real tape images read without fault, but the signal not checked independently | NEC |

Recordings for the MSX and the Spectrum have also been loaded in the openMSX and Fuse
emulators. No format has yet been proved on a real deck and computer.
