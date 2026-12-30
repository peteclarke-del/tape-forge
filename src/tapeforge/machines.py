"""The computers, and what is particular to a cassette for each."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Machine:
    key: str
    name: str
    shape: str
    load: str
    clocks: tuple = ()  # Commodore tape timers in Hz: PAL, NTSC


_ACORN = 'CHAIN "" (type *TAPE first if a disc system is fitted)'
_SHARP_BASIC = "LOAD in BASIC, or L in the monitor"
_RK = "I in the monitor, or the load command of the ROM"
_COMMODORE = "SHIFT + RUN/STOP"

MACHINES = {
    m.key: m
    for m in (
        Machine("electron", "Acorn Electron", "sine", _ACORN),
        Machine("bbc", "BBC Micro", "sine", _ACORN),
        Machine("atom", "Acorn Atom", "sine", 'LOAD "name" then RUN, or *RUN "name" for machine code'),
        Machine("cpc", "Amstrad CPC", "square", 'RUN" (type |TAPE first if a disc drive is fitted)'),
        Machine("apf", "APF Imagination Machine", "square", "CLOAD"),
        Machine("apogee", "Apogee BK-01", "square", _RK),
        Machine("atari8", "Atari 400/800, XL and XE", "sine",
                "hold START (and OPTION on an XL or XE) while switching on, press PLAY, then RETURN"),
        Machine("a2600", "Atari 2600 with Supercharger", "sine", "switch on, then press PLAY"),
        Machine("lynx48", "Camputers Lynx 48K", "square", 'LOAD "name", or MLOAD "name" for machine code'),
        Machine("lynx128", "Camputers Lynx 96K and 128K", "square",
                'LOAD "name", or MLOAD "name" for machine code'),
        Machine("x07", "Canon X-07", "square", "CLOAD"),
        Machine("genie", "Colour Genie", "square", "CLOAD, or SYSTEM and the name for machine code"),
        Machine("c64", "Commodore 64 and 128", "square", _COMMODORE, (985248, 1022730)),
        Machine("c16", "Commodore 16 and Plus/4", "square", _COMMODORE, (886724, 894886)),
        Machine("pet", "Commodore PET", "square", _COMMODORE, (1000000, 1000000)),
        Machine("vic20", "Commodore VIC-20", "square", _COMMODORE, (1108405, 1022727)),
        Machine("dragon", "Dragon 32 and 64", "sine", "CLOAD, or CLOADM then EXEC for machine code"),
        Machine("enterprise", "Enterprise 64 and 128", "square", "START, or press F1"),
        Machine("sorcerer", "Exidy Sorcerer", "square", "CLOAD, or LO in the monitor"),
        Machine("fm7", "Fujitsu FM-7", "square", 'RUN "CAS0:", or LOADM "CAS0:",,R for machine code'),
        Machine("galaksija", "Galaksija", "square", "OLD, then RUN"),
        Machine("h8", "Heathkit H8 and H88", "sine", "LOAD on the front panel or in the monitor"),
        Machine("hector", "Hector and Interact", "square", "press the L key, or T from the start menu"),
        Machine("ace", "Jupiter Ace", "square", 'LOAD "name", or 0 0 BLOAD "name" for bytes'),
        Machine("kc85", "KC 85 and Z 1013", "square", "LOAD, or CLOAD in BASIC"),
        Machine("kim1", "KIM-1", "square", "set the ID at 17F9, then run the loader at 1873"),
        Machine("lviv", "Lviv PC-01", "square", "BLOAD, or CLOAD for BASIC"),
        Machine("aquarius", "Mattel Aquarius", "sine", "CLOAD, and CLOAD* for its data part"),
        Machine("microbee", "MicroBee", "square", "CLOAD, or press M in the monitor"),
        Machine("mikrosha", "Mikrosha", "square", _RK),
        Machine("msx", "MSX", "sine", 'RUN"CAS:", BLOAD"CAS:",R or CLOAD'),
        Machine("pc6001", "NEC PC-6001 and PC-6601", "square", "CLOAD, then RUN"),
        Machine("pc8001", "NEC PC-8001", "square", "CLOAD, or L in the monitor"),
        Machine("pc8801", "NEC PC-8801", "square", 'LOAD "CAS:", or R in the monitor'),
        Machine("orao", "Orao", "square", 'LMEM "" for machine code, or LOAD ""'),
        Machine("oric", "Oric-1 and Atmos", "square", 'CLOAD ""'),
        Machine("orion", "Orion-128", "square", _RK),
        Machine("jr200", "Panasonic JR-200", "square", "LOAD, or MLOAD for machine code"),
        Machine("partner", "Partner 01.01", "square", _RK),
        Machine("vg5000", "Philips VG 5000", "square", "CLOAD"),
        Machine("pmd85", "PMD 85", "square", "MGLD and the program number"),
        Machine("primo", "Primo", "square", "LOAD"),
        Machine("rk86", "Radio-86RK", "square", _RK),
        Machine("spc1000", "Samsung SPC-1000", "square", "LOAD"),
        Machine("phc25", "Sanyo PHC-25", "square", "CLOAD"),
        Machine("sc3000", "Sega SC-3000", "sine", "LOAD"),
        Machine("mz700", "Sharp MZ-80K, 80A, 700, 800, 1500", "square", _SHARP_BASIC),
        Machine("mz80b", "Sharp MZ-80B and MZ-2000", "square", _SHARP_BASIC),
        Machine("x1", "Sharp X1", "square", "press C at the start menu"),
        Machine("sol20", "SOL-20", "square", "GET, or XEQ to load and run"),
        Machine("sordm5", "Sord M5", "sine", 'LOAD, or CHAIN "" to load and run'),
        Machine("specialist", "Specialist", "square", _RK),
        Machine("svi", "Spectravideo SVI-318 and 328", "square", 'CLOAD, or BLOAD "CAS:",R'),
        Machine("coco", "Tandy Color Computer", "sine", "CLOAD, or CLOADM then EXEC for machine code"),
        Machine("mc10", "Tandy MC-10", "sine", "CLOAD, or CLOADM then EXEC for machine code"),
        Machine("to7", "Thomson TO7, TO8 and TO9", "square", 'RUN "", or LOADM "",,R for machine code'),
        Machine("mo5", "Thomson MO5 and MO6", "square", 'RUN "", or LOADM "",,R for machine code'),
        Machine("trs80", "TRS-80 Model I, III and 4", "square",
                "CLOAD, or SYSTEM and the name for machine code (Cass? L on a Model III)"),
        Machine("ut88", "UT-88", "square", _RK),
        Machine("sam", "Vector-06C and SKB VM", "square", _RK),
        Machine("tvc", "Videoton TVC", "square", "LOAD, or press F1"),
        Machine("vz200", "VTech Laser 110 to 310, VZ200", "square", "CLOAD, or CRUN to load and run"),
        Machine("vz700", "VTech Laser 350 to 750", "square", "CLOAD, or CRUN to load and run"),
        Machine("zx80", "ZX80", "square", "LOAD"),
        Machine("zx81", "ZX81", "square", 'LOAD ""'),
        Machine("spectrum", "ZX Spectrum", "square", 'LOAD ""'),
    )
}

# How to play a tape straight into each one.
SOCKET = "Run a lead to its cassette or EAR socket."
OWN_RECORDER = ("Put a cassette adapter in its own recorder. Do not connect sound straight to the tape port, "
                "which expects a digital signal.")
BUILT_IN = "Put a cassette adapter in its built-in recorder, or run a lead to the cassette socket if it has none."
CONNECTIONS = {
    "a2600": "Plug the Supercharger's own lead into the output.",
    **dict.fromkeys(("c64", "c16", "vic20", "pet", "atari8", "to7", "mo5"), OWN_RECORDER),
    **dict.fromkeys(("cpc", "hector", "mz700", "mz80b", "spc1000", "x1"), BUILT_IN),
}


def connection(machine):
    return CONNECTIONS.get(machine.key, SOCKET)
