"""The exe's hardcoded file table at 0x800589DC: 0x57 x {name[32], *msf, nsect}."""
import struct, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE, N, BASE = 0x800589DC, 0x57, 0x80034500


def bcd(b): return (b >> 4) * 10 + (b & 15)


def entries(exe):
    img = exe[0x800:]
    out = []
    for i in range(N):
        o = TABLE - BASE + i * 0x28
        name = img[o:o + 32].split(b"\0")[0].decode()
        p, n = struct.unpack_from("<II", img, o + 32)
        m, s, f = img[p - BASE], img[p - BASE + 1], img[p - BASE + 2]
        lba = (bcd(m) * 60 + bcd(s)) * 75 + bcd(f) - 150
        out.append((i, name, p, lba, n))
    return out


if __name__ == "__main__":
    exe = open(os.path.join(ROOT, "work", "SLUS_013.63"), "rb").read()
    for e in entries(exe):
        print("%2d %-24s msf@%08x lba=%6d n=%6d" % e)
