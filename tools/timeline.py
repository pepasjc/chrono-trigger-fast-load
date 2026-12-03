"""Phase timeline of a bench scenario: python tools/timeline.py IMAGE SCENARIO"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import bench
from loadtrace import FILES


def fname_for(img):
    import iso
    im = iso.Image(img)
    ext = sorted((l, (s + 2047) // 2048, p) for p, (l, s) in im.files.items())
    def f(lba):
        for a, n, p in ext:
            if a <= lba < a + max(n, 1):
                return f"{p}+{lba - a}"
        return f"?{lba}"
    return f


def main():
    img, scen = sys.argv[1], sys.argv[2]
    patch = bench.patch_of(img) if not img.endswith("(USA).cue") else []
    cue = os.path.splitext(img)[0] + ".cue"
    black, busy, t = bench.run(cue, scen, patch)
    fname = fname_for(img if img.endswith(".bin") else img.replace(".cue", ".bin"))
    rows = t.rows
    prev, start = None, 0
    for i, r in enumerate(rows + [None]):
        key = None if r is None else (min(r["DriveStatus"], 99), r["PendingCommand"], r["lum"] < 4,
                                      0x80047044 <= r["pc"] < 0x80047144)
        if key != prev:
            if prev is not None:
                a = rows[start]
                print("%4d-%4d (%3d) st=%2d cmd=%02x %s %-4s %s" % (
                    start, i - 1, i - start, prev[0] if prev[0] < 99 else -1, prev[1],
                    "blk" if prev[2] else "vis", "LZ" if prev[3] else "", fname(a["CurSector"])))
            prev, start = key, i
    print("black", black, "busy", busy)


if __name__ == "__main__":
    main()
