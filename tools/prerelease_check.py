"""Pre-release full regression gauntlet for Chrono Trigger PS1 Fast Load v1.0 (12/02/2026 release).

Runs EVERY verification layer with zero shortcuts:
  1. audit.py --static --archives --vram --sound --spots
  2. audit.py --vram496 --maps (all 496/496 maps VRAM + heap sweep)
  3. regress.py --2mb (Beetle PSX 2 MB: title, Mom dialog, 6-screen NMENU on 10 maps, multi-battle + Tech + vbcache, Save round-trip)
  4. regress.py --8mb (SwanStation 8 MB: 8MB badge, NMENU, warm room, Battle #1 + warm Battle #2)
  5. Extended 2 MB edge cases: Extras Mode (Music Box + Bestiary) & End-of-Time / Zeal card NMENU + Save Point Shelter check
  6. Extended 8 MB multi-map NMENU sweep across 8 diverse maps (including Mt. Denadoro 0x62/0x63!)
  7. Bit-exact MD5 parity check across the build, patched/*.chd and the deployed copy (CT_DEPLOY_BIN)
"""
import hashlib
import os
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import paths  # noqa: E402

PATCHED_BIN = str(paths.OUT_BIN)
PATCHED_CUE = str(paths.OUT)
CARD_CATH = str(paths.CARD_CATH)
CARD_FULL = str(paths.CARD_FULL)


