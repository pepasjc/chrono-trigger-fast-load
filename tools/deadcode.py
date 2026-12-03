"""Functions in the exe that nothing jumps to or points at (exe, overlays, data)."""
import sys, struct, glob, os
sys.path.insert(0, os.path.dirname(__file__))
from blobs import blobs
BASE = 0x80034500
exe = open("work/SLUS_013.63", "rb").read()[0x800:]
imgs = {"exe": exe}
for f in glob.glob("work/files/GAME1_*.BIN") + glob.glob("work/files/GAME2_*.BIN") + glob.glob("work/files/BIN_*.BIN"):
    d = open(f, "rb").read()
    bl = blobs(d)
    if bl and bl[0][1]:
        for i, b in enumerate(bl):
            if b[1]: imgs[f"{f}#{i}"] = b[1]
    else:
        imgs[f] = d
targets = set()
for n, img in imgs.items():
    for o in range(0, len(img) - 3, 4):
        w = struct.unpack_from("<I", img, o)[0]
        if w >> 26 in (2, 3):
            targets.add(0x80000000 | ((w & 0x3FFFFFF) << 2))
        if 0x80034500 <= w < 0x80062D00:
            targets.add(w)
    # lui/addiu pairs building code addresses (jalr through registers)
    from constrefs import refs
    targets |= set(refs(img, 0x80034500, 0x80062D00))
# function starts: after a 'jr ra' + delay slot
starts = []
for o in range(8, len(exe) - 4, 4):
    if struct.unpack_from("<I", exe, o - 8)[0] == 0x03E00008:
        starts.append(BASE + o)
dead = []
for i, s in enumerate(starts):
    e = starts[i + 1] if i + 1 < len(starts) else BASE + len(exe)
    if not any(s <= t < e for t in targets):
        dead.append((s, e))
tot = 0
for s, e in dead:
    if e - s >= 64:
        print("%08x-%08x %5d" % (s, e, e - s)); tot += e - s
print("total", tot)
