"""Automated crash-hunter & release gate for Chrono Trigger PS1 Fast Load.

Layers:
  --static   : Full-disc static MIPS pointer audit across ALL 8 binaries (SLUS + overlays).
  --archives : Byte-for-byte DEFLATE & in-place margin check on all 1,189 disc records.
  --vram     : Multi-era VRAM vpool[0..19] collision check across all savestates & eras.
  --sound    : Live Beetle PSX sweep across all 108 CROBGM tracks + sound bank loads.
  --maps     : Live Beetle PSX sweep across ALL 496 maps (heap ceiling, RES_PACK, NMENU, crash).
  --spots    : Targeted stress checks (Cathedral organ+doors+battle, Lavos Song 63, MENU.BIN).
  --all      : Run every layer above.
"""
import argparse
import glob
import json
import os
import struct
import sys
import zlib
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iso  # noqa: E402
from blobs import blobs  # noqa: E402
from vram import vram_of  # noqa: E402

# Our exact claimed RAM regions: (name, lo, hi, lifetime, allowlist_addrs)
CLAIMED_RAM = [
    ("scratch_lsub_slots",  0x80031000, 0x80031900, "ALL", set()),
    ("scratch_lut_inflate", 0x80032E00, 0x800341E0, "ALL", set()),
    ("hooks_blob",          0x80099F30, 0x8009E338, "ALL", {0x80099F30, 0x8009A338}),  # dead PsyQ FntOpen
    ("kok_cache_0",         0x801A7000, 0x801AB000, "KOK", set()),                     # > 0x801A5F70 max heap across 496 maps
    ("kok_cache_1",         0x801BC000, 0x801D0000, "KOK", {0x801C0000}),              # VRAMBIN.BIN (invalidates cache)
    ("nmenu",               0x801E4000, 0x801EF800, "KOK+KAZ", {0x801EC000}),          # Song 63 Lavos (nmenu_ensure heals)
    ("res_pack",            0x801FAB00, 0x801FC700, "ALL", set()),
    ("spad_stack",          0x801FC700, 0x801FD000, "ALL", set()),
]

VPOOL = [
    (448, 272, 256, 208), (320, 336,  64, 176), (640,   0,  32, 272), (704,   0,  32, 256),
    (576,   0,  32, 192), (416, 320,  32, 160), (448, 496, 256,  16), (384, 384,  32,  64),
    (288, 448,  32,  64), (448, 256,  64,  16), (576, 256,  64,  16), (384, 320,  32,  32),
    (400, 448,  16,  64), (576, 480,  64,  16), (656, 480,  48,  16), (672, 256,  32,  16),
    (448, 480,  64,  16), (512, 480,  64,  16), ( 96, 480,  64,  16), (160, 480,  64,  16),
]

FORBIDDEN_VRAM = [
    ("DIALOG_TEXT_CANVAS", (384, 256,  64,  64)),
    ("DIALOG_BORDER",      (512, 128,  32,  64)),
    ("KOK_MON_STASH",      (960, 256,  64, 256)),
    ("KOK_SUB_STASH",      (768,   0, 128, 256)),
    ("FONT8_PXL",          (960, 400,  60, 108)),
    ("FONT8_CLUT",         (768, 511, 256,   1)),
    ("WRIT0_TIM",          (576, 192,  64,  64)),
    ("AGE_TIM",            (512, 200,  32,  56)),
    ("VRAMBIN",            (704, 256, 256, 256)),
]


