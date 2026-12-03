"""Split an overlay file into its LZ16 blobs (each starts on a 2 KB boundary)."""
import struct, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from lz16 import decompress


def blobs(d):
    out, off = [], 0
    while off < len(d):
        size = struct.unpack_from("<I", d, off)[0]
        if size == 0 or size > 0x200000:
            out.append((off, None, len(d) - off, None)); break
        try:
            dec, used = decompress(d, off)
        except Exception:
            out.append((off, None, len(d) - off, None)); break
        out.append((off, dec, used, size))
        off = (off + used + 2047) // 2048 * 2048
    return out


if __name__ == "__main__":
    import zlib
    for f in sys.argv[1:]:
        d = open(f, "rb").read()
        print(os.path.basename(f), hex(len(d)))
        for off, dec, used, size in blobs(d):
            if dec is None:
                print("   %06x raw %d" % (off, used)); continue
            print("   %06x lz16 %7d -> %7d (%.0f%%)  zlib9 %7d" % (off, used, size, 100 * used / size, len(zlib.compress(dec, 9))))
