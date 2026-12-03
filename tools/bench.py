"""Measure load scenarios on an image, from savestates made on the original disc.

  python tools/bench.py work/patched.bin [scenario ...]

A savestate freezes the exe as it was in RAM, so after restore the bytes that
differ between the original and the patched exe (table entries, hooks) are
written into RAM, plus any extra RAM blobs the build recorded (hook code that
lives outside the exe text). Data that the game changes at runtime is never
touched, because only the patch's own bytes differ.

Metrics per scenario:
  black  = frames of black screen
  busy   = frame of the last CD command the game issued (end of the load)
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(__file__))
from emu import Game  # noqa: E402
from loadtrace import Tracer  # noqa: E402
import iso  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.join(ROOT, "work")
CARD = os.path.join(W, "card.mcd")

# name: (state, frames, input(frame) -> buttons, card)
SCEN = {
    "menu_open": ("st_ng5", 420, lambda f: ("triangle",) if f < 4 else (), False),
    "menu_close": ("st_menu", 420, lambda f: ("circle",) if f < 4 else (), False),
    "to_worldmap": ("w6", 420, lambda f: ("left",) if f < 14 else ("down",) if f < 54 else (), False),
    "to_town": ("w10", 560, lambda f: ("cross",) if f < 4 else (), False),
    "room": ("w2", 360, lambda f: ("up",) if f < 10 else ("right",) if f < 70 else ("down", "right") if f < 100 else (), False),
    "battle": ("lavos_pre", 720, lambda f: ("cross",) if f % 40 < 4 else (), True),
}


def exe_diff(orig, new):
    """[(ram_addr, bytes)] of every differing run in the exe text."""
    a, b = orig[0x800:], new[0x800:]
    out, i, n = [], 0, min(len(a), len(b))
    while i < n:
        if a[i] != b[i]:
            j = i
            while j < n and a[j] != b[j]:
                j += 1
            out.append((iso.EXE_BASE + i, b[i:j]))
            i = j
        else:
            i += 1
    if len(b) > len(a):
        out.append((iso.EXE_BASE + len(a), b[len(a):]))
    return out


def patch_of(image):
    img = iso.Image(image)
    new = iso.img_read(img, "/SLUS_013.63")
    orig = open(os.path.join(W, "SLUS_013.63"), "rb").read()
    d = exe_diff(orig, new)
    # the zero gap of a grown exe is BSS at runtime: keep the game's values
    side = os.path.splitext(image)[0] + ".ram.json"
    extra = []
    if os.path.exists(side):
        for r in json.load(open(side)):
            extra.append((int(r["addr"], 16), bytes.fromhex(r["hex"])))
    if extra:
        lo = min(a for a, _ in extra)
        d = [(a, bts) for a, bts in d if a < 0x80062D00] + extra
    return d


def run(image, name, patch, shots=False):
    st, frames, inp, card = SCEN[name]
    g = Game(image, card=CARD if card else None)
    g.restore(open(os.path.join(W, st + ".bin"), "rb").read())
    for a, bts in patch:
        g.poke(a, bts)
    t = Tracer(g)
    t0 = g.frame
    t.run(frames, inp)
    black = sum(b - a for a, b in t.black_spans(t0))
    last_cmd, prev = 0, None
    for r in t.rows:
        k = (r["PendingCommand"], r["CommandLoc"])
        if k != prev and r["DriveStatus"] != 5:
            last_cmd = r["f"] - t0
        prev = k
    if shots:
        g.shot(f"bench_{name}_{os.path.basename(image).split('.')[0]}")
    return black, last_cmd, t


def main():
    image = sys.argv[1]
    names = sys.argv[2:] or list(SCEN)
    patch = patch_of(image) if not image.endswith("(USA).cue") else []
    cue = os.path.splitext(image)[0] + ".cue"
    for n in names:
        black, busy, t = run(cue, n, patch, shots=True)
        print(f"{n:12s} black {black:4d}  busy {busy:4d}")
        if os.environ.get("VERBOSE"):
            print(t.report(t.rows[0]["f"] - 1))


if __name__ == "__main__":
    main()
