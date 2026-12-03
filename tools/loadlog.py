"""Dump the hook's load log for a bench scenario: python tools/loadlog.py IMAGE SCENARIO"""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
import bench, iso


def main():
    img, scen = sys.argv[1], sys.argv[2]
    syms = {k: int(v, 16) for k, v in json.load(open(os.path.splitext(img)[0] + ".syms.json")).items()}
    names = iso.table_names(open(os.path.join(bench.W, "SLUS_013.63"), "rb").read())
    patch = bench.patch_of(img)
    black, busy, t = bench.run(os.path.splitext(img)[0] + ".cue", scen, patch)
    g = t.g
    pos = g.u32(syms["load_log_pos"])
    v0 = None
    N = int(sys.argv[3]) if len(sys.argv) > 3 else 32
    for k in range(max(0, pos - N), pos):
        e = [g.u32(syms["load_log"] + ((k % N) * 4 + j) * 4) for j in range(4)]
        vs = e[3] & 0xFFFFFF
        v0 = v0 or vs
        if e[3] >> 24 == 0x42:
            print("%5d   DZ done blob=%d" % (vs - v0, e[2]))
            continue
        if e[3] >> 24 == 0x41:
            print("%5d   DZ src=%08x dst=%08x blob=%d" % (vs - v0, e[0], e[1], e[2]))
            continue
        if e[3] >> 24 == 0x40:
            print("%5d   LZ src=%08x dst=%08x ra=%08x" % (vs - v0, e[0], e[1], e[2]))
            continue
        print("%5d %-22s n=%4d off=%5d flags=%02x" % (vs - v0, names[e[0]], e[1], e[2], e[3] >> 24))
    print("black", black, "busy", busy)


if __name__ == "__main__":
    main()
