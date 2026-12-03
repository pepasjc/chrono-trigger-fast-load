"""VRAM dump from a Beetle state: image + 64x64-block usage map."""
import struct, sys, os
import numpy as np
from PIL import Image


def vram_of(s):
    p = 32
    while p < len(s):
        name = s[p:p + 32].split(b"\0")[0]
        sz = struct.unpack_from("<I", s, p + 32)[0]
        if not name:
            break
        if name == b"GPU":
            q, e = p + 36, p + 36 + sz
            while q < e:
                nl = s[q]; vn = s[q + 1:q + 1 + nl]; vs = struct.unpack_from("<I", s, q + 1 + nl)[0]
                if vn == b"&GPURAM[0][0]":
                    return np.frombuffer(s[q + 5 + nl:q + 5 + nl + vs], np.uint16).reshape(512, 1024)
                q += 5 + nl + vs
        p += 36 + sz


def to_img(v):
    r = ((v & 31) << 3).astype(np.uint8); g = (((v >> 5) & 31) << 3).astype(np.uint8); b = (((v >> 10) & 31) << 3).astype(np.uint8)
    return Image.fromarray(np.dstack([r, g, b]))