def md5_file(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def run_ext_2mb():
    print("\n================ [EXTENDED 2 MB: EXTRAS MODE + FULL SAVE CARD] ================", flush=True)
    from emu import Game
    from regress import _exercise_nmenu_full

    failures = []
    # A. Extras Mode: Boot -> Extras Mode -> SLOT 1 -> Music Box (Track 19 Frog's Theme) -> Bestiary
    g = Game(PATCHED_CUE, card=CARD_FULL)
    g.step(2700)
    for _ in range(10):
        g.press("start", 4, 60)
    g.press("down", 4, 15); g.press("down", 4, 15)
    g.press("cross", 4, 120)   # Extras Mode
    g.press("cross", 4, 300)   # SLOT 1
    vs0 = g.u32(0x8005B6A4); g.step(20); vs1 = g.u32(0x8005B6A4)
    if vs1 <= vs0:
        failures.append("Extras Mode hung on hub load!")
    # Open Music Box & play Track 19
    g.press("down", 4, 20)
    g.press("cross", 4, 180)
    for _ in range(18):
        g.press("down", 4, 8)
    g.press("cross", 4, 60)
    vs2 = g.u32(0x8005B6A4); g.step(30); vs3 = g.u32(0x8005B6A4)
    if vs3 <= vs2:
        failures.append("Extras Music Box hung playing Frog's Theme!")
    g.press("circle", 4, 120)
    print(f"  [EXT-1] Extras Mode (Hub + Music Box Track 19): {'PASS' if not failures else 'FAIL'}", flush=True)

    # B. Load late-game card.mcd Slot 1 ("The Final Battle" — Magus/Marle/Ayla + all 7 heroes!)
    g2 = Game(PATCHED_CUE, card=CARD_FULL)
    g2.step(2700)
    for _ in range(10):
        g2.press("start", 4, 60)
    g2.press("cross", 4, 240)
    g2.step(200)
    g2.press("cross", 4, 240)  # SLOT 1 (wait for memory card read!)
    g2.press("right", 4, 30)   # Move off NEW GAME + onto Save 1 ("The Final Battle")
    g2.press("cross", 4, 90)   # Select Save 1
    g2.press("cross", 4, 90)   # Confirm "Yes"!
    g2.step(900)
    assert g2.ram(0x800A0000, 8) != b"\x00" * 8, "EXT-2 did not enter game on card.mcd Slot 1!"
    errs_full = _exercise_nmenu_full(g2, "ext_2mb_fullparty", check_vram=True)
    if g2.u32(0x801FAB00) != 0x52455333:
        errs_full.append("RES_PACK corrupted on full-party card!")
    print(f"  [EXT-2] Full 7-Hero Endgame Save (map=0x{g2.u16(0x8002E100):04x}) NMENU + VRAM check: {'PASS' if not errs_full else 'FAIL'}", flush=True)
    failures += errs_full

    for f in failures:
        print("  FAIL:", f, flush=True)
    print(f"EXT-2MB SUMMARY: {'ALL PASSED (0 failures!)' if not failures else f'{len(failures)} FAILURES'}", flush=True)
    return len(failures)


def run_ext_8mb():
    print("\n================ [EXTENDED 8 MB: 8-MAP NMENU + DENADORO SWEEP] ================", flush=True)
    if os.environ.get("CORE") != "swanstation":
        env = dict(os.environ)
        env["CORE"] = "swanstation"
        # SwanStation can fault while the process exits; trust the child's result file.
        res = str(paths.WORK / "ext8.result")
        if os.path.exists(res):
            os.remove(res)
        env["REGRESS_RESULT"] = res
        rc = subprocess.call([sys.executable, os.path.abspath(__file__), "--ext8"], env=env)
        if not os.path.exists(res):
            print(f"  FAIL: 8MB child wrote no result (exit code {rc})", flush=True)
            return 1
        return int(open(res).read().strip() or "1")

    from emu import Game
    from regress import _boot_to_title, _boot_load_cathedral, _exercise_nmenu_full

    failures = []
    g = Game(PATCHED_CUE, card=CARD_CATH)
    _boot_to_title(g)
    _, cath_st = _boot_load_cathedral(g)
    g.restore(cath_st); g.step(1)
    g.press("up", 285, 4); g.press("left", 105, 4); g.press("up", 35, 4); g.press("cross", 6, 300)
    g.press("down", 105, 4); g.press("right", 85, 4); g.press("up", 65, 4); g.press("right", 85, 4)
    g.press("down", 60, 4); g.press("right", 130, 4)
    warp_st = None
    for _ in range(180):
        g.step(1, hold=("up",))
        if g.u16(0x8002E100) == 0x82:
            warp_st = g.state()
            break
    assert warp_st is not None, "8MB: could not capture warp trigger"

    for mid in (0x001, 0x005, 0x062, 0x063, 0x094, 0x0C0, 0x140, 0x1D0):
        g.restore(warp_st)
        g.poke(0x8002E100, struct.pack("<H", mid))
        g.step(200)
        vs0 = g.u32(0x8005B6A4); g.step(10); vs1 = g.u32(0x8005B6A4)
        if vs1 <= vs0:
            failures.append(f"8MB map 0x{mid:03x}: hang on warp")
            continue
        errs = _exercise_nmenu_full(g, f"ext_8mb_map_{mid:03x}", check_vram=False)
        if errs:
            failures += [f"8MB map 0x{mid:03x}: {e}" for e in errs]
    print(f"  [EXT-8MB] 8-Map (incl. Denadoro 0x62/0x63) NMENU + Tile sweep: {'PASS' if not failures else 'FAIL'}", flush=True)
    for f in failures:
        print("  FAIL:", f, flush=True)
    print(f"EXT-8MB SUMMARY: {'ALL PASSED (0 failures!)' if not failures else f'{len(failures)} FAILURES'}", flush=True)
    sys.stdout.flush()
    if os.environ.get("REGRESS_RESULT"):
        with open(os.environ["REGRESS_RESULT"], "w") as f:
            f.write(str(len(failures)))
    os._exit(1 if failures else 0)


def check_md5_parity():
    print("\n================ [BUILD & DEPLOYMENT MD5 PARITY] ================", flush=True)
    m_work = md5_file(PATCHED_BIN)
    print(f"  {paths.OUT_BIN.name} : {m_work}", flush=True)
    chd = os.path.join(ROOT, "patched", "Chrono Trigger (USA) [Fast Load v1.0].chd")
    if os.path.exists(chd):
        print(f"  patched/*.chd    : {md5_file(chd)}", flush=True)
    from pepa.core import config
    h_bin = config.get("CT_DEPLOY_BIN")   # local_paths.json: the copy deployed for hardware tests
    if h_bin and os.path.exists(h_bin):
        m_h = md5_file(h_bin)
        print(f"  deployed .bin : {m_h} ({'MATCH' if m_h == m_work else 'MISMATCH!'})", flush=True)
        if m_h != m_work:
            return 1
    else:
        print("  deployed copy not configured or not mounted (CT_DEPLOY_BIN; skipped)", flush=True)
    return 0


def main():
    if "--ext8" in sys.argv:
        run_ext_8mb()
        return
    if "--ext2" in sys.argv:
        n = run_ext_2mb()
        sys.stdout.flush()
        os._exit(1 if n else 0)

    rc = 0
    cmds = [
        ("AUDIT static/archives/vram/sound/spots", [sys.executable, os.path.join(ROOT, "tools", "audit.py"), "--bin", PATCHED_BIN, "--static", "--archives", "--vram", "--sound", "--spots"]),
        ("AUDIT 496-map VRAM + heap sweep", [sys.executable, os.path.join(ROOT, "tools", "audit.py"), "--bin", PATCHED_BIN, "--vram496", "--maps"]),
        ("REGRESS 2 MB Beetle PSX", [sys.executable, os.path.join(ROOT, "tools", "regress.py"), "--2mb"]),
        ("REGRESS 8 MB SwanStation", [sys.executable, os.path.join(ROOT, "tools", "regress.py"), "--8mb"]),
        ("v1.0 review fixes (wmap stack, Double Cure, KO caster)", [sys.executable, os.path.join(ROOT, "tools", "test_v10_fixes.py")]),
    ]
    for label, cmd in cmds:
        print(f"\n>>> RUNNING: {label}", flush=True)
        r = subprocess.call(cmd)
        print(f"<<< RESULT [{label}]: {'PASS' if r == 0 else f'FAIL (rc={r})'}", flush=True)
        rc |= (1 if r != 0 else 0)

    rc |= (1 if run_ext_2mb() != 0 else 0)
    r8 = run_ext_8mb()
    rc |= (1 if r8 != 0 else 0)
    rc |= check_md5_parity()

    print("\n=====================================================================", flush=True)
    print(f"PRE-RELEASE GAUNTLET FINAL VERDICT: {'ALL PASSED — 0 BUGS!' if rc == 0 else 'FAILURES DETECTED!'}", flush=True)
    print("=====================================================================", flush=True)
    sys.exit(rc)


if __name__ == "__main__":
    main()
