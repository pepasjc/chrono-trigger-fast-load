"""Rebuild the Chrono Trigger (SLUS-01363) MODE2/2352 image with a new file layout.

The game finds files through its own table in the exe (0x800589DC: name,
*MSF, sector count), the BIOS only through ISO9660 (SYSTEM.CNF -> SLUS). Both
are rewritten here, so files can move and change size freely.

Streaming copy-on-write model:
  - Image reads sectors on demand from a buffered file handle (never loads the
    547 MB disc into RAM).
  - Builder writes only modified/appended sectors (~50 MB) into a copy-on-write
    Overlay (pepa.disc.overlay.Overlay when available, or a byte-identical local
    fallback), leaving untouched movie/data sectors as zero-copy source runs.
"""
import hashlib
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(__file__))
from disc import edc as _edc, fix_form1  # noqa: E402

try:
    from pepa.disc.overlay import Overlay as _PepaOverlay, mark_for_seal as _mark_for_seal
    _HAS_PEPA = True
except ImportError:
    _PepaOverlay = None
    _mark_for_seal = None
    _HAS_PEPA = False

SEC = 2352
SYNC = bytes([0] + [0xFF] * 10 + [0])
FRONT_START, FRONT_END = 23, 5617          # 5617 = DATA directory, untouched (US)
TABLE, TABLE_N, EXE_BASE = 0x800589DC, 0x57, 0x80034500

REGIONS = {
    "us": {
        "exe_path": "/SLUS_013.63",
        "front_end": 5617,
        "table": 0x800589DC,
        "table_n": 0x57,
    },
    "jp": {
        "exe_path": "/SLPS_024.30",
        "front_end": 5551,
        "table": 0x8005AE30,
        "table_n": 0x47,
    },
}


def detect_region(img):
    if "/SLPS_024.30" in img.files:
        return "jp"
    if "/SLUS_013.63" in img.files:
        return "us"
    raise ValueError("Unrecognized Chrono Trigger disc (neither SLUS_013.63 nor SLPS_024.30 found)")


def detect_exe_region(exe):
    o_jp = 0x800 + REGIONS["jp"]["table"] - EXE_BASE + 0x28
    if o_jp + 9 <= len(exe) and exe[o_jp:o_jp + 9] == b"MAIN_EXE\0":
        return "jp"
    return "us"


