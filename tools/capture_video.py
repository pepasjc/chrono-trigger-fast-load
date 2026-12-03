"""Capture all lossless 60fps MKV + 44.1kHz WAV takes for the Chrono Trigger PS1 Fast Load v1.0 YouTube video.

Captures synced pairs (Original PS1 vs Fast Load v1.0) with frame-exact black-screen timing marks,
plus cold-boot Pepa Soft House cards + intro FMV (Chrono Trigger Main Theme), instant menu tour
with authentic native SPU SFX, and clean Chrono Trigger BGM + gameplay B-roll.
"""
import json
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vrec import RecGame  # noqa: E402
import bench  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG_CUE = os.path.join(ROOT, "work", "original.cue")
REL_BIN = os.path.join(ROOT, "work", "rel10", "Chrono Trigger (USA) [Fast Load v1.0].bin")
REL_CUE = os.path.join(ROOT, "work", "rel10", "Chrono Trigger (USA) [Fast Load v1.0].cue")
CARD = os.path.join(ROOT, "work", "card.mcd")
TAKES = os.path.join(ROOT, "work", "video", "takes")


def lum(g):
    if g.emu.frame is None:
        return 0.0
    return float(np.asarray(g.emu.image().convert("L").resize((32, 24))).mean())


def load_state(g, name, patch):
    g.restore(open(os.path.join(ROOT, "work", name + ".bin"), "rb").read())
    for a, b in patch:
        g.poke(a, b)
    if patch:
        # Original-disc savestates already have KOK/KAZ in RAM; apply the exact 8-byte
        # pre-fade pause hook that build.py puts into KOK.DZ / KAZ.DZ so NMENU runs at 0f!
        import hooks_build
        if g.u32(0x800C4A10) == 0x34A5E119:
            g.poke(0x800C4A10, hooks_build.j(0x80038588) + hooks_build.ins(0))
        if g.u32(0x800B0058) == 0x3C101F80:
            g.poke(0x800B0058, hooks_build.j(0x80038598) + hooks_build.ins(0))


def step_measure(g, n, hold_fn=None):
    """Step n frames, returning list of per-frame luminances for exact black-frame clock measurement."""
    lums = []
    for f in range(n):
        h = hold_fn(f) if hold_fn else ()
        g.step(1, hold=h)
        lums.append(lum(g))
    return lums


def find_black_end(lums, start_idx=0, thresh=2.0, min_black=3):
    """Find first black frame (>= start_idx) and first frame where screen recovers."""
    n = len(lums)
    b0 = None
    for i in range(start_idx, n):
        if lums[i] < thresh:
            if b0 is None:
                b0 = i
        else:
            if b0 is not None and (i - b0) >= min_black:
                return b0, i
            b0 = None
    if b0 is not None and (n - b0) >= min_black:
        return b0, n
    return None, None


def save_timing(take_dir, extra):
    p = os.path.join(take_dir, "take.json")
    d = json.load(open(p))
    d["timing"] = extra
    json.dump(d, open(p, "w"), indent=1)


def capture_boot_intro():
    d = os.path.join(TAKES, "boot_intro")
    if os.path.exists(os.path.join(d, "take.json")):
        print("skip boot_intro (exists)")
        return
    print("=== Capturing boot_intro (cold boot: Card 1 -> Card 2 -> Anime Intro + Main Theme) ===", flush=True)
    g = RecGame(REL_CUE, card=CARD)
    g.step(945)  # right before Card 1
    g.start(d)
    g.mark("start")
    # Record 5800 frames (~96.7s): Card 1 (155f) + Card 2 (270f) + Square logo + full Anime Intro FMV + Title!
    c1 = c2 = fmv = None
    for f in range(5800):
        g.step(1)
        m = lum(g)
        if c1 is None and m > 180:
            c1 = f
            g.mark("card1")
        elif c1 is not None and c2 is None and f > c1 + 130 and 20 < m < 100:
            c2 = f
            g.mark("card2")
        elif c2 is not None and fmv is None and f > c2 + 800 and m > 25:
            fmv = f
            g.mark("fmv")
    g.stop()


