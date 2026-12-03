"""Compile hooks/ into a blob at 0x80099F30 and patch the exe to use it."""
import json
import os
import struct
import subprocess
import sys
import zlib

sys.path.insert(0, os.path.dirname(__file__))
import iso  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PREBUILT = os.path.join(HERE, "prebuilt")
HOOKS = os.path.join(ROOT, "hooks")
OUT = os.path.join(ROOT, "work", "hooks")


class _Prefix:
    """MIPS toolchain prefix from pepa config (MIPS_PREFIX), resolved when a compiler
    is first called: only build_prebuilt.py compiles, the normal build needs no gcc."""
    def __add__(self, tool):
        from pepa.core import config
        return config.mips_prefix() + tool


GCC = _Prefix()
BLOB_AT = 0x80099F30
BLOB_END = 0x8009E338
TEXT_END = 0x80062D00           # end of the original exe image
CFLAGS = ["-O2", "-G0", "-march=r3000", "-mno-abicalls", "-fno-pic", "-mno-gpopt",
          "-msoft-float", "-fno-builtin", "-fno-tree-loop-distribute-patterns",
          "-nostdlib", "-ffreestanding", "-fno-toplevel-reorder", "-Wall"]

REGION_CFG = {
    "us": {
        "blob_at": 0x80099F30,
        "blob_end": 0x8009E338,
        "text_end": 0x80062D00,
        "nsdz": 14,
        "ld": "hooks.ld",
        "prebuilt_sub": "",
        "dead_specs": [
            (".text.fntdead",  0x80052314, 0x32C),
            (".text.deadload", 0x8003B7F0, 0x230),
            (".text.deadmvn",  0x8003B40C, 0x090),
            (".text.deadmvp",  0x8003B4A4, 0x090),
            (".text.deadvw",   0x80051794, 0x090),
            (".text.deadconv", 0x800385A8, 0x210),
            (".text.dead57",   0x80057D18, 0x124),
            (".text.dead53",   0x800535BC, 0x0AC),
            (".text.dead52",   0x80052F24, 0x0A4),
            (".text.dead47",   0x800477C0, 0x0A8),
            (".text.deadw1",   0x8003BB7C, 0x040),
            (".text.deadw2",   0x8003BB3C, 0x038),
            (".text.deadrev",  0x80048954, 0x4D0),
        ],
        "bss_end_at": 0x80035EA4,
        "bss_end_ins": 0x24639F30,
        "boot_clear_at": 0x80035EC0,
        "hook_load_entry": 0x8003B7E8,
        "hook_lz_entry": 0x80047044,
        "fast_mvn": 0x8003B404,
        "fast_mvp": 0x8003B49C,
        "fast_conv4bpp": 0x80038580,
        "hook_nmenu_kok": 0x80038588,
        "fast_snes_lz": 0x80038590,
        "hook_nmenu_kaz": 0x80038598,
        "hook_title_badge": 0x800385A0,
        "hook_ClearImage": 0x80053254,
        "park_at": 0x8003FE40,
        "hook_wait_entry": 0x8003BB74,
        "hook_wait2_entry": 0x8003BB34,
        "hook_vwait": 0x8005178C,
        "rev_depth_calls": (0x80043A78, 0x8004559C),
    },
    "jp": {
        "blob_at": 0x8009C140,
        "blob_end": 0x800A0548,
        "text_end": 0x80064D00,
        "nsdz": 15,
        "ld": "hooks_jp.ld",
        "prebuilt_sub": "jp",
        "dead_specs": [
            (".text.fntdead",  0x800531D0, 0x32C),
            (".text.deadload", 0x8003B78C, 0x230),
            (".text.deadmvn",  0x8003B3A8, 0x090),
            (".text.deadmvp",  0x8003B440, 0x090),
            (".text.deadvw",   0x800523B0, 0x090),
            (".text.deadconv", 0x800385E4, 0x210),
            (".text.dead57",   0x8005A1A4, 0x124),
            (".text.dead53",   0x80054478, 0x0AC),
            (".text.dead52",   0x80053DE0, 0x0A4),
            (".text.dead47",   0x8004775C, 0x0A8),
            (".text.deadw1",   0x8003BB18, 0x040),
            (".text.deadw2",   0x8003BAD8, 0x038),
            (".text.deadrev",  0x800488D0, 0x4D0),
        ],
        "bss_end_at": 0x80035FF4,
        "bss_end_ins": 0x2463C140,
        "boot_clear_at": 0x80036010,
        "hook_load_entry": 0x8003B784,
        "hook_lz_entry": 0x80046FE0,
        "fast_mvn": 0x8003B3A0,
        "fast_mvp": 0x8003B438,
        "fast_conv4bpp": 0x800385BC,
        "hook_nmenu_kok": 0x800385C4,
        "fast_snes_lz": 0x800385CC,
        "hook_nmenu_kaz": 0x800385D4,
        "hook_title_badge": 0x800385DC,
        "hook_ClearImage": 0x80054110,
        "park_at": 0x8003FDDC,
        "hook_wait_entry": 0x8003BB10,
        "hook_wait2_entry": 0x8003BAD0,
        "hook_vwait": 0x800523A8,
        "rev_depth_calls": (0x80043A14, 0x80045538),
    },
}