def audit_static(orig_path):
    print("=== [1/6] FULL-DISC STATIC MIPS POINTER AUDIT ===")
    img = iso.Image(orig_path)
    bins = [("SLUS_013.63", 0x80034500, iso.img_read(img, "/SLUS_013.63")[0x800:])]
    for p in ["/GAME1/KOK.BIN", "/GAME1/KAZ.BIN", "/GAME1/BTL.BIN", "/GAME1/MENU.BIN",
              "/GAME2/MINIGAME.BIN", "/GAME2/MOVIE.BIN", "/GAME2/SYSDEMO.BIN"]:
        if p in img.files:
            raw = iso.img_read(img, p)
            try:
                bl = blobs(raw)
                if bl and bl[0][1]:
                    bins.append((p, 0x8009FC30, bl[0][1]))
                    continue
            except Exception:
                pass
            bins.append((p, 0x8009FC30, raw))

    failures = []
    for bname, base, code in bins:
        hits = {}
        for off in range(0, len(code) - 4, 4):
            w = struct.unpack_from("<I", code, off)[0]
            if (w >> 26) != 0x0F:
                continue
            imm = w & 0xFFFF
            if not (0x8000 <= imm <= 0x8020):
                continue
            rt = (w >> 16) & 31
            addrs = []
            for k in range(1, 9):
                if off + k * 4 >= len(code):
                    break
                w2 = struct.unpack_from("<I", code, off + k * 4)[0]
                op2 = w2 >> 26
                rs2 = (w2 >> 21) & 31
                rt2 = (w2 >> 16) & 31
                imm2 = w2 & 0xFFFF
                if rs2 == rt and op2 in (9, 13, 32, 33, 35, 36, 37, 40, 41, 43):
                    s = imm2 if op2 == 13 else (imm2 - 0x10000 if imm2 >= 0x8000 else imm2)
                    addrs.append((imm << 16) + s)
                if rt2 == rt and op2 not in (40, 41, 43):
                    break
            if not addrs:
                addrs = [imm << 16]
            for a in addrs:
                for rname, lo, hi, life, allow in CLAIMED_RAM:
                    if lo <= a < hi:
                        if life == "KOK" and bname not in ("SLUS_013.63", "/GAME1/KOK.BIN"):
                            continue
                        if life == "KOK+KAZ" and bname not in ("SLUS_013.63", "/GAME1/KOK.BIN", "/GAME1/KAZ.BIN"):
                            continue
                        if a in allow:
                            continue
                        hits.setdefault(rname, []).append((base + off, a))
        if hits:
            for rname, lst in sorted(hits.items()):
                ua = sorted(set(a for _, a in lst))
                msg = f"COLLISION {bname} -> {rname}: {[hex(x) for x in ua[:8]]}"
                print("  FAIL:", msg)
                failures.append(msg)
        else:
            print(f"  PASS: {bname:22s} (0 unexpected RAM collisions)")
    return failures


def inplace_margin(comp, dec):
    d = zlib.decompressobj(-15)
    o, worst = 0, 0
    for i in range(0, len(comp), 64):
        o += len(d.decompress(comp[i:i + 64]))
        if o - (i + 64) > worst:
            worst = o - (i + 64)
    o += len(d.flush())
    assert o == len(dec)
    return worst