def bcd(v): return (v // 10) << 4 | v % 10


def msf(lba):
    a = lba + 150
    return bytes([bcd(a // 4500), bcd(a // 75 % 60), bcd(a % 75)])


def unbcd(b): return (b >> 4) * 10 + (b & 15)


# Precomputed empty Mode 2 Form 2 post-gap sector body (bytes 16..2352), matching retail disc
_PAD_FORM2_BODY = bytearray(SEC - 16)
_PAD_FORM2_BODY[0:8] = bytes((0, 0, 0x20, 0)) * 2
struct.pack_into("<I", _PAD_FORM2_BODY, 2348 - 16, _edc(_PAD_FORM2_BODY[:2348 - 16]))
_PAD_FORM2_BODY = bytes(_PAD_FORM2_BODY)


class Image:
    def __init__(self, path):
        self.path = path
        self._f = open(path, "rb", buffering=1 << 20)
        self._f.seek(0, 2)
        size = self._f.tell()
        assert size % SEC == 0, f"image size {size} not a multiple of {SEC}"
        self.nsec = size // SEC
        self.dirs = {}           # path -> (lba, size)
        self.files = {}          # path -> (lba, size)
        self.records = []        # (dir_lba, sector_index, offset, path, is_dir)
        pvd = self.user(16)
        root = pvd[156:190]
        self.root = struct.unpack_from("<I", root, 2)[0]
        self._walk(self.root, struct.unpack_from("<I", root, 10)[0], "")

    def close(self):
        if self._f is not None:
            self._f.close()
            self._f = None

    def sector(self, lba):
        self._f.seek(lba * SEC)
        return self._f.read(SEC)

    def read_sectors(self, lba, count):
        self._f.seek(lba * SEC)
        return self._f.read(count * SEC)

    def user(self, lba):
        return self.sector(lba)[24:24 + 2048]

    def _walk(self, lba, size, path):
        self.dirs[path or "/"] = (lba, size)
        for s in range((size + 2047) // 2048):
            d = self.user(lba + s)
            p = 0
            while p < 2048 and d[p]:
                nl = d[p + 32]
                name = d[p + 33:p + 33 + nl]
                l2, sz = struct.unpack_from("<I", d, p + 2)[0], struct.unpack_from("<I", d, p + 10)[0]
                if name not in (b"\0", b"\1"):
                    n = name.decode("latin1").split(";")[0]
                    full = path + "/" + n
                    isdir = bool(d[p + 25] & 2)
                    self.records.append((lba, s, p, full, isdir))
                    if isdir:
                        self._walk(l2, sz, full)
                    else:
                        self.files[full] = (l2, sz)
                p += d[p]


def make_sector(lba, data, sub, defer_seal=False):
    s = bytearray(SEC)
    s[0:12] = SYNC
    s[12:15] = msf(lba)
    s[15] = 2
    s[16:24] = bytes((0, 0, sub, 0)) * 2
    s[24:24 + len(data)] = data
    if defer_seal and _mark_for_seal is not None:
        _mark_for_seal(s)
        return s
    fix_form1(s)
    return bytes(s)


def make_pad_form2(lba):
    """Mode 2 Form 2 zero post-gap sector (submode 0x20 + valid Form 2 EDC)."""
    s = bytearray(SEC)
    s[0:12] = SYNC
    s[12:15] = msf(lba)
    s[15] = 2
    s[16:SEC] = _PAD_FORM2_BODY
    return s


def relocate(sec, lba):
    s = bytearray(sec)
    s[12:15] = msf(lba)
    return s


class _LocalOverlay:
    """Minimal standalone copy-on-write fallback when pepa.disc.overlay is not installed."""

    def __init__(self, src_path):
        self.src_path = src_path
        self.src = open(src_path, "rb", buffering=1 << 21)
        self.src.seek(0, 2)
        size = self.src.tell()
        self.src_sectors = size // SEC
        self.nsec = self.src_sectors
        self.dirty = {}

    def read_sector(self, s):
        d = self.dirty.get(s)
        if d is not None:
            return d
        if s >= self.src_sectors:
            return bytes(SEC)
        self.src.seek(s * SEC)
        return self.src.read(SEC)

    def sector_for_write(self, s):
        d = self.dirty.get(s)
        if d is None:
            d = self.dirty[s] = bytearray(self.read_sector(s))
            if s >= self.nsec:
                self.nsec = s + 1
        return d

    def seal_marked(self):
        return 0

    def chunks(self, block=1 << 22):
        pos = 0
        keys = sorted(self.dirty)
        i = 0
        while i < len(keys):
            j = i
            while j + 1 < len(keys) and keys[j + 1] == keys[j] + 1:
                j += 1
            if keys[i] > pos:
                self.src.seek(pos * SEC)
                left = (keys[i] - pos) * SEC
                while left:
                    b = self.src.read(min(block, left))
                    assert b
                    left -= len(b)
                    yield b
            yield b"".join(bytes(self.dirty[s]) for s in keys[i:j + 1])
            pos = keys[j] + 1
            i = j + 1
        if pos < self.nsec:
            self.src.seek(pos * SEC)
            left = (self.nsec - pos) * SEC
            while left:
                b = self.src.read(min(block, left))
                assert b
                left -= len(b)
                yield b

    def write(self, path):
        h = hashlib.sha1()
        with open(path, "wb") as f:
            for b in self.chunks():
                f.write(b)
                h.update(b)
        return h.hexdigest()


class Builder:
    """Collects modified/appended sectors in a copy-on-write Overlay."""

    def __init__(self, img, overlay=None):
        self.img = img
        if overlay is not None:
            self.ov = overlay
            self._defer = _mark_for_seal is not None
        elif _HAS_PEPA:
            self.ov = _PepaOverlay(img.path)
            self._defer = True
        else:
            self.ov = _LocalOverlay(img.path)
            self._defer = False
        self.newpos = {}         # path -> (lba, size) for files and dirs

    def put_raw(self, lba, sectors):
        for i, s in enumerate(sectors):
            self._write(lba + i, relocate(s, lba + i))

    def put_raw_range(self, dst_lba, src_lba, count):
        raw = self.img.read_sectors(src_lba, count)
        for i in range(count):
            sec = raw[i * SEC:(i + 1) * SEC]
            self._write(dst_lba + i, relocate(sec, dst_lba + i))

    def put_data(self, lba, data, sub_last=0x89, sub_mid=0x08):
        n = max(1, (len(data) + 2047) // 2048)
        for i in range(n):
            sub = sub_last if i == n - 1 else sub_mid
            chunk = data[i * 2048:(i + 1) * 2048]
            if len(chunk) < 2048:
                chunk = chunk.ljust(2048, b"\0")
            self._write(lba + i, make_sector(lba + i, chunk, sub, defer_seal=self._defer))
        return n

    def _write(self, lba, sec):
        buf = self.ov.sector_for_write(lba)
        buf[:] = sec

    def user(self, lba):
        return bytes(self.ov.read_sector(lba)[24:24 + 2048])

    def patch_user(self, lba, off, data):
        s = self.ov.sector_for_write(lba)
        s[24 + off:24 + off + len(data)] = data
        if self._defer:
            _mark_for_seal(s)
        else:
            fix_form1(s)


def both(v): return struct.pack("<I", v) + struct.pack(">I", v)


def build(img, front, tail, contents, out_path=None, exe_patch=None, fixed=None, overlay=None):
    """front/tail: ordered lists of paths ('/GAME1/MENU.BIN', '/GAME1' for a dir).

    contents: path -> bytes for files whose data changes (else raw copy).
    exe_patch(exe_bytes, positions) -> new exe bytes (positions = path->(lba,size)).
    fixed: path -> (lba, size, payload) where payload is:
      - None: metadata-only (directory record / exe table update)
      - bytes / bytearray: raw 2048-byte user sectors written with submode 0x08
      - list of 2352-byte raw sectors: relocated and written directly
    overlay: optional pepa.disc.overlay.Overlay to populate without writing out_path.
    """
    b = Builder(img, overlay=overlay)
    pos = {}
    rcfg = REGIONS[detect_region(img)]
    exe_path = rcfg["exe_path"]
    front_end = rcfg["front_end"]
    contents = dict(contents)
    if exe_patch:                          # size only; the table comes later
        contents[exe_path] = exe_patch(img_read(img, exe_path), {})

    # --- place extents -----------------------------------------------------
    def size_of(p):
        if p in contents:
            return len(contents[p])
        return (img.dirs if p in img.dirs else img.files)[p][1]

    lba = FRONT_START
    total_front = sum(max((size_of(p) + 2047) // 2048, 1) for p in front if p != "__GAP__")
    assert FRONT_START + total_front <= front_end, f"front region overflows by {FRONT_START + total_front - front_end} sectors"
    front_free = front_end - (FRONT_START + total_front)
    for p in front:
        if p == "__GAP__":
            lba += front_free
            continue
        n = (size_of(p) + 2047) // 2048
        pos[p] = (lba, size_of(p))
        lba += max(n, 1)
    lba2 = img.nsec
    for p in tail:
        n = (size_of(p) + 2047) // 2048
        pos[p] = (lba2, size_of(p))
        lba2 += max(n, 1)
    new_nsec = lba2 + 150 if tail else img.nsec   # pad after appended files
    for p, (l, sz, _) in (fixed or {}).items():
        pos[p] = (l, sz)

    # --- exe (needs positions for its table) --------------------------------
    if exe_patch:
        exe = img_read(img, exe_path)
        contents[exe_path] = exe_patch(exe, pos)
        assert (len(contents[exe_path]) + 2047) // 2048 <= (pos[exe_path][1] + 2047) // 2048

    # --- blank the front region (form1 zero sectors) -----------------------
    zero2048 = bytes(2048)
    for l in range(FRONT_START, front_end):
        b._write(l, make_sector(l, zero2048, 0x08, defer_seal=b._defer))

    # --- write files -------------------------------------------------------
    for p, (l, sz) in pos.items():
        if p in img.dirs:
            continue
        if fixed and p in fixed:
            payload = fixed[p][2]
            if payload is not None:
                if isinstance(payload, (bytes, bytearray, memoryview)):
                    b.put_data(l, payload, sub_last=0x08, sub_mid=0x08)
                else:
                    b.put_raw(l, payload)
            continue
        if p in contents:
            b.put_data(l, contents[p])
        else:
            ol, osz = img.files[p]
            n = (osz + 2047) // 2048
            b.put_raw_range(l, ol, n)

    # --- directories: copy, then fix records --------------------------------
    for p, (l, sz) in pos.items():
        if p in img.dirs:
            ol, osz = img.dirs[p]
            b.put_raw_range(l, ol, (osz + 2047) // 2048)
    dirpos = {d: pos.get(d, (img.dirs[d][0], img.dirs[d][1])) for d in img.dirs}
    for dlba, s, off, path, isdir in img.records:
        parent = path.rsplit("/", 1)[0] or "/"
        plba = dirpos[parent][0]
        if path in pos:
            nl, nsz = pos[path]
            b.patch_user(plba + s, off + 2, both(nl) + both(nsz if not isdir else img.dirs[path][1]))

    # '.' and '..' of every directory
    for d, (l, sz) in dirpos.items():
        par = d.rsplit("/", 1)[0] or "/"
        rec = b.user(l)
        dl = rec[0]
        b.patch_user(l, 2, both(l))
        b.patch_user(l, dl + 2, both(dirpos[par][0]))

    # path tables (L at 18/19, M at 20/21): entries in the original order
    pvd = img.user(16)
    ptsize = struct.unpack_from("<I", pvd, 132)[0]
    names = {}
    for d in img.dirs:
        names[img.dirs[d][0]] = d
    for tl, big in ((18, False), (19, False), (20, True), (21, True)):
        pt = bytearray(b.user(tl))
        p = 0
        while p < ptsize:
            nl = pt[p]
            olba = struct.unpack_from(">I" if big else "<I", pt, p + 2)[0]
            d = names[olba]
            struct.pack_into(">I" if big else "<I", pt, p + 2, dirpos[d][0])
            p += 8 + nl + (nl & 1)
        b.patch_user(tl, 0, bytes(pt))

    # volume space size
    b.patch_user(16, 80, both(new_nsec))
    for l in range(lba2, new_nsec):
        b._write(l, make_pad_form2(l))
    b.ov.nsec = new_nsec

    # Seal all deferred Form 1 sectors in one vectorized NumPy pass
    b.ov.seal_marked()

    if out_path is not None:
        b.ov.write(out_path)
        with open(os.path.splitext(out_path)[0] + ".cue", "w") as f:
            f.write(f'FILE "{os.path.basename(out_path)}" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n')
    return pos, front_free


def img_read(img, path):
    l, sz = img.files[path]
    n = (sz + 2047) // 2048
    raw = img.read_sectors(l, n)
    mv = memoryview(raw)
    return b"".join(mv[i * SEC + 24:i * SEC + 24 + 2048] for i in range(n))[:sz]


# --- exe file table ----------------------------------------------------------
def table_names(exe, region=None):
    rcfg = REGIONS[region or detect_exe_region(exe)]
    t = exe[0x800:]
    out = []
    for i in range(rcfg["table_n"]):
        o = rcfg["table"] - EXE_BASE + i * 0x28
        out.append(t[o:o + 32].split(b"\0")[0].decode())
    return out


def table_name_of(path):
    """'/GAME1/MENU.BIN' -> 'GAME1_MENU_BIN' (the table's naming)."""
    if path.upper() == "/SLPS_024.30":
        return "MAIN_EXE"
    return path.strip("/").replace("/", "_").replace(".", "_").upper()


def patch_table(exe, pos, region=None):
    """Point every table entry at its file's new LBA and sector count."""
    region = region or detect_exe_region(exe)
    rcfg = REGIONS[region]
    e = bytearray(exe)
    names = table_names(exe, region=region)
    byname = {table_name_of(p): v for p, v in pos.items()}
    for i, n in enumerate(names):
        if n not in byname:
            continue
        lba, size = byname[n]
        o = 0x800 + rcfg["table"] - EXE_BASE + i * 0x28
        p = struct.unpack_from("<I", e, o + 32)[0]
        e[0x800 + p - EXE_BASE:0x800 + p - EXE_BASE + 3] = msf(lba)
        struct.pack_into("<I", e, o + 36, (size + 2047) // 2048)
    return bytes(e)