def prebuilt_dir(region="us"):
    sub = REGION_CFG[region]["prebuilt_sub"]
    return os.path.join(PREBUILT, sub) if sub else PREBUILT


def j(target):
    return struct.pack("<I", (2 << 26) | ((target >> 2) & 0x3FFFFFF))


def jal(target):
    return struct.pack("<I", (3 << 26) | ((target >> 2) & 0x3FFFFFF))


def ins(*words):
    return b"".join(struct.pack("<I", w) for w in words)


NDZ, MAXBLOB, DZ_SIZE = 4, 3, 52
NSDZ = 14


def deflate(raw):
    """Raw DEFLATE stream (deterministic across CPython and Pyodide 0.25.1)."""
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    return c.compress(raw) + c.flush()


def deflate_tight(raw, iterations=15):
    """Zopfli raw DEFLATE stream (byte-identical between Python zopfli and Pyodide zopfli.js WASM)."""
    import zopfli.zlib
    return zopfli.zlib.compress(raw, numiterations=iterations)[2:-4]


RES_PACK_AT = 0x801FAB00
RES_PACK_MAX = 0x1C00           # 7 KB (<= 4 sectors) at 0x801FAB00..0x801FC6FF; strictly above SLUS sound engine (<= 0x801FA97E) & below spad_stack (0x801FC700)
RES_MAGIC = 0x52455333
NMENU_AT = 0x801E4000
NMENU_MAX = 0xB800              # 46 KB at 0x801E4000..0x801EF7FF (8 KB VRAM stash uses VRAM MoveImage -> 0 bytes above 0x801EF7FF!)


def calc_sig(buf):
    nw = len(buf) // 4
    h = 0x811C9DC5
    for i in range(0, nw, 8):
        w = struct.unpack_from("<I", buf, i * 4)[0]
        h = ((h ^ w) * 16777619) & 0xFFFFFFFF
    if nw:
        w = struct.unpack_from("<I", buf, (nw - 1) * 4)[0]
        h = ((h ^ w) * 16777619) & 0xFFFFFFFF
    return h


def compile_nmenu_code(region="us"):
    """Compile pure-code NMENU binary (zero game data; tables appended at __nmenu_tables)."""
    out_dir = os.path.join(OUT, region) if region != "us" else OUT
    os.makedirs(out_dir, exist_ok=True)
    nmenu_dir = os.path.join(ROOT, "nmenu")
    nm_flags = ["-march=r3000", "-mabi=32", "-mno-abicalls", "-fno-pic", "-G0", "-Os",
                "-Wall", "-Wextra", "-fno-builtin", "-ffreestanding", "-I" + nmenu_dir]
    if region == "jp":
        nm_flags.append("-DREGION_JP")
    o_ent = os.path.join(out_dir, "nmenu_entry.o")
    o_c = os.path.join(out_dir, "nmenu.o")
    elf = os.path.join(out_dir, "nmenu.elf")
    binf = os.path.join(out_dir, "nmenu_code.bin")
    subprocess.check_call([GCC + "gcc"] + nm_flags + ["-c", os.path.join(nmenu_dir, "entry.S"), "-o", o_ent])
    subprocess.check_call([GCC + "gcc"] + nm_flags + ["-c", os.path.join(nmenu_dir, "nmenu.c"), "-o", o_c])
    subprocess.check_call([GCC + "ld", "-T", os.path.join(nmenu_dir, "nmenu.ld"), "-nostdlib",
                           o_ent, o_c, "-o", elf])
    subprocess.check_call([GCC + "objcopy", "-O", "binary", elf, binf])
    syms = {}
    for line in subprocess.check_output([GCC + "nm", elf]).decode().splitlines():
        parts = line.split()
        if len(parts) == 3:
            syms[parts[2]] = int(parts[0], 16) & 0xFFFFFFFF
    code = open(binf, "rb").read()
    tbl_off = syms["__nmenu_tables"] - NMENU_AT
    assert len(code) <= tbl_off and (tbl_off & 3) == 0, f"bad __nmenu_tables offset: {len(code)} vs {tbl_off}"
    code = code + bytes(tbl_off - len(code))
    assert struct.unpack_from("<I", code, 0)[0] == 0x4E4D454E, "bad nmenu magic"
    return code