def capture_menu_one(pair_name, state_name, tag, walk_after=True):
    patch = bench.patch_of(REL_BIN) if tag == "v10" else ()
    cue = REL_CUE if tag == "v10" else ORIG_CUE
    d = os.path.join(TAKES, f"{pair_name}_{tag}")
    if os.path.exists(os.path.join(d, "take.json")):
        print(f"skip {pair_name}_{tag}")
        return
    print(f"=== Capturing {pair_name}_{tag} ({state_name}) ===", flush=True)
    g = RecGame(cue, card=CARD)
    load_state(g, state_name, patch)
    g.start(d)
    step_measure(g, 45)
    g.mark("open")
    open_lums = step_measure(g, 440, lambda f: ("triangle",) if f < 4 else ())
    ob0, ob1 = find_black_end(open_lums)
    open_black = (ob1 - ob0) if ob0 is not None else 0
    g.mark("close")
    def close_inp(f):
        if f < 4:
            return ("circle",)
        if walk_after and tag == "v10":
            if 20 <= f < 75:
                return ("right",)
            if 75 <= f < 135:
                return ("left",)
            if 135 <= f < 185:
                return ("down",)
            if 185 <= f < 235:
                return ("up",)
        return ()
    close_lums = step_measure(g, 420, close_inp)
    cb0, cb1 = find_black_end(close_lums)
    close_black = (cb1 - cb0) if cb0 is not None else 0
    g.stop()
    save_timing(d, dict(open_b0=ob0, open_b1=ob1, open_black=open_black,
                        close_b0=cb0, close_b1=cb1, close_black=close_black))
    print(f"  {pair_name}_{tag}: open_black={open_black}f ({ob0}..{ob1}), close_black={close_black}f ({cb0}..{cb1})", flush=True)


def capture_transition_one(pair_name, state_name, tag, frames, inp_fn, lead=20):
    patch = bench.patch_of(REL_BIN) if tag == "v10" else ()
    cue = REL_CUE if tag == "v10" else ORIG_CUE
    d = os.path.join(TAKES, f"{pair_name}_{tag}")
    if os.path.exists(os.path.join(d, "take.json")):
        print(f"skip {pair_name}_{tag}")
        return
    print(f"=== Capturing {pair_name}_{tag} ({state_name}) ===", flush=True)
    g = RecGame(cue, card=CARD)
    load_state(g, state_name, patch)
    g.start(d)
    step_measure(g, lead)
    g.mark("go")
    lums = step_measure(g, frames, inp_fn)
    b0, b1 = find_black_end(lums)
    black = (b1 - b0) if b0 is not None else 0
    g.stop()
    save_timing(d, dict(b0=b0, b1=b1, black=black))
    print(f"  {pair_name}_{tag}: black={black}f ({b0}..{b1})", flush=True)


def capture_warp_one(tag):
    patch = bench.patch_of(REL_BIN) if tag == "v10" else ()
    cue = REL_CUE if tag == "v10" else ORIG_CUE
    d = os.path.join(TAKES, f"warp_{tag}")
    if os.path.exists(os.path.join(d, "take.json")):
        print(f"skip warp_{tag}")
        return
    print(f"=== Capturing warp_{tag} (sv_03 Time Gate) ===", flush=True)
    g = RecGame(cue, card=CARD)
    load_state(g, "sv_03", patch)
    g.step(105, hold=("left",))
    g.start(d)
    step_measure(g, 15)
    g.mark("go")
    def inp(f):
        if f < 4:
            return ("cross",)
        if f in (60, 61, 62, 63, 120, 121, 122, 123, 180, 181, 182, 183):
            return ("cross",)
        return ()
    lums = step_measure(g, 720, inp)
    b0, b1 = find_black_end(lums)
    black = (b1 - b0) if b0 is not None else 0
    g.stop()
    save_timing(d, dict(b0=b0, b1=b1, black=black))
    print(f"  warp_{tag}: black={black}f ({b0}..{b1})", flush=True)


