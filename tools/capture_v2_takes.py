"""Capture fresh 3-way (Original PS1 vs Fast Load 2 MB vs Fast Load 8 MB) 60fps lossless takes
+ Frog's Theme BGM for the expanded Chrono Trigger PS1 Fast Load v1.0 documentary video.

All 3 modes boot cleanly from the same real save (work/mister_v03.mcd, 600 A.D. Cathedral with
Crono/Lucca/Frog!) so Original (Beetle PSX), 2 MB (Beetle PSX), and 8 MB (SwanStation swan8.opt)
are 100% apple-to-apple, frame-synchronized comparisons.
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vrec import RecGame  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG_CUE = os.path.join(ROOT, "work", "original.cue")
V10_CUE = os.path.join(ROOT, "work", "v10_8mb.cue")
CARD_CATH = os.path.join(ROOT, "work", "mister_v03.mcd")
CARD_FULL = os.path.join(ROOT, "work", "card.mcd")
TAKES = os.path.join(ROOT, "work", "video", "takes")


def lum(g):
    if g.emu.frame is None:
        return 0.0
    return float(np.asarray(g.emu.image().convert("L").resize((32, 24))).mean())


def step_lums(g, n, hold_fn=None):
    out = []
    for f in range(n):
        g.step(1, hold=hold_fn(f) if hold_fn else ())
        out.append(lum(g))
    return out


def find_black(lums, start=0, thresh=2.5, min_black=2):
    n = len(lums)
    b0 = None
    for i in range(start, n):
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


def save_timing(take_dir, timing):
    p = os.path.join(take_dir, "take.json")
    d = json.load(open(p))
    d["timing"] = timing
    json.dump(d, open(p, "w"), indent=1)


def wait_visible(g, max_f=1200, settle=35):
    """Wait until screen finishes fading in (lum > 12 for 10 consecutive frames) and settles."""
    streak = 0
    for _ in range(max_f):
        g.step(1)
        if lum(g) > 12.0:
            streak += 1
            if streak >= 10:
                break
        else:
            streak = 0
    g.step(settle)


def find_freeze(frames_small, start=0, min_freeze=4, thresh=0.08):
    """Find the FIRST contiguous near-identical (frozen) frame run starting at >= start."""
    run0 = None
    for i in range(max(1, start), len(frames_small)):
        diff = float(np.abs(frames_small[i].astype(np.int16) - frames_small[i - 1].astype(np.int16)).mean())
        if diff < thresh:
            if run0 is None:
                run0 = i - 1
        else:
            if run0 is not None and (i - run0) >= min_freeze:
                return run0, i
            run0 = None
    if run0 is not None and (len(frames_small) - run0) >= min_freeze:
        return run0, len(frames_small)
    return None, None


def boot_to_wmap_and_cath(g):
    """Cold boot through bootcards/intro on mister_v03.mcd -> 600 A.D. World Map & Cathedral 0x81."""
    g.step(2700)
    for _ in range(10):
        g.press("start", 4, 60)
    g.press("cross", 4, 240)
    g.step(200)
    g.press("cross", 4, 60)
    g.press("cross", 4, 60)
    g.step(920)
    wait_visible(g, 300, 30)
    assert g.u16(0x8002E100) == 0x01F1, f"expected 0x01F1 got 0x{g.u16(0x8002E100):04x}"
    wmap_st = g.state()
    g.press("up", 12, 4)
    g.press("cross", 4, 200)
    wait_visible(g, 400, 30)
    assert g.u16(0x8002E100) == 0x0081, f"expected 0x0081 got 0x{g.u16(0x8002E100):04x}"
    return wmap_st, g.state()


def walk_to_cath82(g):
    """Inside Cathedral 0x81, play organ, open secret iron door, enter 0x82."""
    g.press("up", 285, 4); g.press("left", 105, 4); g.press("up", 35, 4); g.press("cross", 6, 300)
    g.press("down", 105, 4); g.press("right", 85, 4); g.press("up", 65, 4); g.press("right", 85, 4)
    g.press("down", 60, 4); g.press("right", 130, 4)
    for _ in range(220):
        g.step(1, hold=("up",))
        if g.u16(0x8002E100) == 0x0082:
            break
    assert g.u16(0x8002E100) == 0x0082, f"expected 0x0082 got 0x{g.u16(0x8002E100):04x}"
    wait_visible(g, 400, 30)


def capture_mode_bundle(mode):
    """Capture ALL 5 3-way takes for one mode ('orig', '2mb', or '8mb') in one clean boot!"""
    cue = ORIG_CUE if mode == "orig" else V10_CUE
    print(f"\n========== CAPTURING 3-WAY BUNDLE: {mode} ({cue}) ==========", flush=True)
    g = RecGame(cue, card=CARD_CATH)
    wmap_st, cath_st = boot_to_wmap_and_cath(g)

    # 1. Pause Menu Round-Trip on 600 A.D. World Map (v2_menu_{mode})
    d = os.path.join(TAKES, f"v2_menu_{mode}")
    if not os.path.exists(os.path.join(d, "take.json")):
        print(f"  -> v2_menu_{mode}", flush=True)
        g.restore(wmap_st); g.step(30)
        g.start(d)
        step_lums(g, 35)
        g.mark("open")
        ol = step_lums(g, 430, lambda f: ("triangle",) if f < 4 else ())
        ob0, ob1 = find_black(ol)
        g.mark("close")
        def cinp(f):
            if f < 4: return ("circle",)
            if mode != "orig":
                if 20 <= f < 80: return ("right",)
                if 80 <= f < 140: return ("left",)
                if 140 <= f < 200: return ("down",)
                if 200 <= f < 260: return ("up",)
            return ()
        cl = step_lums(g, 410, cinp)
        cb0, cb1 = find_black(cl)
        g.stop()
        ob = (ob1 - ob0) if ob0 is not None else 0
        cb = (cb1 - cb0) if cb0 is not None else 0
        save_timing(d, dict(open_b0=ob0, open_b1=ob1, open_black=ob,
                            close_b0=cb0, close_b1=cb1, close_black=cb))
        print(f"     open={ob}f ({ob0}..{ob1}), close={cb}f ({cb0}..{cb1})", flush=True)

    # 2. World Map -> Cathedral (warm after exiting Cathedral -> World Map!) (v2_w2t_{mode})
    d = os.path.join(TAKES, f"v2_w2t_{mode}")
    if not os.path.exists(os.path.join(d, "take.json")):
        print(f"  -> v2_w2t_{mode}", flush=True)
        g.restore(cath_st); g.step(20)
        for _ in range(200):
            g.step(1, hold=("down",))
            if g.u16(0x8002E100) == 0x01F1:
                break
        assert g.u16(0x8002E100) == 0x01F1
        wait_visible(g, 1200, 35)
        g.press("up", 12, 4)
        g.start(d)
        step_lums(g, 25)
        g.mark("go")
        ll = step_lums(g, 600, lambda f: ("cross",) if f < 4 else ())
        b0, b1 = find_black(ll)
        g.stop()
        bk = (b1 - b0) if b0 is not None else 0
        save_timing(d, dict(b0=b0, b1=b1, black=bk))
        print(f"     w2t black={bk}f ({b0}..{b1})", flush=True)

    # Enter Cathedral 0x82 via Organ + Secret Door
    g.restore(cath_st); g.step(1)
    walk_to_cath82(g)
    cath82_st = g.state()

    # 3. Warm Room Transition 0x81 -> 0x82 (v2_room_{mode})
    d = os.path.join(TAKES, f"v2_room_{mode}")
    if not os.path.exists(os.path.join(d, "take.json")):
        print(f"  -> v2_room_{mode}", flush=True)
        g.restore(cath82_st); g.step(10)
        for _ in range(260):
            g.step(1, hold=("down",))
            if g.u16(0x8002E100) == 0x0081:
                break
        assert g.u16(0x8002E100) == 0x0081, f"{mode}: failed to return 0x82->0x81 (got 0x{g.u16(0x8002E100):04x})"
        wait_visible(g, 1000, 35)
        g.start(d)
        step_lums(g, 20)
        g.mark("go")
        ll = step_lums(g, 420, lambda f: ("up",) if f < 45 else ())
        b0, b1 = find_black(ll)
        g.stop()
        bk = (b1 - b0) if b0 is not None else 0
        save_timing(d, dict(b0=b0, b1=b1, black=bk))
        print(f"     room 81->82 black={bk}f ({b0}..{b1})", flush=True)

    # 4. Battle #1 -> Post-Battle Exit (v2_btl_exit_{mode}) + Battle #2 Warm Start (v2_btl_start_{mode})
    g.restore(cath82_st); g.step(10)
    kok_sig = g.ram(0x800A0000, 64)
    # Trigger Battle #1 (Diablos)
    g.press("up", 40, 4)
    for _ in range(24):
        g.press("left", 35, 8)
        if g.ram(0x800A0000, 64) != kok_sig:
            break
    assert g.ram(0x800A0000, 64) != kok_sig, f"{mode}: Battle #1 did not start"

    # Fight Battle #1, keeping rolling buffer of states well BEFORE victory dismiss!
    ring = []
    ring_keep = 12 if mode == "orig" else 5
    for _ in range(600):
        ring.append(g.state())
        if len(ring) > ring_keep:
            ring.pop(0)
        g.press("cross", 4, 14)
        if g.ram(0x800A0000, 64) == kok_sig:
            break
    assert g.ram(0x800A0000, 64) == kok_sig, f"{mode}: Battle #1 did not finish"

    # Record Post-Battle Exit from state BEFORE final victory dismiss!
    d_exit = os.path.join(TAKES, f"v2_btl_exit_{mode}")
    if not os.path.exists(os.path.join(d_exit, "take.json")):
        print(f"  -> v2_btl_exit_{mode}", flush=True)
        g.restore(ring[0])
        g.start(d_exit)
        kok_hit_f = None
        thumbs = []
        rec_len = 660 if mode == "orig" else 480
        for f in range(rec_len):
            hold = ("cross",) if (kok_hit_f is None and (f % 18) < 4) else ()
            g.step(1, hold=hold)
            thumbs.append(np.asarray(g.emu.image().resize((64, 48)), dtype=np.uint8))
            if kok_hit_f is None and g.ram(0x800A0000, 64) == kok_sig:
                kok_hit_f = f
                g.mark("kok_ovl")
        g.stop()
        # Find the freeze that CONTAINS kok_hit_f (the actual post-battle load!)
        f0, f1 = find_freeze(thumbs, start=max(1, (kok_hit_f or 20) - 180 if mode == "orig" else (kok_hit_f or 20) - 25), min_freeze=12, thresh=0.06)
        fdur = (f1 - f0) if f0 is not None else 0
        save_timing(d_exit, dict(b0=f0, b1=f1, black=fdur, kok_hit_f=kok_hit_f))
        print(f"     btl_exit freeze={fdur}f ({f0}..{f1}, kok_ovl={kok_hit_f})", flush=True)
    else:
        g.restore(ring[0])
        for _ in range(420):
            g.step(1, hold=("cross",) if g.ram(0x800A0000, 64) != kok_sig else ())

    wait_visible(g, 800, 35)
    assert g.u16(0x8002E100) == 0x0082

    # 5. Warm Battle #2 Start (v2_btl_start_{mode}): proven walk pattern from regress.py!
    d_start = os.path.join(TAKES, f"v2_btl_start_{mode}")
    if not os.path.exists(os.path.join(d_start, "take.json")):
        print(f"  -> v2_btl_start_{mode}", flush=True)
        def b2_walk(f):
            return ("left",) if f < 160 else (("up",) if f < 220 else ("left",))
        pre_ring = []
        pre_keep = 12 if mode == "orig" else 6
        triggered = False
        for f in range(720):
            if f % 16 == 0:
                pre_ring.append((g.state(), f))
                if len(pre_ring) > pre_keep:
                    pre_ring.pop(0)
            g.step(1, hold=b2_walk(f))
            if g.ram(0x800A0000, 64) != kok_sig:
                triggered = True
                break
        assert triggered, f"{mode}: Battle #2 did not trigger"
        st0, f0_walk = pre_ring[0]
        g.restore(st0)
        g.start(d_start)
        btl_hit_f = None
        thumbs = []
        rec_len = 660 if mode == "orig" else 480
        for f in range(rec_len):
            hold = b2_walk(f0_walk + f) if btl_hit_f is None else ()
            g.step(1, hold=hold)
            thumbs.append(np.asarray(g.emu.image().resize((64, 48)), dtype=np.uint8))
            if btl_hit_f is None and g.ram(0x800A0000, 64) != kok_sig:
                btl_hit_f = f
                g.mark("btl_ovl")
        g.stop()
        # Find the long battle-load freeze containing or right around btl_ovl!
        f0, f1 = find_freeze(thumbs, start=10, min_freeze=20, thresh=0.06)
        fdur = (f1 - f0) if f0 is not None else 0
        save_timing(d_start, dict(b0=f0, b1=f1, black=fdur, btl_hit_f=btl_hit_f))
        print(f"     btl_start btl_ovl={btl_hit_f}, freeze={fdur}f ({f0}..{f1})", flush=True)


def capture_frog_bgm(down_steps):
    """Capture 110s of genuine Frog's Theme straight from Chrono Trigger PS1 Extras Music Box!"""
    d = os.path.join(TAKES, "bgm_frog")
    print(f"\n========== CAPTURING bgm_frog (Music Box down={down_steps}) ==========", flush=True)
    g = RecGame(V10_CUE, card=CARD_FULL)
    g.step(2700)
    for _ in range(10):
        g.press("start", 4, 60)
    g.press("down", 4, 15); g.press("down", 4, 15)
    g.press("cross", 4, 120)  # Extras Mode
    g.press("cross", 4, 300)  # SLOT 1
    g.press("down", 4, 20)    # Music Box
    g.press("cross", 4, 180)
    for _ in range(down_steps):
        g.press("down", 4, 8)
    g.step(15)
    g.shot("bgm_frog_musicbox_confirm")
    g.press("cross", 4, 12)   # Play Frog's Theme!
    g.start(d)
    g.step(6600)              # 110 seconds of full Frog's Theme!
    g.stop()
    # Verify non-zero RMS at start, mid, end!
    p = os.path.join(d, "audio.wav")
    with wave.open(p, "rb") as w:
        sr = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2).astype(np.float32) / 32768.0
    m = len(a)
    r_all = float(np.sqrt(np.mean(a ** 2)))
    r0 = float(np.sqrt(np.mean(a[:sr * 15] ** 2)))
    r1 = float(np.sqrt(np.mean(a[m // 3:m // 3 + sr * 15] ** 2)))
    r2 = float(np.sqrt(np.mean(a[m - sr * 15:] ** 2)))
    print(f"  VERIFIED bgm_frog dur={m/sr:.1f}s rms={r_all:.4f} (start={r0:.4f} mid={r1:.4f} end={r2:.4f})", flush=True)
    assert r_all > 0.03 and r0 > 0.02 and r1 > 0.02 and r2 > 0.02, "bgm_frog RMS too low!"


def main():
    os.makedirs(TAKES, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    rc = 0
    try:
        if cmd == "frog":
            capture_frog_bgm(int(sys.argv[2]))
        elif cmd in ("orig", "2mb"):
            capture_mode_bundle(cmd)
        elif cmd == "8mb":
            if os.environ.get("CORE") != "swanstation":
                env = dict(os.environ)
                env["CORE"] = "swanstation"
                env["RETRO_OPTIONS"] = os.path.join(ROOT, "work", "swan8.opt")
                subprocess.check_call([sys.executable, __file__, "8mb"], env=env)
            else:
                capture_mode_bundle("8mb")
        else:
            for m in ("orig", "2mb", "8mb"):
                subprocess.check_call([sys.executable, __file__, m])
    except Exception:
        import traceback
        traceback.print_exc()
        rc = 1
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(rc)


if __name__ == "__main__":
    main()