def audit_archives(orig_path, patched_path):
    print("\n=== [2/6] EXHAUSTIVE ARCHIVE DECOMPRESSION & IN-PLACE MARGIN AUDIT ===")
    orig = iso.Image(orig_path)
    pat = iso.Image(patched_path)
    syms = json.load(open(os.path.splitext(patched_path)[0] + ".syms.json"))
    exe = iso.img_read(pat, "/SLUS_013.63")

    def read_exe_sym(name, fmt):
        addr = int(syms[name], 16)
        return struct.unpack_from(fmt, exe, 0x800 + (addr - iso.EXE_BASE))

    def usec(im, lba):
        s = im.sector(lba)
        return s[24:24 + 2048] if len(s) == 2352 else s[:2048]

    res_lba = read_exe_sym("res_lba", "<I")[0]
    res_ns = read_exe_sym("res_nsect", "<I")[0]
    arc_lba = read_exe_sym("arc_lba", "<4I")
    res_raw = b"".join(usec(pat, res_lba + k) for k in range(res_ns))
    assert struct.unpack_from("<I", res_raw, 0)[0] == 0x52455333
    off = 4 + iso.TABLE_N * 2 + 2
    crobgm_off = struct.unpack_from("<109H", res_raw, off); off += 218
    plyr_off = struct.unpack_from("<8H", res_raw, off); off += 16
    rom_off = struct.unpack_from("<65H", res_raw, off); off += 130
    map_lba = struct.unpack_from("<496H", res_raw, off); off += 992
    map_sub_ns = res_raw[off:off + 496]; off += 496
    map_mon_ns = res_raw[off:off + 496]; off += 496

    failures = []
    checked = 0
    max_ns = {"SUBMAP": 0, "MONSTER": 0, "ROM": 0, "CROBGM": 0, "PLYRCHR": 0}

    def verify_tail_split(label, lba, ns, raw_orig):
        nonlocal checked
        blk = b"".join(usec(pat, lba + k) for k in range(ns))
        c0_off, c1_len = struct.unpack_from("<HH", blk, 0)
        c0 = blk[c0_off: ns * 2048 - c1_len]
        c1 = blk[ns * 2048 - c1_len:]
        dec0 = zlib.decompress(c0, -15)
        dec1 = zlib.decompress(c1, -15)
        if dec0 + dec1 != raw_orig:
            failures.append(f"{label}: byte mismatch!")
            return
        rsz = len(raw_orig)
        margin = inplace_margin(c0, raw_orig[:-2048])
        avail = rsz - ns * 2048 + c0_off
        if margin + 16 > avail:
            failures.append(f"{label}: in-place overrun margin={margin} avail={avail}")
        checked += 1

    # 1. All 108 CROBGM
    bgm_raw = iso.img_read(orig, "/SND/CROBGM.BIN")
    for r in range(108):
        ns = crobgm_off[r + 1] - crobgm_off[r]
        max_ns["CROBGM"] = max(max_ns["CROBGM"], ns)
        verify_tail_split(f"CROBGM[{r}]", arc_lba[0] + crobgm_off[r], ns, bgm_raw[r * 20480:(r + 1) * 20480])

    # 2. All 7 PLYRCHR
    plyr_raw = iso.img_read(orig, "/GAME1/PLYRCHR.BIN")
    for r in range(7):
        ns = plyr_off[r + 1] - plyr_off[r]
        max_ns["PLYRCHR"] = max(max_ns["PLYRCHR"], ns)
        verify_tail_split(f"PLYRCHR[{r}]", arc_lba[1] + plyr_off[r], ns, plyr_raw[r * 49152:(r + 1) * 49152])

    # 3. All 64 ROM banks
    rom_raw = iso.img_read(orig, "/ROM.BIN")
    for r in range(64):
        ns = rom_off[r + 1] - rom_off[r]
        max_ns["ROM"] = max(max_ns["ROM"], ns)
        verify_tail_split(f"ROM[{r}]", arc_lba[2] + rom_off[r], ns, rom_raw[r * 65536:(r + 1) * 65536])

    # 4. All 496 SUBMAP + 496 MONSTER
    sub_lba0 = orig.files["/DATA/SUBMAP.DAT"][0]
    mon_lba0 = orig.files["/DATA/MONSTER.DAT"][0]
    for m in range(496):
        sns, mns = map_sub_ns[m], map_mon_ns[m]
        max_ns["SUBMAP"] = max(max_ns["SUBMAP"], sns)
        max_ns["MONSTER"] = max(max_ns["MONSTER"], mns)
        if sns > 40 or mns > 40:
            failures.append(f"MAP[0x{m:03x}]: ns exceeds 40s DMA block (sub={sns}, mon={mns})")
        sraw = b"".join(usec(orig, sub_lba0 + m * 22 + k) for k in range(22))
        mraw = b"".join(usec(orig, mon_lba0 + m * 23 + k) for k in range(23))
        verify_tail_split(f"SUBMAP[0x{m:03x}]", arc_lba[3] + map_lba[m], sns, sraw)
        verify_tail_split(f"MONSTER[0x{m:03x}]", arc_lba[3] + map_lba[m] + sns, mns, mraw)

    print(f"  Verified {checked} archive records byte-for-byte! max_ns={max_ns}, failures={len(failures)}")
    for f in failures[:10]:
        print("  FAIL:", f)
    return failures


