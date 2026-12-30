"""Every tape format: how to know it, read it, and which computers it is for."""

from dataclasses import dataclass
from typing import Callable

from . import (atari, cas, cbmprg, cbmtap, csw, kansas, oric, phase, recorded, sharp, sinclair, tandy, thomson,
               tzx, uef, widths, zxtap)


@dataclass(frozen=True)
class Format:
    name: str
    matches: Callable  # takes the data
    read: Callable  # takes the data and Options; gives a Signal, the machine if the file says, and a title
    machines: tuple  # the first is the default
    suffixes: tuple
    certain: bool = True  # the content alone proves it; otherwise the suffix or the choice of computer must agree
    bauds: tuple = ()  # to choose from, the usual one first

    @property
    def checked(self):
        return self.matches is not _any


def _any(data):
    return True


def _either(*tests):
    return lambda data: any(test(data) for test in tests)


COMMODORES = ("c64", "vic20", "c16", "pet")
RK_MACHINES = ("rk86", "apogee", "mikrosha", "orion", "partner", "specialist", "ut88", "sam")

FORMATS = (
    Format("UEF", uef.matches, uef.read, ("bbc", "electron", "atom"), (".uef",)),
    Format("TZX", tzx.matches, tzx.read, ("spectrum", "cpc", "msx", "zx81", "ace"), (".tzx", ".cdt", ".tsx")),
    Format("Commodore TAP", cbmtap.matches, cbmtap.read, COMMODORES, (".tap",)),
    Format("CSW", csw.matches, csw.read,
           ("spectrum", "cpc", "bbc", "electron", "atom", "msx", "zx81", "ace", "oric"), (".csw",)),
    Format("MSX CAS", cas.matches, cas.read, ("msx",), (".cas",), bauds=(1200, 2400)),
    Format("Atari CAS", atari.matches, atari.read, ("atari8",), (".cas",)),
    Format("Oric TAP", oric.matches, oric.read, ("oric",), (".tap",)),
    Format("KC TAP", widths.is_kc_tap, widths.read_kc, ("kc85",), (".tap", ".tp2", ".853", ".854", ".855")),
    Format("FM-7 T77", recorded.is_t77, recorded.read_t77, ("fm7",), (".t77",)),
    Format("Sharp X1 TAP", recorded.is_x1, recorded.read_x1, ("x1",), (".tap",)),
    Format("Enterprise TAP", recorded.is_enterprise, recorded.read_enterprise, ("enterprise",), (".tap",)),
    Format("T88", kansas.is_t88, kansas.read_t88, ("pc8801", "pc8001"), (".t88",)),
    Format("Sord M5 CAS", kansas.is_sord, kansas.read_sord, ("sordm5",), (".cas",)),
    Format("MicroBee TAP", kansas.is_microbee, kansas.read_microbee, ("microbee",), (".tap",)),
    Format("KIM-1", kansas.is_kim, kansas.read_kim, ("kim1",), (".kim", ".kim1")),
    Format("Lviv LVT", kansas.is_lviv, kansas.read_lviv, ("lviv",), (".lvt", ".lvr", ".lv0", ".lv1", ".lv2", ".lv3")),
    Format("Aquarius CAQ", kansas.is_aquarius, kansas.read_aquarius, ("aquarius",), (".caq",)),
    Format("PHC-25", kansas.is_phc25, kansas.read_phc25, ("phc25",), (".phc",)),
    Format("SPC-1000 CAS", widths.is_spc_packed, widths.read_spc, ("spc1000",), (".cas",)),
    Format("VG 5000 K7", widths.is_vg5000, widths.read_vg5000, ("vg5000",), (".k7",)),
    Format("VTech CAS", widths.is_vtech, widths.read_vtech, ("vz200", "vz700"), (".cas",)),
    Format("VZ", widths.is_vz, widths.read_vz, ("vz200", "vz700"), (".vz", ".cvz")),
    Format("SVI CAS", widths.is_svi, widths.read_svi, ("svi",), (".cas",)),
    Format("JR-200 CJR", phase.is_jr200, phase.read_jr200, ("jr200",), (".cjr",)),
    Format("SOL-20 SVT", phase.is_svt, phase.read_svt, ("sol20",), (".svt",)),
    Format("PMD 85", phase.is_pmd, phase.read_pmd, ("pmd85",), (".ptp", ".pmd", ".tap")),
    Format("TO7 K7", thomson.matches, thomson.read, ("to7",), (".k7",)),
    Format("MO5 K7", phase.is_mo5, phase.read_mo5, ("mo5",), (".k5", ".k7")),
    Format("Color Computer CAS", tandy.is_coco, tandy.read_coco, ("coco", "dragon", "mc10"), (".cas", ".c10", ".k7")),
    Format("TRS-80 CAS", tandy.is_trs80, tandy.read_trs80, ("trs80",), (".cas",), bauds=(500, 250)),
    Format("Orao TAP", widths.is_orao, widths.read_orao, ("orao",), (".tap",)),
    Format("T64", cbmprg.is_t64, cbmprg.read, COMMODORES, (".t64",)),
    Format("P00", cbmprg.is_p00, cbmprg.read, COMMODORES, (".p00", ".p01")),
    Format("Jupiter Ace TAP", sinclair.is_ace, sinclair.read_ace, ("ace",), (".tap",)),
    Format("Spectrum TAP", zxtap.matches, zxtap.read, ("spectrum",), (".tap",)),
    # From here on the content is only consistent with the format.
    Format("NEC tape", kansas.is_d3, kansas.read_pc6001, ("pc6001",), (".p6", ".cas"), False, (1200, 600)),
    Format("NEC CMT", kansas.is_cmt, kansas.read_cmt, ("pc8801", "pc8001"), (".cmt", ".cas"), False, (1200, 600)),
    Format("Galaksija GTP", widths.is_galaksija, widths.read_galaksija, ("galaksija",), (".gtp",), False),
    Format("Atom TAP", kansas.is_atom, kansas.read_atom, ("atom",), (".tap", ".atm"), False),
    Format("Lynx TAP", widths.is_lynx, widths.read_lynx, ("lynx48", "lynx128"), (".tap",), False),
    Format("SPC-1000 TAP", widths.is_spc, widths.read_spc, ("spc1000",), (".tap",), False),
    Format("SC-3000 BIT", kansas.is_sega, kansas.read_sega, ("sc3000",), (".bit",), False),
    Format("Colour Genie CAS", phase.is_genie, phase.read_genie, ("genie",), (".cas",), False),
    Format("TVC CAS", widths.is_tvc, widths.read_tvc, ("tvc",), (".cas",), False),
    Format("APF tape", kansas.is_apf, kansas.read_apf, ("apf",), (".cpf", ".apt", ".cas"), False),
    Format("Primo PTP", widths.is_primo, widths.read_primo, ("primo",), (".ptp",), False),
    Format("Sharp MZ", sharp.matches, sharp.read, ("mz700", "mz80b"), (".mzf", ".mzt", ".m12"), False),
    Format("KC file", _either(widths.is_kcm, widths.is_kcc), widths.read_kc, ("kc85",),
           (".kcm", ".kcc", ".kcb"), False),
    Format("KC BASIC", _any, widths.read_kc, ("kc85",), (".sss",), False),
    Format("ZX81 P", _either(sinclair.is_zx81, sinclair.is_p81), sinclair.read_zx81, ("zx81",),
           (".p", ".81", ".p81"), False),
    Format("ZX80 O", sinclair.is_zx80, sinclair.read_zx80, ("zx80",), (".o", ".80"), False),
    Format("Hector K7", widths.is_hector, widths.read_hector, ("hector",), (".k7", ".cin", ".for"), False),
    Format("Supercharger", widths.is_supercharger, widths.read_supercharger, ("a2600",), (".a26", ".bin"), False),
    Format("X-07", kansas.is_d3, kansas.read_x07, ("x07",), (".k7", ".cas"), False),
    Format("X-07 listing", _any, kansas.read_x07, ("x07",), (".lst",), False),
    Format("Sorcerer tape", _any, phase.read_sorcerer, ("sorcerer",), (".tape",), False),
    Format("H8T", _any, kansas.read_h8, ("h8",), (".h8t",), False),
    Format("RK tape", _any, phase.read_rk, RK_MACHINES,
           (".rk", ".rkr", *phase.RK_SUFFIXES, ".gam", ".g16", ".pki"), False),
    Format("Commodore program", cbmprg.is_program, cbmprg.read, COMMODORES, (".prg",), False),
)
SUFFIXES = tuple(sorted({suffix for item in FORMATS for suffix in item.suffixes}))


def suffixes_for(machine):
    return list(dict.fromkeys(suffix for item in FORMATS if machine in item.machines for suffix in item.suffixes))
