"""Per-frame machine probe from Beetle savestates: PC, GPRs, CD drive state.

Beetle's MDFNSVST layout is fixed for a given core build, so the variable
offsets are found once and reused (serialize is the only cost, ~16 MB).
"""
import struct

WANT = {b"CPU": [b"GPR", b"BACKED_PC"],
        b"CDC": [b"Mode", b"DriveStatus", b"CurSector", b"SectorsRead", b"SeekTarget",
                 b"PendingCommand", b"CommandLoc"]}


def layout(s):
    off = {}
    p = 32
    while p < len(s):
        name = s[p:p + 32].split(b"\0")[0]
        sz = struct.unpack_from("<I", s, p + 32)[0]
        if not name:
            break
        if name in WANT:
            q, e = p + 36, p + 36 + sz
            while q < e:
                nl = s[q]
                vn = s[q + 1:q + 1 + nl]
                vs = struct.unpack_from("<I", s, q + 1 + nl)[0]
                if vn in WANT[name]:
                    off[vn.decode()] = (q + 5 + nl, vs)
                q += 5 + nl + vs
        p += 36 + sz
    return off


class Probe:
    def __init__(self, game):
        self.g = game
        self.off = layout(game.state())

    def read(self):
        s = self.g.state()
        r = {}
        for k, (o, n) in self.off.items():
            if k == "GPR":
                r["gpr"] = struct.unpack_from("<32I", s, o)
            elif n == 1:
                r[k] = s[o]
            else:
                r[k] = struct.unpack_from("<I", s, o)[0]
        r["pc"] = r.pop("BACKED_PC")
        r["ra"] = r["gpr"][31]
        return r
