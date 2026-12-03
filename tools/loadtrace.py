"""Log every CD read the game makes while a scripted action plays out.

  from loadtrace import Tracer
  t = Tracer(game); t.run(frames, on_frame=None) -> segments

A segment = one seek+read burst: frame the seek began, frame data started,
frame the drive paused, first LBA, sectors delivered, file(s) hit.
"""
import os
from trace import Probe

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_files(path=os.path.join(ROOT, "work", "files.txt")):
    out = []
    for l in open(path).read().splitlines()[1:]:
        a = l.split()
        out.append((int(a[0]), (int(a[1]) + 2047) // 2048, a[-1]))
    return out


FILES = load_files()


def fname(lba):
    for a, n, name in FILES:
        if a <= lba < a + n:
            return f"{name}+{lba - a}"
    return f"?{lba}"


class Tracer:
    def __init__(self, game):
        self.g = game
        self.p = Probe(game)
        self.rows = []

    def run(self, frames, hold_fn=None):
        g = self.g
        for f in range(frames):
            hold = hold_fn(f) if hold_fn else ()
            g.step(1, hold=hold)
            r = self.p.read()
            r["f"] = g.frame
            r["lum"] = sum(g.emu.image().convert("L").resize((32, 24)).tobytes()) / 768
            self.rows.append(r)
        return self.rows

    def segments(self):
        segs, cur = [], None
        for r in self.rows:
            st, n = r["DriveStatus"], r["SectorsRead"]
            if st == 2 and (cur is None or cur.get("end") is not None or cur["first"] is not None):
                if cur and cur.get("end") is None:
                    cur["end"] = r["f"]
                cur = {"seek": r["f"], "target": r["CommandLoc"], "first": None, "end": None, "n": 0}
                segs.append(cur)
            if cur and cur["end"] is None:
                if n > 0 and cur["first"] is None:
                    cur["first"] = r["f"]
                if n > 0:
                    cur["n"] = n
                    cur["last"] = r["CurSector"]
                if st not in (2, 5) and cur["first"] is not None:
                    cur["end"] = r["f"]
        return segs

    def black_spans(self, t0=0, thresh=4, min_len=10):
        out, start = [], None
        for r in self.rows + [{"lum": 255, "f": self.rows[-1]["f"] + 1}]:
            if r["lum"] < thresh and start is None:
                start = r["f"]
            elif r["lum"] >= thresh and start is not None:
                if r["f"] - start >= min_len:
                    out.append((start - t0, r["f"] - t0))
                start = None
        return out

    def report(self, t0=0):
        lines = ["black %5d-%5d = %d frames" % (a, b, b - a) for a, b in self.black_spans(t0)]
        for s in self.segments():
            lines.append("f%5d seek %3d read %3d  lba %6d n=%4d  %s" % (
                s["seek"] - t0, (s["first"] or s["seek"]) - s["seek"],
                (s["end"] or s["seek"]) - (s["first"] or s["seek"]), s["target"], s["n"], fname(s["target"])))
        return "\n".join(lines)
