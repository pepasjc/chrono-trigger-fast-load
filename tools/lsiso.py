"""List the ISO9660 tree of a MODE2/2352 image: lba, size, path."""
import struct, sys
SEC, HDR = 2352, 24
f = open(sys.argv[1], "rb")
def user(lba):
    f.seek(lba * SEC); s = f.read(SEC); return s[HDR:HDR + 2048], s[16:24]
def walk(lba, size, path):
    for s in range((size + 2047) // 2048):
        d, _ = user(lba + s); p = 0
        while p < 2048 and d[p]:
            ln = d[p]; nl = d[p + 32]; name = d[p + 33:p + 33 + nl]
            flg = d[p + 25]
            l2, sz = struct.unpack_from("<I", d, p + 2)[0], struct.unpack_from("<I", d, p + 10)[0]
            if name not in (b"\0", b"\1"):
                n = name.decode("latin1").split(";")[0]
                if flg & 2: walk(l2, sz, path + n + "/")
                else:
                    _, sub = user(l2)
                    print(f"{l2:7d} {sz:10d} sub={sub[2]:02x} {path}{n}")
            p += ln
pvd, _ = user(16); root = pvd[156:190]
print("vol", pvd[40:72].decode().strip(), "space", struct.unpack_from("<I", pvd, 80)[0])
walk(struct.unpack_from("<I", root, 2)[0], struct.unpack_from("<I", root, 10)[0], "/")
