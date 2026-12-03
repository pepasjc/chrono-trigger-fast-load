"""Cold-boot benchmark: BIOS -> title -> load card save 4 -> menu open/close x3.

  CORE=swanstation python tools/coldbench.py work/hk5.cue

Measures black frames per menu open / close, no savestates involved, so it
also runs on cores whose states we cannot inject.
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from emu import Game
from loadtrace import Tracer


def black(g, frames, hold):
    t = Tracer.__new__(Tracer)
    t.g = g; t.rows = []
    for f in range(frames):
        g.step(1, hold=hold(f))
        t.rows.append({"lum": sum(g.emu.image().convert("L").resize((32, 24)).tobytes()) / 768, "f": g.frame})
    return sum(b - a for a, b in t.black_spans(t.rows[0]["f"]))


def main():
    img = sys.argv[1]
    g = Game(img, card=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", "card.mcd"))
    g.step(2400)
    for i in range(10):
        g.press("start", 4, 60)
    g.press("cross", 4, 200); g.step(200)
    g.press("down", 4, 30)
    for _ in range(3):
        g.press("down", 4, 12)
    g.press("cross", 4, 60); g.press("cross", 4, 60)
    load = black(g, 1600, lambda f: ())
    g.shot("cold_loaded")
    res = [("load", load)]
    for i in range(3):
        res.append(("open%d" % i, black(g, 450, lambda f: ("triangle",) if f < 4 else ())))
        g.shot(f"cold_menu{i}")
        res.append(("close%d" % i, black(g, 450, lambda f: ("circle",) if f < 4 else ())))
    print(os.environ.get("CORE", "beetle"), os.path.basename(img), " ".join("%s=%d" % r for r in res))


if __name__ == "__main__":
    main()