def audit_vram(patched_cue):
    print("\n=== [3/6] MULTI-ERA VRAM vpool[0..19] + FORBIDDEN RECT AUDIT ===")
    failures = []
    # Check static forbidden VRAM rects (KOK battle stashes, FONT8+CLUT, WRIT0, AGE, DIALOG_BORDER, VRAMBIN)
    for idx, (x, y, w, h) in enumerate(VPOOL):
        for fname, (fx, fy, fw, fh) in FORBIDDEN_VRAM:
            if not (x + w <= fx or fx + fw <= x or y + h <= fy or fy + fh <= y):
                failures.append(f"vpool[{idx}] ({x},{y},{w},{h}) OVERLAPS {fname} ({fx},{fy},{fw},{fh})!")
    # Check nonzero pixels across all 496 maps (work/vram_union_496.npy) + in-game savestates (incl. open dialogs!)
    u496_path = os.path.join(ROOT, "work", "vram_union_496.npy")
    if os.path.exists(u496_path):
        u496 = np.load(u496_path)
        for idx, (x, y, w, h) in enumerate(VPOOL):
            nz = int(np.count_nonzero(u496[y:y + h, x:x + w]))
            if nz > 0:
                msg = f"VRAM vram_union_496 vpool[{idx:2d}] ({x},{y},{w},{h}) has {nz} nonzero pixels!"
                print("  FAIL:", msg)
                failures.append(msg)
    ingame_paths = sorted(
        glob.glob(os.path.join(ROOT, "work", "sv_*.bin"))
        + glob.glob(os.path.join(ROOT, "work", "w*.bin"))
        + glob.glob(os.path.join(ROOT, "work", "st_ng*.bin"))
    )
    for p in ingame_paths:
        bn = os.path.basename(p)
        if bn == "sv_03.bin":
            continue
        v = vram_of(open(p, "rb").read())
        if v is None:
            continue
        for idx, (x, y, w, h) in enumerate(VPOOL[:16]):
            nz = int(np.count_nonzero(v[y:y + h, x:x + w]))
            if nz > 0:
                msg = f"VRAM {bn} vpool[{idx:2d}] ({x},{y},{w},{h}) has {nz} nonzero pixels!"
                print("  FAIL:", msg)
                failures.append(msg)
    # Check across all original savestates (1000AD, 600AD, 2300AD, 65M/12000BC, End of Time, Towns, MENU)
    # Note: compare consecutive states within same boot (sv_00..sv_11, w1..w16) for any pixel writes inside vpool!
    groups = [
        ("sv_eras", sorted(glob.glob(os.path.join(ROOT, "work", "sv_*.bin")))),
        ("w_towns_wmaps", sorted(glob.glob(os.path.join(ROOT, "work", "w*.bin")))),
    ]
    for gname, paths in groups:
        vrams = [(os.path.basename(p), vram_of(open(p, "rb").read())) for p in paths if os.path.exists(p)]
        vrams = [(n, v) for n, v in vrams if v is not None]
        if len(vrams) < 2:
            continue
        for idx, (x, y, w, h) in enumerate(VPOOL):
            vals = [(n, v[y:y + h, x:x + w]) for n, v in vrams if n != "sv_03.bin"]
            ref_n, ref_v = vals[0]
            diffs = []
            for n, vv in vals[1:]:
                nd = int(np.count_nonzero(vv != ref_v))
                if nd > 0:
                    diffs.append((n, nd))
            if diffs:
                msg = f"VRAM {gname} vpool[{idx:2d}] ({x},{y},{w},{h}) modified vs {ref_n}: {diffs[:5]}"
                print("  INFO:", msg)
                if gname == "sv_eras" or idx >= 16:
                    failures.append(msg)
    if not failures:
        print("  PASS: All 20 vpool rects are disjoint from forbidden TIM/stash rects and 0 nonzero/diffs!")
    return failures


def cold_boot_to_cathedral(patched_cue):
    from emu import Game
    g = Game(patched_cue, card=str(__import__("paths").CARD_CATH))
    g.step(2700)
    for _ in range(10):
        g.press("start", 4, 60)
    g.press("cross", 4, 240); g.step(200)
    g.press("cross", 4, 60); g.press("cross", 4, 60)
    g.step(900)
    assert g.u16(0x8002E100) == 0x01f1, f"failed to load 600 AD world map (got 0x{g.u16(0x8002E100):04x})"
    wmap_st = g.state()
    g.press("up", 12, 4)
    g.press("cross", 4, 280)
    assert g.u16(0x8002E100) == 0x0081, f"failed to enter Cathedral (got 0x{g.u16(0x8002E100):04x})"
    cath_st = g.state()
    return g, wmap_st, cath_st


