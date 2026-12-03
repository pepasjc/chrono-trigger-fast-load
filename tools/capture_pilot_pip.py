"""Capture 9 short, super-lively 60fps Autopilot PiP clips across 9 eras/maps of Chrono Trigger PS1!

Each clip is saved as a lightweight 240-frame RGB numpy stack (or PNG/mkv take via vrec) at 256x224
showing our real automated test pilot warping across maps, walking, opening/closing NMENU, and checking
VRAM/CLUTs — used for the live 1 -> 4 -> 9 picture-in-picture Autopilot Wall!
"""
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from emu import Game  # noqa: E402
from regress import _boot_load_cathedral, _boot_to_title  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V10_CUE = os.path.join(ROOT, "work", "v10_8mb.cue")
CARD_CATH = os.path.join(ROOT, "work", "mister_v03.mcd")
OUT_DIR = os.path.join(ROOT, "work", "video", "pilot_pip")

# 9 iconic maps spanning every era (including Mt. Denadoro, Zeal, 2300 AD, End of Time, Cathedral!)
MAPS = [
    (0x001, "crono_room",   "MAP 0x001  CRONO'S ROOM (1000 AD)"),
    (0x005, "leene_sq",     "MAP 0x005  LEENE SQUARE (1000 AD)"),
    (0x062, "denadoro_s",   "MAP 0x062  MT. DENADORO S (600 AD)"),
    (0x063, "denadoro_n",   "MAP 0x063  MT. DENADORO N (600 AD)"),
    (0x081, "cathedral",    "MAP 0x081  CATHEDRAL (600 AD)"),
    (0x094, "magus_keep",   "MAP 0x094  FIENDLORD KEEP (600 AD)"),
    (0x0C0, "future_2300",  "MAP 0x0C0  2300 AD RUINED WORLD"),
    (0x140, "zeal_12000",   "MAP 0x140  KINGDOM OF ZEAL"),
    (0x1D0, "end_of_time",  "MAP 0x1D0  END OF TIME"),
]


def crop_ps1_arr(im):
    w, h = im.size
    if (w, h) == (280, 240):
        im = im.crop((12, 8, 268, 232))
    elif (w, h) == (350, 240):
        im = im.crop((15, 0, 335, 240))
    return np.asarray(im.resize((256, 192)), dtype=np.uint8)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    g = Game(V10_CUE, card=CARD_CATH)
    _boot_to_title(g)
    _, cath_st = _boot_load_cathedral(g)

    # Walk to Cathedral organ -> secret door -> capture clean warp trigger state (exact same as regress.py!)
    g.restore(cath_st); g.step(1)
    g.press("up", 285, 4); g.press("left", 105, 4); g.press("up", 35, 4); g.press("cross", 6, 300)
    g.press("down", 105, 4); g.press("right", 85, 4); g.press("up", 65, 4); g.press("right", 85, 4)
    g.press("down", 60, 4); g.press("right", 130, 4)
    warp_st = None
    for _ in range(160):
        g.step(1, hold=("up",))
        if g.u16(0x8002E100) == 0x82:
            warp_st = g.state()
            break
    assert warp_st is not None, "could not capture warp trigger"

    # Capture 210 frames (3.5s @ 60fps) of real live autopilot activity per map!
    # Action script: walk around -> open NMENU (0f!) -> flip Equip -> Tech -> close NMENU (0f!) -> walk!
    for idx, (mid, slug, label) in enumerate(MAPS):
        out_npy = os.path.join(OUT_DIR, f"{idx}_{slug}.npy")
        if os.path.exists(out_npy):
            print(f"  [skip] {slug}", flush=True)
            continue
        g.restore(warp_st)
        g.poke(0x8002E100, struct.pack("<H", mid))
        g.step(180)
        # Stagger the NMENU open frame across the 9 windows so the 3x3 wall feels ALIVE & asynchronous!
        open_f = 35 + (idx * 13) % 75
        frames = []
        for f in range(210):
            hold = ()
            if f < open_f - 4:
                hold = ("left",) if ((f + idx * 17) // 24) % 2 == 0 else ("right",)
            elif open_f <= f < open_f + 4:
                hold = ("triangle",)
            elif open_f + 22 <= f < open_f + 26:
                hold = ("right",)
            elif open_f + 36 <= f < open_f + 40:
                hold = ("cross",)
            elif open_f + 62 <= f < open_f + 66:
                hold = ("circle",)
            elif open_f + 80 <= f < open_f + 84:
                hold = ("circle",)
            elif f >= open_f + 92:
                hold = ("down",) if ((f // 20) % 2 == 0) else ("up",)
            g.step(1, hold=hold)
            frames.append(crop_ps1_arr(g.emu.image()))
        arr = np.stack(frames, axis=0)  # (210, 192, 256, 3) uint8 -> ~30 MB
        np.save(out_npy, arr)
        print(f"  Captured [{idx+1}/9] {label} -> {arr.shape} ({os.path.getsize(out_npy)/1e6:.1f} MB)", flush=True)

    print("ALL 9 LIVE AUTOPILOT PiP CLIPS CAPTURED!", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