def capture_tour_v10():
    d = os.path.join(TAKES, "tour_v10")
    if os.path.exists(os.path.join(d, "take.json")):
        print("skip tour_v10")
        return
    print("=== Capturing tour_v10 (Instant NMENU feature showcase + SPU SFX) ===", flush=True)
    patch = bench.patch_of(REL_BIN)
    g = RecGame(REL_CUE, card=CARD)
    load_state(g, "sv_07", patch)
    # Give Crono slight HP chip so Aura Whirl Dual Tech heals visibly with chime!
    g.poke(0x80020203, bytes([0x90, 0x01]))  # Crono current HP = 400
    g.start(d)
    g.step(20)
    g.mark("open")
    g.press("triangle", 4, 24)  # Instant open! (MAIN popup, icon 0 = Char/Equip)
    # Browse main popup icons (0 -> 1 -> 2 -> 3 -> 4 -> 5 -> back to 0)
    g.mark("main_icons")
    for _ in range(5):
        g.press("right", 4, 12)
    for _ in range(5):
        g.press("left", 4, 12)
    # Enter EQUIP (icon 0 -> Cross -> Char Select -> Cross -> Crono EQUIP)
    g.mark("equip")
    g.press("cross", 4, 16)     # enter char select (Crono highlighted)
    g.press("cross", 4, 24)     # enter Crono EQUIP slot cursor
    g.press("cross", 4, 20)     # open Weapon list
    for _ in range(4):
        g.press("down", 4, 20)  # show green/red live previews + descriptions!
    g.press("cross", 4, 26)     # equip with authentic chime! (returns to slot cursor)
    g.press("down", 4, 18)      # Helm slot
    g.press("cross", 4, 20)     # open Helm list
    g.press("down", 4, 18)
    g.press("circle", 4, 16)    # close Helm list -> EQUIP slot cursor
    g.press("circle", 4, 16)    # exit EQUIP -> Char Select
    g.press("circle", 4, 18)    # exit Char Select -> back to MAIN popup (icon 0)!
    # Enter ITEM (icon 1)
    g.mark("item")
    g.press("right", 4, 14)     # move to icon 1 (ITEM)
    g.press("cross", 4, 26)     # open ITEM screen
    for _ in range(4):
        g.press("down", 4, 18)  # show authentic descriptions
    g.press("square", 4, 16)    # grab slot for Move
    g.press("down", 4, 16)
    g.press("square", 4, 24)    # swap!
    g.press("r", 4, 26)         # switch to Organize tab
    g.press("cross", 4, 28)     # organize!
    g.press("circle", 4, 18)    # exit ITEM -> MAIN popup (icon 1)
    # Enter TECH (icon 2)
    g.mark("tech")
    g.press("right", 4, 14)     # move to icon 2 (TECH)
    g.press("cross", 4, 28)     # open TECH (1 Single tab)
    g.press("down", 4, 18)
    g.press("down", 4, 18)
    g.press("right", 4, 30)     # right -> 2 Dual tab (Aura Whirl!)
    g.mark("dual_tech")
    g.press("cross", 4, 24)     # Cast Aura Whirl -> heal chime!
    g.press("right", 4, 38)     # right -> 3 Triple tab (Delta Force!)
    g.mark("triple_tech")
    g.press("down", 4, 24)
    g.press("circle", 4, 18)    # exit TECH -> MAIN popup (icon 2)
    # Enter CONFIG (icon 3)
    g.mark("cfg")
    g.press("right", 4, 14)     # move to icon 3 (CFG)
    g.press("cross", 4, 26)     # open CONFIG
    g.press("down", 4, 14)
    g.press("down", 4, 14)
    g.press("down", 4, 14)      # Sound Stereo/Mono
    g.press("right", 4, 24)
    g.press("left", 4, 24)
    g.press("circle", 4, 18)    # exit CONFIG -> MAIN popup (icon 3)
    # Close instantly!
    g.mark("close")
    g.press("circle", 4, 30)
    g.stop()