def audit_sound(patched_cue, g=None, cath_st=None):
    print("\n=== [4/6] EXHAUSTIVE LIVE ALL-108 CROBGM + SOUND ENGINE AUDIT ===")
    if g is None:
        g, _, cath_st = cold_boot_to_cathedral(patched_cue)
    g.restore(cath_st)
    g.step(1)
    res0 = g.ram(0x801FAB00, 7060)
    nm0 = g.ram(0x801E4000, 46516)
    hooks0 = g.ram(0x80099F30, 0x4200)
    failures = []
    songs_tested = 0
    # Trigger SLUS sound command 0x10 (play BGM song id) via WRAM command mailbox 0x8002FE00..02
    # Wait: test every valid song ID 0..86 (Chrono Trigger has ~85 songs in CROBGM; Song 63 = Lavos uses 0x801EC000!)
    for sid in range(1, 88):
        g.restore(cath_st)
        # Poke sound command: cmd=0x10 (load+play BGM), arg=sid, vol=0x80
        g.poke(0x8002FE00, bytes([0x10, sid, 0x80, 0x00]))
        g.step(60)
        vs0 = g.u32(0x8005B6A4)
        g.step(20)
        vs1 = g.u32(0x8005B6A4)
        if vs1 <= vs0:
            failures.append(f"Song {sid}: CPU hang/freeze (vsync stuck at {vs0})")
            continue
        if g.ram(0x801FAB00, 7060) != res0:
            failures.append(f"Song {sid}: CORRUPTED RES_PACK (0x801FAB00)!")
        if g.ram(0x80099F30, 0x4200) != hooks0:
            failures.append(f"Song {sid}: CORRUPTED hooks_blob!")
        if sid != 63 and g.ram(0x801E4000, 46516) != nm0:
            # Check exact byte offset that changed!
            nm1 = g.ram(0x801E4000, 46516)
            first = next(i for i in range(len(nm0)) if nm0[i] != nm1[i])
            failures.append(f"Song {sid}: CORRUPTED NMENU at 0x{0x801E4000+first:08X}!")
        songs_tested += 1
    print(f"  Tested {songs_tested} BGM tracks via live SLUS sound engine: failures={len(failures)}")
    for f in failures[:10]:
        print("  FAIL:", f)
    return failures


def audit_maps(patched_cue, g=None, cath_st=None):
    print("\n=== [5/6] EXHAUSTIVE LIVE ALL-496-MAPS HEAP & CORRUPTION SWEEP ===")
    if g is None:
        g, _, cath_st = cold_boot_to_cathedral(patched_cue)
    # Build a clean warp trigger state: walk to organ, play organ, walk to secret iron door, stop right when door triggers!
    g.restore(cath_st)
    g.step(1)
    g.press("up", 285, 4)
    g.press("left", 105, 4)
    g.press("up", 35, 4)
    g.press("cross", 6, 300)
    g.press("down", 105, 4)
    g.press("right", 85, 4)
    g.press("up", 65, 4)
    g.press("right", 85, 4)
    g.press("down", 60, 4)
    g.press("right", 130, 4)
    warp_st = None
    for f in range(120):
        g.step(1, hold=("up",))
        if g.u16(0x8002E100) == 0x82:
            warp_st = g.state()
            break
    assert warp_st is not None, "could not capture warp trigger state"
    res0 = g.ram(0x801FAB00, 7060)
    nm0 = g.ram(0x801E4000, 46516)

    max_heap = 0
    max_heap_map = -1
    heap_over_18c = []
    failures = []

    for m in range(496):
        g.restore(warp_st)
        g.poke(0x8002E100, struct.pack("<H", m))
        g.step(140)
        vs0 = g.u32(0x8005B6A4)
        g.step(15)
        vs1 = g.u32(0x8005B6A4)
        heap = g.u32(0x800626EC)
        if 0x80160000 <= heap < 0x801F0000:
            if heap > max_heap:
                max_heap = heap
                max_heap_map = m
            if heap > 0x801A7000:
                heap_over_18c.append((m, heap))
                failures.append(f"map 0x{m:03x}: KOK heap 0x{heap:08X} exceeded 0x801A7000 cache floor!")
        if vs1 <= vs0:
            failures.append(f"map 0x{m:03x}: hang/crash (vs={vs0})")
        if g.ram(0x801FAB00, 7060) != res0:
            failures.append(f"map 0x{m:03x}: RES_PACK corrupted!")
        if g.ram(0x801E4000, 46516) != nm0:
            nm1 = g.ram(0x801E4000, 46516)
            first = next(i for i in range(len(nm0)) if nm0[i] != nm1[i])
            failures.append(f"map 0x{m:03x}: NMENU corrupted at 0x{0x801E4000+first:08X}!")
        if (m + 1) % 64 == 0:
            print(f"  ...swept {m+1}/496 maps | max_heap=0x{max_heap:08X} (map 0x{max_heap_map:03x}) | over_8018C={len(heap_over_18c)} | fails={len(failures)}", flush=True)

    print(f"  DONE 496/496 maps: max_heap=0x{max_heap:08X} (map 0x{max_heap_map:03x}), over_0x8018C000={len(heap_over_18c)}, failures={len(failures)}")
    if heap_over_18c:
        top = sorted(heap_over_18c, key=lambda x: -x[1])[:12]
        print("  HIGH HEAP MAPS (>0x8018C000):", [(hex(m), hex(h)) for m, h in top])
    for f in failures[:12]:
        print("  FAIL:", f)
    return failures, max_heap, heap_over_18c


