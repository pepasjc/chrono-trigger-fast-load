"""Headless emulator regression for Chrono Trigger (Japan, SLPS-02430) Fast Load Patch.

  python tools/test_jp.py --2mb     Beetle PSX (2 MB): boot cards, title, New Game -> Crono's
                                    bedroom, native Japanese NMENU (Main/Equip/Item/Tech/Config),
                                    clean close, and SELECT fallback to original TOSE MENU.BIN
  python tools/test_jp.py --8mb     SwanStation (8 MB): RAM8 mega-cache activation, title screen,
                                    and New Game -> Crono's bedroom
"""
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
from emu import Game  # noqa: E402

RES_PACK = 0x801FAB00
RES_MAGIC = 0x52455333
NMENU_AT = 0x801E4000
NMENU_MAGIC = 0x4E4D454E
R8_MAGIC_AT = 0x80200000
R8_MAGIC = 0x384D4152

JP_OVL_STATE = 0x800A1F50   # 4 = KOK.BIN, 8 = MENU.BIN
JP_MAP_ID = 0x8002E100      # 0x1F0 = 1000 AD flyover, 0x10F -> 0x002 = Crono's bedroom


def _boot_to_bedroom(g):
    """Boot past BIOS + Card 1 + Card 2 -> Title -> New Game -> Crono's bedroom (map=0x10f)."""
    g.step(1530)
    # Skip Square logo / intro FMV to Title menu
    for i in range(30):
        g.step(30)
        if i in (6, 10, 14, 18, 22, 26):
            g.press("start", 6, 20)
    # Title menu defaults to Slot 1 -> Up to New Game -> Circle
    g.press("up", 6, 20)
    g.press("circle", 6, 520)
    # Battle Mode (ACTIVE) -> Circle -> Name Entry (クロノ) -> Start
    g.press("circle", 8, 180)
    g.press("start", 8, 120)
    # Wait for 1000 AD flyover (0x1f0) -> Crono's bedroom (0x10f, KOK ovl=4)
    saw_flyover = False
    for step in range(90):
        g.step(60)
        ovl = g.u32(JP_OVL_STATE)
        mp = g.u16(JP_MAP_ID)
        if not saw_flyover and mp == 0x1F0:
            saw_flyover = True
        elif not saw_flyover and step % 3 == 0:
            g.press("start", 6, 10)
        elif saw_flyover and mp != 0x1F0 and ovl == 4:
            break


def _nonblack_fraction(img):
    arr = np.asarray(img.convert("RGB"))
    return float(((arr > 12).any(axis=2)).mean())


def run_2mb():
    errs = []
    g = Game(paths.OUT_JP)
    _boot_to_bedroom(g)

    res_magic = g.u32(RES_PACK)
    nmenu_magic = g.u32(NMENU_AT)
    map_id = g.u16(JP_MAP_ID)
    ovl = g.u32(JP_OVL_STATE)
    print(f"  bedroom: map=0x{map_id:03x} ovl={ovl} res=0x{res_magic:08x} nmenu=0x{nmenu_magic:08x}", flush=True)
    if res_magic != RES_MAGIC:
        errs.append(f"RES_PACK magic mismatch: 0x{res_magic:08x}")
    if nmenu_magic != NMENU_MAGIC:
        errs.append(f"NMENU magic mismatch: 0x{nmenu_magic:08x}")
    if map_id != 0x10F or ovl != 4:
        errs.append(f"did not reach Crono's bedroom (map=0x{map_id:03x}, ovl={ovl})")
        return errs

    # Advance Mom's wake-up dialog and animation so Triangle opens NMENU
    for _ in range(45):
        g.press("circle", 6, 30)
    g.step(420)
    before_img = g.emu.image().copy()
    if _nonblack_fraction(before_img) < 0.25:
        errs.append("bedroom frame unexpectedly dark before opening NMENU")

    # Open native Japanese NMENU with Triangle
    g.press("triangle", 8, 40)
    main_img = g.emu.image().copy()
    if main_img.tobytes() == before_img.tobytes():
        errs.append("Triangle did not open JP NMENU")
    if _nonblack_fraction(main_img) < 0.25:
        errs.append("JP NMENU main screen unexpectedly dark")

    # Exercise Equip, Item, Tech, and Config submenus without crashing
    g.press("circle", 6, 20)      # Equip (character select)
    g.press("circle", 6, 20)      # Equip (Crono)
    g.press("cross", 6, 15)
    g.press("cross", 6, 15)
    g.press("right", 6, 15)
    g.press("circle", 6, 20)      # Item
    g.press("cross", 6, 15)
    g.press("right", 6, 15)
    g.press("circle", 6, 20)      # Tech
    g.press("cross", 6, 15)
    g.press("right", 6, 15)
    g.press("circle", 6, 20)      # Config
    g.press("cross", 6, 15)
    g.press("cross", 6, 30)       # Close NMENU back to bedroom

    after_img = g.emu.image().copy()
    if _nonblack_fraction(after_img) < 0.25:
        errs.append("bedroom frame unexpectedly dark after closing JP NMENU")
    if g.u16(JP_MAP_ID) != 0x002 or g.u32(JP_OVL_STATE) != 4:
        errs.append(f"bedroom state corrupted after NMENU close (map=0x{g.u16(JP_MAP_ID):03x}, ovl={g.u32(JP_OVL_STATE)})")

    # Verify SELECT fallback from NMENU loads original TOSE MENU.BIN (ovl=8)
    g.press("triangle", 8, 30)
    g.press("select", 8, 30)
    fell_back = False
    for _ in range(30):
        g.step(30)
        if g.u32(JP_OVL_STATE) == 8:
            fell_back = True
            break
    print(f"  SELECT fallback ovl={g.u32(JP_OVL_STATE)} ok={fell_back}", flush=True)
    if not fell_back:
        errs.append(f"SELECT fallback did not load TOSE MENU.BIN (ovl={g.u32(JP_OVL_STATE)})")
    return errs


