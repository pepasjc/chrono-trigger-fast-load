"""The game's 16-bit LZ (decompressor at 0x80047044).

Stream: u32 output size in bytes, then items. Every 8 items a u16 control
word (only its low byte is used; bit=1 literal u16, bit=0 back-reference).
Back-reference u16 v: distance (v >> 5) halfwords, length (v & 31) + 1
halfwords + 1 (the loop runs len+1 times). Distance reaching before the
output start reads zeros.
"""
import struct


def decompress(src, off=0):
    out_size = struct.unpack_from("<I", src, off)[0]
    p = off + 4
    out = bytearray()
    flags = 0
    while len(out) < out_size:
        flags >>= 1
        if not flags & 0x100:
            flags = struct.unpack_from("<H", src, p)[0] | 0xFF00
            p += 2
        v = struct.unpack_from("<H", src, p)[0]
        p += 2
        if flags & 1:
            out += struct.pack("<H", v)
        else:
            dist = (v >> 5) * 2
            n = (v & 31) + 2
            for _ in range(n):
                s = len(out) - dist
                out += out[s:s + 2] if s >= 0 else b"\0\0"
    return bytes(out[:out_size]), p - off


def compress(data):
    """Encoder for the format above (greedy, hash-chained, halfword units)."""
    if len(data) & 1:
        data = data + b"\0"
    hw = [data[i] | data[i + 1] << 8 for i in range(0, len(data), 2)]
    n = len(hw)
    out = bytearray(struct.pack("<I", len(data)))
    chains = {}
    items = []
    i = 0
    while i < n:
        best_len, best_d = 0, 0
        if i + 1 < n:
            key = (hw[i], hw[i + 1])
            for j in reversed(chains.get(key, [])[-64:]):
                d = i - j
                if d > 2047:
                    break
                l = 0
                while l < 33 and i + l < n and hw[j + l] == hw[i + l]:
                    l += 1
                if l > best_len:
                    best_len, best_d = l, d
                    if l == 33:
                        break
        step = best_len if best_len >= 2 else 1
        if best_len >= 2:
            items.append((0, (best_d << 5) | (best_len - 2)))
        else:
            items.append((1, hw[i]))
        for k in range(i, i + step):
            if k + 1 < n:
                chains.setdefault((hw[k], hw[k + 1]), []).append(k)
        i += step
    for g in range(0, len(items), 8):
        grp = items[g:g + 8]
        flags = sum(1 << b for b, (lit, _) in enumerate(grp) if lit)
        out += struct.pack("<H", flags)
        for _, v in grp:
            out += struct.pack("<H", v)
    return bytes(out)