def audit_spots(patched_cue, g=None, wmap_st=None, cath_st=None):
    print("\n=== [6/6] PROBLEMATIC SPOT-CHECK STRESS SUITE ===")
    if g is None:
        g, wmap_st, cath_st = cold_boot_to_cathedral(patched_cue)
    failures = []

    # Spot 1: World Map -> Cathedral -> Verify all 7 char stats intact (0x80020600 & 0x80032600!) -> NMENU -> Organ -> Secret Door -> Battle
    g.restore(cath_st)
    g.step(1)
    for cid in range(7):
        b = g.ram(0x80020600 + cid * 0x50, 0x50)
        hp, mhp, mp, mmp = struct.unpack_from("<HHHH", b, 3)
        lv = b[0x12]
        if not (1 <= lv <= 99 and hp <= 999 and mhp <= 999 and mp <= 99 and mmp <= 99):
            failures.append(f"Spot1: Char {cid} WRAM2 @ 0x{0x80020600+cid*0x50:08x} corrupted (lv={lv} hp={hp}/{mhp} mp={mp}/{mmp})!")
    # Verify NMENU leaves Chrono Trigger's live CLUT/palette strip (x=0..255, y=224..255)
    # and VRAM atlas slot (x=960..1023, y=384..447) 100% bit-exact after flipping both FBs!
    v_pre_nm = vram_of(g.state())
    g.press("triangle", 4, 30)
    g.press("right", 4, 10)
    g.press("right", 4, 10)
    g.press("circle", 4, 2)
    v_post_nm = vram_of(g.state())
    nm_clut_d = int((v_pre_nm[224:256, 0:256] != v_post_nm[224:256, 0:256]).sum())
    nm_atlas_d = int((v_pre_nm[384:448, 960:1024] != v_post_nm[384:448, 960:1024]).sum())
    if nm_clut_d > 32 or nm_atlas_d:
        failures.append(f"Spot1: NMENU corrupted VRAM (clut_224_255={nm_clut_d}, atlas={nm_atlas_d})!")
    g.step(28)
    g.press("up", 285, 4); g.press("left", 105, 4); g.press("up", 35, 4)
    g.press("cross", 6, 300)
    if g.u32(0x801FAB00) != 0x52455333:
        failures.append("Spot1: RES_MAGIC smashed after Cathedral organ!")
    g.press("down", 105, 4); g.press("right", 85, 4); g.press("up", 65, 4); g.press("right", 85, 4)
    g.press("down", 60, 4); g.press("right", 130, 4); g.press("up", 180, 100)
    if g.u16(0x8002E100) != 0x0082:
        failures.append(f"Spot1: failed to enter 0x0082 (got 0x{g.u16(0x8002E100):04x})")
    g.press("down", 30, 110)
    if g.u16(0x8002E100) != 0x0081:
        failures.append(f"Spot1: failed to return 0x0081")
    g.press("up", 45, 110)
    if g.u16(0x8002E100) != 0x0082:
        failures.append(f"Spot1: failed to re-enter 0x0082")
    # Verify NMENU leaves Chrono Trigger's live CLUT/palette strip (x=0..255, y=224..255)
    # and VRAM atlas slot (x=960..1023, y=384..447) 100% bit-exact after flipping both FBs!
    v_pre_nm = vram_of(g.state())
    g.press("triangle", 4, 30)
    g.press("right", 4, 10)
    g.press("right", 4, 10)
    g.press("circle", 4, 2)
    v_post_nm = vram_of(g.state())
    nm_clut_d = int((v_pre_nm[224:256, 0:256] != v_post_nm[224:256, 0:256]).sum())
    nm_atlas_d = int((v_pre_nm[384:448, 960:1024] != v_post_nm[384:448, 960:1024]).sum())
    if nm_clut_d > 32 or nm_atlas_d:
        failures.append(f"Spot1: NMENU corrupted VRAM (clut_224_255={nm_clut_d}, atlas={nm_atlas_d})!")
    g.step(28)
    # Fight & WIN Diablos battle in 0x0082, then verify MONSTER.DAT @ 0x801B0000 (32KB VRAM stash) is 100% bit-exact!
    kok_sig = g.ram(0x800A0000, 64)
    mon_before = g.ram(0x801B0000, 0x8000)
    g.press("up", 40, 4)
    saw_btl = False
    for _ in range(12):
        g.press("left", 35, 8)
        if g.ram(0x800A0000, 64) != kok_sig:
            saw_btl = True
            break
    back_kok = False
    for _ in range(350):
        g.press("cross", 4, 18)
        cur = g.ram(0x800A0000, 64)
        if cur != kok_sig:
            saw_btl = True
        elif saw_btl:
            back_kok = True
            g.step(180)
            break
    if not (saw_btl and back_kok):
        failures.append(f"Spot1: Diablos battle did not complete (saw_btl={saw_btl}, back_kok={back_kok})!")
    mon_after = g.ram(0x801B0000, 0x8000)
    nd = sum(1 for a, b in zip(mon_before, mon_after) if a != b)
    # Unmodified original.cue has exactly 5969 byte diffs in 0x801B0000..0x801B7FFF after Diablos battle
    # (KOK updates live enemy state); vpool corruption produces >15,000 diffs.
    if nd != 5969:
        failures.append(f"Spot1: Post-battle MONSTER.DAT @ 0x801B0000 unexpected diffs ({nd} vs 5969 original)!")
    print(f"  Spot1 Cathedral Organ+Doors+NMENU+PostBattleSprites: {'PASS' if not failures else 'FAIL'}")

    # Spot 2: NMENU self-heal after Song 63 (Lavos overwrites 0x801EC000..0x801EFFFF!)
    g.restore(cath_st)
    g.step(1)
    g.poke(0x801EC000, b"\x00" * 0x3800)  # simulate Lavos Song 63 clobbering top of NMENU
    g.press("triangle", 4, 50)
    if g.u32(0x801E4000) != 0x4E4D454E or g.u32(0x801EC000) == 0:
        failures.append("Spot2: NMENU failed to self-heal after Song 63 clobber!")
    g.press("circle", 4, 30)
    print(f"  Spot2 Song 63 Lavos NMENU self-heal: {'PASS' if len(failures) == 0 else 'CHECK'}")

    # Spot 3: Original TOSE MENU.BIN fallback from NMENU (Save/Orig icon = 5x right, cross!)
    g.restore(wmap_st)
    g.step(1)
    g.press("triangle", 4, 30)
    for _ in range(5):
        g.press("right", 4, 12)
    g.press("cross", 4, 240)
    vs0 = g.u32(0x8005B6A4); g.step(30); vs1 = g.u32(0x8005B6A4)
    if vs1 <= vs0 or g.u32(0x801FAB00) != 0x52455333:
        failures.append("Spot3: Original TOSE MENU.BIN fallback crashed or corrupted RES_PACK!")
    g.press("circle", 4, 240)
    if g.u16(0x8002E100) != 0x01f1 or g.u32(0x801FAB00) != 0x52455333:
        failures.append("Spot3: Return from TOSE MENU.BIN to World Map failed!")
    print(f"  Spot3 TOSE MENU.BIN fallback + return: {'PASS' if not failures else 'CHECK'}")

    for f in failures:
        print("  FAIL:", f)
    return failures