def run_8mb():
    errs = []
    g = Game(paths.OUT_JP)
    if g._ram_mask < 0x7FFFFF:
        return ["SwanStation did not expose 8 MB RAM"]
    _boot_to_bedroom(g)

    res_magic = g.u32(RES_PACK)
    nmenu_magic = g.u32(NMENU_AT)
    r8_magic = g.u32(R8_MAGIC_AT)
    map_id = g.u16(JP_MAP_ID)
    ovl = g.u32(JP_OVL_STATE)
    print(
        f"  8mb bedroom: map=0x{map_id:03x} ovl={ovl} res=0x{res_magic:08x} "
        f"nmenu=0x{nmenu_magic:08x} ram8=0x{r8_magic:08x}",
        flush=True,
    )
    if res_magic != RES_MAGIC:
        errs.append(f"RES_PACK magic mismatch: 0x{res_magic:08x}")
    if nmenu_magic != NMENU_MAGIC:
        errs.append(f"NMENU magic mismatch: 0x{nmenu_magic:08x}")
    if r8_magic != R8_MAGIC:
        errs.append(f"RAM8 magic mismatch at 0x80200000: 0x{r8_magic:08x}")
    if map_id != 0x10F or ovl != 4:
        errs.append(f"did not reach Crono's bedroom in 8 MB mode (map=0x{map_id:03x}, ovl={ovl})")
    return errs


def main():
    ram8 = "--8mb" in sys.argv
    if ram8 and os.environ.get("CORE") != "swanstation":
        env = dict(os.environ, CORE="swanstation")
        res = os.path.join(str(paths.WORK), "test_jp_8mb.result")
        if os.path.exists(res):
            os.remove(res)
        env["REGRESS_RESULT"] = res
        subprocess.call([sys.executable, os.path.abspath(__file__), "--8mb"], env=env)
        n = int(open(res).read()) if os.path.exists(res) else 1
        print("JP-8MB SUMMARY: %s" % ("ALL PASSED" if not n else "%d FAILED" % n), flush=True)
        os._exit(1 if n else 0)

    errs = run_8mb() if ram8 else run_2mb()
    tag = "JP-8MB" if ram8 else "JP-2MB"
    for e in errs:
        print("  [FAIL]", e, flush=True)
    if os.environ.get("REGRESS_RESULT"):
        with open(os.environ["REGRESS_RESULT"], "w") as f:
            f.write(str(len(errs)))
    print(f"{tag} SUMMARY: %s" % ("ALL PASSED" if not errs else "%d FAILED" % len(errs)), flush=True)
    sys.stdout.flush()
    os._exit(1 if errs else 0)


if __name__ == "__main__":
    main()
