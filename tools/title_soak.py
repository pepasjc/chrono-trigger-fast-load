"""Boot to the title menu many times and check the Chrono Trigger logo is clean.

    uv run python tools/title_soak.py ref                         # reference title from Beetle
    uv run python tools/title_soak.py mister [--ram8] [--n 30] [--host root@addr] [--chd PATH]

User report (2026-12-02, MiSTer, 8 MB): once, the title menu (NEW GAME / SLOT 1 / SLOT 2)
showed the logo as a mess of pixels. Each MiSTer round loads the CHD fresh (expansion RAM keeps
its contents across loads, timing varies with the CD), presses Start through the boot cards and
intro, screenshots the title and compares it with the emulator reference
(work/title_ref.png, game content: never committed). Garbled rounds keep their screenshot in
shots/title_soak_<tag>/. Exit code 1 when any round differs.
"""
import argparse
import json
import os
import sys
import time

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

REF = os.path.join(str(paths.WORK), "title_ref.png")
SIZE = (128, 112)


def grey(img):
    return np.asarray(img.convert("L").resize(SIZE, Image.BILINEAR), dtype=np.float32)


def title_diff(img, ref):
    """Mean absolute grey difference over the upper 60% (the logo; the menu text below moves
    with the cursor)."""
    a, b = grey(img), grey(ref)
    h = int(SIZE[1] * 0.6)
    return float(np.abs(a[:h] - b[:h]).mean())


def make_ref():
    from emu import Game
    from regress import PATCHED_CUE, _boot_to_title
    g = Game(PATCHED_CUE)
    _boot_to_title(g)
    g.emu.image().convert("RGB").save(REF)
    print("reference:", REF)
    os._exit(0)


def mister(n, ram8, threshold, chd, host=None):
    from pepa.hw.mister.session import Session
    ref = Image.open(REF)
    tag = "mister_8mb" if ram8 else "mister_2mb"
    out = os.path.join(str(paths.SHOTS), "title_soak_" + tag)
    os.makedirs(out, exist_ok=True)
    tmp = os.path.join(out, "_cur.png")
    res = []
    kw = {"host": host, "allowed": {host.split("@")[-1]}} if host else {}
    with Session(life=n * 120 + 600, **kw) as m:
        for i in range(n):
            m.load(chd, wait=6.0, core="psx_dbg", ram8=ram8)
            time.sleep(30.0)
            best = None
            for _ in range(14):                     # Start through cards and intro to the title
                m.pad("1:start:100 wait:700")
                m.shot(tmp)
                d = title_diff(Image.open(tmp), ref)
                if best is None or d < best:
                    best = d
                if d < threshold:
                    break
            ok = best is not None and best < threshold
            if not ok:
                Image.open(tmp).save(os.path.join(out, "round%02d.png" % i))
            res.append({"round": i, "diff": round(best or -1, 1), "ok": ok})
            print("round %2d %s diff %.1f" % (i, "ok  " if ok else "BAD ", best or -1), flush=True)
            json.dump(res, open(os.path.join(out, "results.json"), "w"), indent=1)
        m.menu()
    bad = [r for r in res if not r["ok"]]
    print("SUMMARY: %d rounds, %d bad title screens" % (len(res), len(bad)), flush=True)
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("ref", "mister"))
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--ram8", action="store_true")
    ap.add_argument("--threshold", type=float, default=10.0)
    ap.add_argument("--host", default=None, help="MiSTer user@addr (default: MISTER_HOST)")
    import map_sweep
    ap.add_argument("--chd", default=map_sweep.DEFAULT_CHD)
    a = ap.parse_args()
    if a.mode == "ref":
        make_ref()
    sys.exit(mister(a.n, a.ram8, a.threshold, a.chd, a.host))


if __name__ == "__main__":
    main()
