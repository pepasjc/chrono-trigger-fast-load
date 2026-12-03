"""All lui/imm address constants an image builds, for an address range."""
import struct, sys, os
sys.path.insert(0, os.path.dirname(__file__))


def refs(img, lo, hi):
    found = {}
    for o in range(0, len(img) - 3, 4):
        w = struct.unpack_from("<I", img, o)[0]
        if w >> 26 != 0x0F:
            continue
        rt = (w >> 16) & 31
        h = (w & 0xFFFF) << 16
        for k in range(1, 16):
            if o + 4 * k + 4 > len(img):
                break
            w2 = struct.unpack_from("<I", img, o + 4 * k)[0]
            op, rs, imm = w2 >> 26, (w2 >> 21) & 31, w2 & 0xFFFF
            if rs == rt and op in (0x09, 0x0D, 0x23, 0x21, 0x25, 0x20, 0x24, 0x2B, 0x29, 0x28, 0x22, 0x26, 0x2A, 0x2E):
                v = (h | imm) if op == 0x0D else (h + (imm - 0x10000 if imm & 0x8000 else imm)) & 0xFFFFFFFF
                if lo <= v < hi:
                    found.setdefault(v, []).append(o)
                break
            if (w2 >> 16) & 31 == rt and w2 >> 26 in (0x0F,):
                break
    return found