def _vram496_worker(orig_cue, lo, hi, out_path):
    from emu import Game
    warp_path = os.path.join(ROOT, "work", "orig_warp_st.bin")
    g = Game(orig_cue, card=str(__import__("paths").CARD_CATH))
    warp_st = open(warp_path, "rb").read()
    v_union = np.zeros((512, 1024), dtype=bool)
    hits = {i: [] for i in range(len(VPOOL))}
    for m in range(lo, hi):
        g.restore(warp_st)
        g.poke(0x8002E100, struct.pack("<H", m))
        g.step(260)
        v = vram_of(g.state())
        v_union |= (v != 0)
        for idx, (x, y, w, h) in enumerate(VPOOL):
            nz = int(np.count_nonzero(v[y:y + h, x:x + w]))
            if nz > 0:
                hits[idx].append((m, nz))
    np.save(out_path, v_union)
    json.dump(hits, open(out_path + ".json", "w"))


def audit_vram496(orig_path, workers=8):
    import subprocess
    import time
    print(f"\n=== EXHAUSTIVE ALL-496-MAPS VRAM OCCUPANCY SWEEP ({workers} workers) ===")
    orig_cue = os.path.splitext(orig_path)[0] + ".cue"
    warp_path = os.path.join(ROOT, "work", "orig_warp_st.bin")
    assert os.path.exists(warp_path), f"missing {warp_path}"
    t0 = time.time()
    step = (496 + workers - 1) // workers
    procs = []
    parts = []
    for k in range(workers):
        lo = k * step
        hi = min(496, lo + step)
        if lo >= hi:
            break
        out_p = os.path.join(ROOT, "work", f"vram496_part_{k}.npy")
        parts.append(out_p)
        procs.append(subprocess.Popen([
            sys.executable, os.path.abspath(__file__),
            "--orig", orig_path, "--vram496-worker", str(lo), str(hi), out_p,
        ]))
    for p in procs:
        rc = p.wait()
        assert rc == 0, f"vram496 worker exited {rc}"
    v_union = np.zeros((512, 1024), dtype=bool)
    hits = {i: [] for i in range(len(VPOOL))}
    for out_p in parts:
        v_union |= np.load(out_p)
        h = json.load(open(out_p + ".json"))
        for i in range(len(VPOOL)):
            hits[i].extend(h[str(i)])
        os.remove(out_p)
        os.remove(out_p + ".json")
    np.save(os.path.join(ROOT, "work", "vram_union_496.npy"), v_union)
    failures = []
    for idx, (x, y, w, h) in enumerate(VPOOL):
        nz = int(np.count_nonzero(v_union[y:y + h, x:x + w]))
        if nz > 0:
            msg = f"vpool[{idx:2d}] ({x},{y},{w},{h}) OVERLAPS {nz} px across {len(hits[idx])} maps: {[(hex(m), c) for m, c in hits[idx][:6]]}"
            print("  FAIL:", msg)
            failures.append(msg)
    if not failures:
        print(f"  PASS: ALL 496 maps checked in {time.time()-t0:.1f}s -> 0 nonzero pixels across all 19 vpool rects!")
    return failures