def capture_music_and_broll():
    patch = bench.patch_of(REL_BIN)
    # 1. 600 A.D. Wind Scene (95s clean music + 600 A.D. World Map B-roll)
    for name, st, frames in (
        ("music_wind", "sv_04", 5700),
        ("music_zeal", "sv_11", 5700),
        ("music_brink", "sv_06", 4500),
    ):
        d = os.path.join(TAKES, name)
        if os.path.exists(os.path.join(d, "take.json")):
            print(f"skip {name}")
            continue
        print(f"=== Capturing {name} ({st}, {frames}f) ===", flush=True)
        g = RecGame(REL_CUE, card=CARD)
        load_state(g, st, patch)
        g.start(d)
        g.step(frames)
        g.stop()

    # 2. Lavos Battle B-roll (18s)
    d = os.path.join(TAKES, "broll_lavos")
    if not os.path.exists(os.path.join(d, "take.json")):
        print("=== Capturing broll_lavos ===", flush=True)
        g = RecGame(REL_CUE, card=CARD)
        load_state(g, "lavos_btl", patch)
        g.start(d)
        for _ in range(18):
            g.press("cross", 4, 56)
        g.stop()

    # 3. Millennial Fair / Leene Square walking B-roll (16s)
    d = os.path.join(TAKES, "broll_fair")
    if not os.path.exists(os.path.join(d, "take.json")):
        print("=== Capturing broll_fair ===", flush=True)
        g = RecGame(REL_CUE, card=CARD)
        load_state(g, "w10", patch)
        g.press("cross", 4, 240)  # enter Leene Square
        g.start(d)
        g.step(90, hold=("up",))
        g.step(60, hold=("left",))
        g.step(90, hold=("up",))
        g.step(120, hold=("right",))
        g.step(90, hold=("down",))
        g.step(90, hold=("up",))
        g.step(180)
        g.stop()


def run_one(name):
    if name == "boot_intro":
        capture_boot_intro()
    elif name in ("menu_town_orig", "menu_town_v10"):
        capture_menu_one("menu_town", "sv_07", name.split("_")[-1], walk_after=True)
    elif name in ("menu_wmap_orig", "menu_wmap_v10"):
        capture_menu_one("menu_wmap", "sv_11", name.split("_")[-1], walk_after=True)
    elif name in ("room_orig", "room_v10"):
        capture_transition_one("room", "w2", name.split("_")[-1], 420,
                               lambda f: ("up",) if f < 10 else ("right",) if f < 70 else ("down", "right") if f < 100 else ())
    elif name in ("towmap_orig", "towmap_v10"):
        capture_transition_one("towmap", "w6", name.split("_")[-1], 460,
                               lambda f: ("left",) if f < 14 else ("down",) if f < 54 else ())
    elif name in ("totown_orig", "totown_v10"):
        capture_transition_one("totown", "w10", name.split("_")[-1], 520,
                               lambda f: ("cross",) if f < 4 else ())
    elif name in ("warp_orig", "warp_v10"):
        capture_warp_one(name.split("_")[-1])
    elif name == "tour_v10":
        capture_tour_v10()
    elif name == "music_and_broll":
        capture_music_and_broll()
    else:
        raise SystemExit(f"unknown take: {name}")


ALL_TAKES = [
    "boot_intro",
    "menu_town_orig", "menu_town_v10",
    "menu_wmap_orig", "menu_wmap_v10",
    "room_orig", "room_v10",
    "towmap_orig", "towmap_v10",
    "totown_orig", "totown_v10",
    "warp_orig", "warp_v10",
    "tour_v10",
    "music_and_broll",
]


def main():
    import subprocess
    os.makedirs(TAKES, exist_ok=True)
    if len(sys.argv) >= 3 and sys.argv[1] == "--only":
        run_one(sys.argv[2])
        os._exit(0)
    # Run each take in its own clean Python subprocess so Beetle PSX DLL state is 100% isolated!
    for name in ALL_TAKES:
        if name != "music_and_broll" and os.path.exists(os.path.join(TAKES, name, "take.json")):
            print(f"skip {name} (exists)", flush=True)
            continue
        subprocess.check_call([sys.executable, __file__, "--only", name])
    print("=== ALL CAPTURES COMPLETE! ===", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
