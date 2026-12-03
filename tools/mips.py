"""Capstone MIPS helpers for SLUS_013.63 (text at 0x80034500) and overlays.

  python tools/mips.py at ADDR [N]       disassemble N insns from RAM ADDR
  python tools/mips.py xref ADDR         code that builds ADDR via lui/addiu|ori|lw|sw
  python tools/mips.py calls ADDR        jal sites calling ADDR
  python tools/mips.py str TEXT          find a string, print its RAM address
"""
import struct, sys, os
import capstone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXE = open(os.path.join(ROOT, "work", "SLUS_013.63"), "rb").read()[0x800:]
BASE = 0x80034500
md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN)


def word(a): return struct.unpack_from("<I", EXE, a - BASE)[0]


def dis(a, n=40, img=EXE, base=BASE):
    out = []
    for i in range(n):
        off = a - base + i * 4
        w = img[off:off + 4]
        ins = list(md.disasm(w, a + i * 4))
        s = f"{ins[0].mnemonic} {ins[0].op_str}" if ins else f".word 0x{struct.unpack('<I', w)[0]:08x}"
        out.append(f"{a + i*4:08x}: {struct.unpack('<I', w)[0]:08x}  {s}")
    return out


def xref(target, img=EXE, base=BASE):
    hi = {}
    res = []
    for off in range(0, len(img) - 3, 4):
        w = struct.unpack_from("<I", img, off)[0]
        op = w >> 26
        rt = (w >> 16) & 31
        rs = (w >> 21) & 31
        imm = w & 0xFFFF
        if op == 0x0F:
            hi[rt] = (imm << 16, off)
        elif op in (0x09, 0x0D, 0x23, 0x21, 0x25, 0x20, 0x24, 0x2B, 0x29, 0x28) and rs in hi:
            h, hoff = hi[rs]
            if off - hoff > 64:
                continue
            v = (h | imm) if op == 0x0D else (h + (imm - 0x10000 if imm & 0x8000 else imm)) & 0xFFFFFFFF
            if v == target:
                res.append(base + off)
    return res


def calls(target, img=EXE, base=BASE):
    j = 0x0C000000 | ((target >> 2) & 0x3FFFFFF)
    return [base + o for o in range(0, len(img) - 3, 4) if struct.unpack_from("<I", img, o)[0] == j]


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "at":
        print("\n".join(dis(int(sys.argv[2], 16), int(sys.argv[3]) if len(sys.argv) > 3 else 40)))
    elif cmd == "xref":
        for a in xref(int(sys.argv[2], 16)): print(hex(a))
    elif cmd == "calls":
        for a in calls(int(sys.argv[2], 16)): print(hex(a))
    elif cmd == "str":
        t = sys.argv[2].encode()
        i = EXE.find(t)
        while i >= 0:
            print(hex(BASE + i)); i = EXE.find(t, i + 1)