def build_nmenu(img_or_path, menu_blobs=None, code=None, region=None):
    """Assemble full NMENU binary (prebuilt pure MIPS code + tables extracted from user's disc)
    and compress it -> (raw_bin, dz_bytes, sig). Requires zero compiler tools."""
    import nmenu_data
    if region is None:
        img = img_or_path if hasattr(img_or_path, "files") else iso.Image(img_or_path)
        region = iso.detect_region(img)
    if code is None:
        code = open(os.path.join(prebuilt_dir(region), "nmenu_code.bin"), "rb").read()
    tables = nmenu_data.build_tables_bin(img_or_path, menu_blobs=menu_blobs, region=region)
    raw = code + tables
    assert len(raw) <= NMENU_MAX, f"nmenu.bin too big: {len(raw)} > {NMENU_MAX}"
    assert struct.unpack_from("<I", raw, 0)[0] == 0x4E4D454E, "bad nmenu magic"
    dz = deflate(raw)
    assert zlib.decompress(dz, -15) == raw
    return raw, dz, calc_sig(raw)


def load_prebuilt_ram8():
    return open(os.path.join(PREBUILT, "ram8.bin"), "rb").read()


def load_prebuilt_blob(region="us"):
    pdir = prebuilt_dir(region)
    blob = open(os.path.join(pdir, "hooks_blob.bin"), "rb").read()
    meta = json.load(open(os.path.join(pdir, "hooks_meta.json"), "r"))
    syms = {k: int(v, 16) for k, v in meta["syms"].items()}
    dead = [(int(addr, 16), bytes.fromhex(hx)) for addr, hx in meta["dead"]]
    return blob, syms, dead


def build_res_pack(resources, arcs=None):
    """Build binary ResPack loaded into 0x801FAB00 at boot."""
    offs = [0xFFFF] * iso.TABLE_N
    data = bytearray()
    for i, raw in sorted(resources.items()):
        offs[i] = len(data) // 4
        c = deflate_tight(raw)
        assert zlib.decompress(c, -15) == raw
        data += c + bytes(-len(c) % 4)
    arcs = arcs or {
        "crobgm_off": [0] * 109, "plyr_off": [0] * 8, "rom_off": [0] * 65,
        "map_lba": [0] * 496, "map_sub_ns": [0] * 496, "map_mon_ns": [0] * 496,
    }
    hdr = (struct.pack("<I", RES_MAGIC)
           + struct.pack("<%dH" % iso.TABLE_N, *offs) + b"\x00\x00"
           + struct.pack("<109H", *arcs["crobgm_off"])
           + struct.pack("<8H", *arcs["plyr_off"])
           + struct.pack("<65H", *arcs["rom_off"])
           + struct.pack("<496H", *arcs["map_lba"])
           + bytes(arcs["map_sub_ns"])
           + bytes(arcs["map_mon_ns"]))
    assert len(hdr) % 4 == 0
    pack = hdr + bytes(data)
    assert len(pack) <= RES_PACK_MAX, f"res_pack too big: {len(pack)} > {RES_PACK_MAX}"
    return pack