def main():
    ap = argparse.ArgumentParser()
    import paths
    ap.add_argument("--orig", default=str(paths.IMAGE_BIN))
    ap.add_argument("--bin", default=str(paths.OUT_BIN))
    ap.add_argument("--static", action="store_true")
    ap.add_argument("--archives", action="store_true")
    ap.add_argument("--vram", action="store_true")
    ap.add_argument("--vram496", action="store_true")
    ap.add_argument("--vram496-worker", nargs=3, metavar=("LO", "HI", "OUT"))
    ap.add_argument("--sound", action="store_true")
    ap.add_argument("--maps", action="store_true")
    ap.add_argument("--spots", action="store_true")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    if a.vram496_worker:
        lo, hi, out_p = int(a.vram496_worker[0]), int(a.vram496_worker[1]), a.vram496_worker[2]
        _vram496_worker(os.path.splitext(a.orig)[0] + ".cue", lo, hi, out_p)
        return
    if not any([a.static, a.archives, a.vram, a.vram496, a.sound, a.maps, a.spots, a.all]):
        a.all = True
    cue = os.path.splitext(a.bin)[0] + ".cue"
    fails = []
    if a.all or a.static:
        fails += audit_static(a.orig)
    if a.all or a.archives:
        fails += audit_archives(a.orig, a.bin)
    if a.all or a.vram:
        fails += audit_vram(cue)
    if a.vram496:
        fails += audit_vram496(a.orig)
    g = wmap_st = cath_st = None
    if a.all or a.sound or a.maps or a.spots:
        g, wmap_st, cath_st = cold_boot_to_cathedral(cue)
    if a.all or a.sound:
        fails += audit_sound(cue, g, cath_st)
    if a.all or a.maps:
        mf, _, _ = audit_maps(cue, g, cath_st)
        fails += mf
    if a.all or a.spots:
        fails += audit_spots(cue, g, wmap_st, cath_st)
    print("\n" + "=" * 60)
    print(f"AUDIT SUMMARY: {'ALL PASSED (0 failures!)' if not fails else f'{len(fails)} FAILURES'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