def compile_ram8():
    """Build standalone 8 MB RAM Mega-Cache module linked at 0x80200000."""
    os.makedirs(OUT, exist_ok=True)
    r8_dir = os.path.join(ROOT, "ram8")
    r8_flags = [f for f in CFLAGS if f != "-O2"] + ["-O2", "-I" + HOOKS]
    o_ent = os.path.join(OUT, "ram8_entry.o")
    o_c = os.path.join(OUT, "ram8.o")
    elf = os.path.join(OUT, "ram8.elf")
    binf = os.path.join(OUT, "ram8.bin")
    subprocess.check_call([GCC + "gcc"] + r8_flags + ["-c", os.path.join(r8_dir, "entry.S"), "-o", o_ent])
    subprocess.check_call([GCC + "gcc"] + r8_flags + ["-c", os.path.join(r8_dir, "ram8.c"), "-o", o_c])
    subprocess.check_call([GCC + "gcc"] + r8_flags + ["-T", os.path.join(r8_dir, "ram8.ld"),
                           "-nostdlib", "-o", elf, o_ent, o_c])
    subprocess.check_call([GCC + "objcopy", "-O", "binary", "-j", ".text", "-j", ".rodata",
                           "-j", ".data", elf, binf])
    raw = open(binf, "rb").read()
    assert len(raw) <= 0x4000, f"ram8.bin too big: {len(raw)} > 16384"
    pad = ((len(raw) + 2047) // 2048) * 2048
    return raw + bytes(pad - len(raw))


def compile_blob(resources, defines=(), dz=(), arcs=None, sdz=(), region="us"):
    """resources: table index -> raw file bytes to embed (DEFLATE).
    dz: list of (table index, nsect, orig bytes, [(orig_off, comp_off, raw)]).
    sdz: list of (table index, comp_nsect, off_sect_in_sdz).
    arcs: dict of archive offset arrays."""
    rc = REGION_CFG[region]
    nsdz = rc["nsdz"]
    out_dir = os.path.join(OUT, region) if region != "us" else OUT
    os.makedirs(out_dir, exist_ok=True)
    cfg = os.path.join(out_dir, "res_cfg.c")
    assert len(dz) <= NDZ
    assert len(sdz) <= nsdz
    ents = []
    for idx, nsect, orig, bl in dz:
        assert len(bl) <= MAXBLOB
        col = lambda j: ", ".join(str(b[j]) for b in bl)  # noqa: E731
        ents.append("{%d, %d, 0, %d, %d, {%s}, {%s}, {%s}}" % (
            idx, nsect, orig, len(bl), col(0), col(1), col(2)))
    sents = ["{%d, %d, 0}" % (idx, ns) for idx, ns, _ in sdz]
    with open(cfg, "w") as f:
        f.write('#include "game.h"\n')
        f.write("typedef struct { u16 idx, nsect; u32 lba, orig, nblob; u32 a[%d], b[%d], c[%d]; } DzEnt;\n"
                % (MAXBLOB, MAXBLOB, MAXBLOB))
        f.write('DzEnt __attribute__((section(".data"))) dz_cfg[%d] = {%s};\n' % (NDZ, ", ".join(ents) or "{0}"))
        f.write("typedef struct { u8 idx, ns; u16 lba; } SdzEnt;\n")
        f.write('SdzEnt __attribute__((section(".data"))) sdz_cfg[%d] = {%s};\n' % (nsdz, ", ".join(sents) or "{0}"))
    elf = os.path.join(out_dir, "hooks.elf")
    # Compile cold glue with -Os and hot decoders/fast paths with -O2
    reg_defs = ("REGION_JP",) if region == "jp" else ()
    base_flags = [f for f in CFLAGS if f != "-O2"] + ["-I" + HOOKS] + ["-D" + d for d in reg_defs + tuple(defines)]
    units = [
        (os.path.join(HOOKS, "start.S"), "-O2"),
        (os.path.join(HOOKS, "inflate_asm.S"), "-O2"),
        (os.path.join(HOOKS, "hooks.c"), "-Os"),
        (os.path.join(HOOKS, "vcache.c"), "-Os"),
        (os.path.join(HOOKS, "inflate.c"), "-Os"),
        (os.path.join(HOOKS, "fast.c"), "-Os"),
        (cfg, "-Os"),
    ]
    objs = []
    for src, opt in units:
        obj = os.path.join(out_dir, os.path.basename(src) + ".o")
        subprocess.check_call([GCC + "gcc", opt] + base_flags + ["-c", src, "-o", obj])
        objs.append(obj)
    cmd = [GCC + "gcc", "-Os"] + base_flags + ["-T", os.path.join(HOOKS, rc["ld"]), "-o", elf] + objs
    subprocess.check_call(cmd)
    binf = os.path.join(out_dir, "hooks.bin")
    subprocess.check_call([GCC + "objcopy", "-O", "binary", "-j", ".text", "-j", ".rodata",
                           "-j", ".data", elf, binf])
    dead_chunks = []
    for sec, addr, cap in rc["dead_specs"]:
        sf = os.path.join(out_dir, sec.lstrip(".") + ".bin")
        subprocess.check_call([GCC + "objcopy", "-O", "binary", "-j", sec, elf, sf])
        raw = open(sf, "rb").read()
        assert len(raw) <= cap, f"{sec} too big: {len(raw)} > {cap}"
        if raw:
            dead_chunks.append((addr, raw))
    syms = {}
    for line in subprocess.check_output([GCC + "nm", elf]).decode().splitlines():
        a, _, n = line.split()
        syms[n] = int(a, 16) & 0xFFFFFFFF
    blob = open(binf, "rb").read()
    assert syms["__blob_end"] <= rc["blob_end"], f"hook blob too big ({syms['__blob_end']:#x} > {rc['blob_end']:#x})"
    return blob, syms, dead_chunks


def patch_exe(exe, pos, blob, syms, irq=True, dz_lbas=(), park=8, res_pos=None, arc_lbas=None, nmenu_info=None, sdz_lbas=(), ram8_pos=None, fntdead=None, dz=None, sdz=None, region=None):
    """Table + grown image carrying the blob + boot clear split + loader hook.
    dz_lbas: per dz_cfg entry the LBA of its DEFLATE copy (None = unplaced).
    dz: optional full [(idx, nsect, orig, [(orig_off, comp_off, raw), ...])] to patch all DzEnt fields.
    sdz: optional full [(idx, ns, off_s)] to patch all SdzEnt fields."""
    region = region or iso.detect_exe_region(exe)
    rc = REGION_CFG[region]
    blob_at = rc["blob_at"]
    nsdz = rc["nsdz"]
    blob = bytearray(blob)
    if dz is not None:
        dz_base = syms["dz_cfg"] - blob_at
        blob[dz_base:dz_base + NDZ * DZ_SIZE] = bytes(NDZ * DZ_SIZE)
        for k, (idx, nsect, orig, bl) in enumerate(dz):
            assert len(bl) <= MAXBLOB
            lba = dz_lbas[k] if k < len(dz_lbas) and dz_lbas[k] is not None else 0
            a = [bl[j][0] if j < len(bl) else 0 for j in range(MAXBLOB)]
            b = [bl[j][1] if j < len(bl) else 0 for j in range(MAXBLOB)]
            c = [bl[j][2] if j < len(bl) else 0 for j in range(MAXBLOB)]
            struct.pack_into("<HHIII3I3I3I", blob, dz_base + k * DZ_SIZE,
                             idx, nsect, lba, orig, len(bl), *a, *b, *c)
    else:
        for k, lba in enumerate(dz_lbas):
            if lba is not None:
                struct.pack_into("<I", blob, syms["dz_cfg"] - blob_at + k * DZ_SIZE + 4, lba)
    if sdz is not None:
        sdz_base = syms["sdz_cfg"] - blob_at
        blob[sdz_base:sdz_base + nsdz * 4] = bytes(nsdz * 4)
        for k, (idx, ns, _off_s) in enumerate(sdz):
            lba = sdz_lbas[k] if k < len(sdz_lbas) and sdz_lbas[k] is not None else 0
            assert lba < 65536, f"sdz lba overflow: {lba}"
            struct.pack_into("<BBH", blob, sdz_base + k * 4, idx, ns, lba)
    else:
        for k, lba in enumerate(sdz_lbas):
            if lba is not None:
                assert lba < 65536, f"sdz lba overflow: {lba}"
                struct.pack_into("<H", blob, syms["sdz_cfg"] - blob_at + k * 4 + 2, lba)
    if res_pos is not None:
        rlba, rsz = res_pos
        rnsect = (rsz + 2047) // 2048
        for name, val in (("res_lba", rlba), ("res_nsect", rnsect)):
            off = syms[name] - blob_at
            assert 0 <= off + 4 <= len(blob), f"{name} not in .data"
            struct.pack_into("<I", blob, off, val)
    if nmenu_info is not None:
        nlba, ndz_sz, nraw_sz, nsig = nmenu_info
        nnsect = (ndz_sz + 2047) // 2048
        off = syms["nmenu_cfg"] - blob_at
        assert 0 <= off + 16 <= len(blob), "nmenu_cfg not in .data"
        struct.pack_into("<4I", blob, off, nlba, nnsect, nraw_sz, nsig)
    if ram8_pos is not None:
        r8lba, r8sz = ram8_pos
        r8ns = (r8sz + 2047) // 2048
        off = syms["ram8_cfg"] - blob_at
        assert 0 <= off + 8 <= len(blob), "ram8_cfg not in .data"
        struct.pack_into("<2I", blob, off, r8lba, r8ns)
    if arc_lbas:
        off = syms["arc_lba"] - blob_at
        for k, lba in enumerate(arc_lbas):
            struct.pack_into("<I", blob, off + k * 4, lba or 0)
    blob = bytes(blob)
    e = bytearray(iso.patch_table(exe, pos, region=region))
    text = e[0x800:]
    assert len(text) == rc["text_end"] - iso.EXE_BASE
    size = blob_at - iso.EXE_BASE + len(blob)
    size = (size + 0x7FF) & ~0x7FF
    img = bytearray(size)
    img[:len(text)] = text
    img[blob_at - iso.EXE_BASE:blob_at - iso.EXE_BASE + len(blob)] = blob

    def put(addr, data):
        o = addr - iso.EXE_BASE
        img[o:o + len(data)] = data

    if fntdead:
        for addr, raw in fntdead:
            put(addr, raw)

    # entry: original BSS loop now ends at the blob
    put(rc["bss_end_at"], ins(rc["bss_end_ins"]))
    bc = syms["boot_clear"]
    put(rc["boot_clear_at"], ins(0x3C080000 | (bc >> 16),  # lui  $t0, hi
                                 0x35080000 | (bc & 0xFFFF),  # ori $t0, lo
                                 0x01004809,               # jalr $t1, $t0
                                 0x00000000))
    # loader
    put(rc["hook_load_entry"], j(syms["hook_load_entry"]) + ins(0))
    put(rc["hook_lz_entry"], j(syms["hook_lz_entry"]) + ins(0))
    # CPU / GPU fast paths
    put(rc["fast_mvn"], j(syms["fast_mvn"]) + ins(0))
    put(rc["fast_mvp"], j(syms["fast_mvp"]) + ins(0))
    put(rc["fast_conv4bpp"], j(syms["fast_conv4bpp"]) + ins(0))
    put(rc["hook_nmenu_kok"], j(syms["hook_nmenu_kok"]) + ins(0))
    put(rc["fast_snes_lz"], j(syms["fast_snes_lz"]) + ins(0))
    put(rc["hook_nmenu_kaz"], j(syms["hook_nmenu_kaz"]) + ins(0))
    put(rc["hook_title_badge"], j(syms["hook_title_badge"]) + ins(0))
    put(rc["hook_ClearImage"], j(syms["hook_ClearImage"]) + ins(0))
    for dc in rc["rev_depth_calls"]:
        put(dc, jal(syms["hook_rev_depth"]))
    # drive idle timer: pause after 8 idle frames instead of 3 minutes, so the
    # head stays where the game's data is instead of reading on across the disc
    if park:
        assert struct.unpack_from("<I", img, rc["park_at"] - iso.EXE_BASE)[0] == 0x24032A31
        put(rc["park_at"], ins(0x24030000 | park))
    if irq:
        put(rc["hook_wait_entry"], j(syms["hook_wait_entry"]) + ins(0))
        put(rc["hook_wait2_entry"], j(syms["hook_wait2_entry"]) + ins(0))
        put(rc["hook_vwait"], j(syms["hook_vwait"]) + ins(0))
    hdr = bytearray(e[:0x800])
    struct.pack_into("<I", hdr, 0x1C, size)
    return bytes(hdr + img)


def ram_extra(exe, res_pack=None, nmenu_raw=None, region=None):
    """What a savestate needs poked: the blob as placed in the final exe (it
    sits in zeroed BSS), plus res_pack (0x801FAB00) and nmenu (0x801E4000)."""
    rc = REGION_CFG[region or iso.detect_exe_region(exe)]
    blob_at, blob_end = rc["blob_at"], rc["blob_end"]
    o = 0x800 + blob_at - iso.EXE_BASE
    out = [{"addr": "%08x" % blob_at, "hex": exe[o:o + blob_end - blob_at].hex()}]
    if res_pack:
        out.append({"addr": "%08x" % RES_PACK_AT, "hex": res_pack.hex()})
    if nmenu_raw:
        out.append({"addr": "%08x" % NMENU_AT, "hex": nmenu_raw.hex()})
    return out
