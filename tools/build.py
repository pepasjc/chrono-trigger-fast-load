"""Build a patched Chrono Trigger image.

  uv run python tools/build.py [--src "disc/Final Fantasy Chronicles - Chrono Trigger (USA).bin"] [--out build/chrono_fastload.bin] [--no-relayout]

Steps (each can be switched off to measure it alone):
  relayout : evict table-only files from the front region to the disc end and
             move the tiny IMAI TIMs into the middle of GAME1, so every small
             read is a short seek from the overlays and ROM.BIN.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import iso  # noqa: E402
import hooks_build  # noqa: E402
import bootcards  # noqa: E402
import json  # noqa: E402
import paths  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Referenced only by the exe's table, never by name: contents are copies of
# data already inside other files (JWKBIN in MENU.BIN, KAZ_ROM in KAZ.BIN,
# K_NEW3 in KOK.BIN, YANBIN6 == DUMMY.DAT). Kept on the disc, moved out of
# the way.
EVICT = ["/GAME1/YANBIN6.BIN", "/GAME1/K_NEW3.BIN", "/GAME1/KAZ_ROM.BIN",
         "/GAME1/LX01.SAV", "/GAME1/JWKBIN.BIN", "/BIN/SUGIDAT.BIN"]

# Small files read by the menu, world map, battle and town loads.
TINY = ["/IMAI/READ0.TIM", "/IMAI/WRIT0.TIM", "/IMAI/SYST0.TIM", "/IMAI/ZAKO.TIM",
        "/IMAI/8X8E.TIM", "/IMAI/ADBC.TIM", "/IMAI/FONT8.TIM", "/IMAI/BTLFONT8.TIM",
        "/IMAI/AGE.TIM", "/IMAI/LIGHT4.TIM", "/IMAI/BTL8X8.TIM", "/IMAI/8X81E.TIM",
        "/IMAI/MISS.TIM", "/IMAI/TECH02.TIM", "/IMAI/TECH.TIM", "/IMAI/2001.TIM",
        "/IMAI/MARU.TIM", "/IMAI/DEMO0.TIM", "/IMAI/F8_WIN.TIM", "/IMAI/MC_READ.TIM",
        "/IMAI/OMK_MES.TIM"]


# Small files embedded (DEFLATE) in RES_PACK (0x801FAB00..0x801FC6FF, strictly
# above SLUS's 0x801EC000..0x801FA9FF sound engine): never read from disc.
# Battle: BTL8X8 (read 3x), MISS, WRIT0 (2x); world map: ADBC, AGE; towns: READ0.
EMBED = ["/IMAI/BTL8X8.TIM", "/IMAI/MISS.TIM", "/IMAI/WRIT0.TIM",
         "/IMAI/ADBC.TIM", "/IMAI/AGE.TIM", "/IMAI/READ0.TIM"]


# Per-map chunks: SUBMAP.DAT and MONSTER.DAT are arrays of 496 fixed-size
# records (22 and 23 sectors) read as a pair on every map change. Stored
# interleaved in their original footprint, the second read is a short seek.
SUBMAP, MONSTER = "/DATA/SUBMAP.DAT", "/DATA/MONSTER.DAT"
MAP_S, MAP_M = 22, 23


def interleave_maps(img):
    sl, ssz = img.files[SUBMAP]
    ml, msz = img.files[MONSTER]
    ns, nm = ssz // 2048, msz // 2048
    assert ns == 496 * MAP_S and nm == 496 * MAP_M and ml == sl + ns
    secs = []
    for i in range(496):
        secs += [img.sector(sl + i * MAP_S + k) for k in range(MAP_S)]
        secs += [img.sector(ml + i * MAP_M + k) for k in range(MAP_M)]
    return {SUBMAP: (sl, ssz, secs), MONSTER: (sl, msz, None)}


# Overlays loaded whole and then LZ16-decoded blob by blob: streamed from a
# DEFLATE copy placed right after the original (which stays for the partial
# KOK load at 0x8003a058). Per load site seen in the exe: footprint address
# and each blob's LZ16 destination (None = not decoded there); 0x8009FC30
# is the overlay code area (*0x80034758).
STREAM = {
    "/GAME1/BTL.BIN": [(0x80163800, [0x8009FC30, 0x80154FEC])],
    "/GAME1/KOK.BIN": [(0x8010B800, [0x8009FC30, 0x80123000])],
    "/GAME1/KAZ.BIN": [(0x80131800, [0x8009FC30, 0x80130000]),
                       (0x8011D800, [0x8009FC30, 0x80110000])],
    "/GAME1/MENU.BIN": [(0x80111800, [0x8009FC30, 0x80106000, 0x80110000]),
                        (0x80111800, [0x8009FC30, None, 0x80110000])],
}


def dz_path(p):
    return p.rsplit(".", 1)[0] + ".DZ"


SNES_LZ_SITES = {
    "/GAME1/KOK.BIN":  (0x8010361C, 0x3C031F80, 0x8FBF0038, 0x80104844),
    "/GAME1/KAZ.BIN":  (0x800D8108, 0x346303D0, 0x8FBF0038, 0x800D932C),
    "/GAME1/MENU.BIN": (0x800D1EE4, 0x3C031F80, 0x8FBF0038, 0x800D310C),
    "/GAME1/BTL.BIN":  (0x800DE794, 0x3C031F80, 0x8FBF0034, 0x800DF8C0),
}

STREAM_JP = {
    "/GAME1/BTL.BIN": [(0x80165800, [0x800A1F50, 0x80154FEC])],
    "/GAME1/KOK.BIN": [(0x80113000, [0x800A1F50, 0x80123000])],
    "/GAME1/KAZ.BIN": [(0x80132800, [0x800A1F50, 0x80130000]),
                       (0x8011D800, [0x800A1F50, 0x80110000])],
    "/GAME1/MENU.BIN": [(0x80113800, [0x800A1F50, 0x80106000, 0x80110000]),
                        (0x80113800, [0x800A1F50, None, 0x80110000])],
}

SNES_LZ_SITES_JP = {
    "/GAME1/KOK.BIN":  (0x801054B0, 0x3C031F80, 0x8FBF0038, 0x801066D8),
    "/GAME1/KAZ.BIN":  (0x800D980C, 0x346303D0, 0x8FBF0038, 0x800DAA30),
    "/GAME1/MENU.BIN": (0x800D3F58, 0x3C031F80, 0x8FBF0038, 0x800D5180),
    "/GAME1/BTL.BIN":  (0x800DF7B8, 0x3C031F80, 0x8FBF0034, 0x800E08E4),
}

SINGLE_DZ_JP = [
    "/VRAMBIN.BIN",
    "/BIN/ROGO.TIM",
    "/BIN/INIT00.BIN",
    "/BIN/INIT01.BIN",
    "/IMAI/MC_READ.TIM",
    "/GAME2/MC_READ.BIN",
    "/GAME2/MC_WRITE.BIN",
    "/GAME2/MC_SYSTM.BIN",
    "/IMAI/F8_WIN.TIM",
    "/IMAI/ZAKO.TIM",
    "/GAME2/WARP.BIN",
    "/GAME2/OMAKE.BIN",
    "/GAME2/STAFF.BIN",
    "/IMAI/READ0.TIM",
    "/IMAI/WRIT0.TIM",
]


def _rcfg(region):
    if region == "jp":
        return {
            "exe_path": "/SLPS_024.30",
            "ovl_base": 0x800A1F50,
            "embed": [],
            "single_dz": SINGLE_DZ_JP,
            "stream": STREAM_JP,
            "snes_lz_sites": SNES_LZ_SITES_JP,
            "fast_snes_lz_tramp": 0x800385CC,
            "kok_slp": 0x800AC5EC,
            "kok_nmenu": (0x800C69E8, 0x800385C4),
            "kaz_menu": (0x800D6530, 0x0C00E73E),
            "kaz_nmenu": (0x800B1C14, 0x800385D4),
            "mc_read_epi": (0x800A4EA8, 0x800385DC),
        }
    return {
        "exe_path": "/SLUS_013.63",
        "ovl_base": 0x8009FC30,
        "embed": EMBED,
        "single_dz": SINGLE_DZ,
        "stream": STREAM,
        "snes_lz_sites": SNES_LZ_SITES,
        "fast_snes_lz_tramp": 0x80038590,
        "kok_slp": 0x800AA5E8,
        "kok_nmenu": (0x800C4A10, 0x80038588),
        "kaz_menu": (0x800D4E2C, 0x0C00E757),
        "kaz_nmenu": (0x800B0058, 0x80038598),
        "mc_read_epi": (0x800A2C8C, 0x800385A0),
    }


def make_dz(raw, path=None, region="us"):
    """-> (dz bytes, [(orig_off, comp_off, raw size)], [(comp, dec)])"""
    import struct, zlib
    from blobs import blobs
    rc = _rcfg(region)
    ovl_base = rc["ovl_base"]
    snes_lz_sites = rc["snes_lz_sites"]
    out, ents, parts = bytearray(), [], []
    for k, (off, dec, used, size) in enumerate(blobs(raw)):
        assert dec is not None
        if k == 0 and path in snes_lz_sites:
            dec = bytearray(dec)
            if path == "/GAME1/KOK.BIN":
                # Shorten hardcoded 13-frame VSync(0) sleep on lead character spawn -> 1 frame
                o_slp = rc["kok_slp"] - ovl_base
                assert struct.unpack_from("<I", dec, o_slp)[0] == 0x2402000D
                struct.pack_into("<I", dec, o_slp, 0x24020001)
                # Hook pre-fade town pause menu -> resident NMENU
                mn_addr, mn_tramp = rc["kok_nmenu"]
                o_mn = mn_addr - ovl_base
                assert struct.unpack_from("<I", dec, o_mn)[0] == 0x34A5E119
                dec[o_mn:o_mn + 8] = hooks_build.j(mn_tramp) + hooks_build.ins(0)
            if path == "/GAME1/KAZ.BIN":
                # MENU.BIN call inside KAZ's pause path -> hook_kaz_menu, which skips it once
                # after NMENU changed the leader (KAZ's re-setup then loads the new leader)
                km_addr, km_orig = rc["kaz_menu"]
                o_km = km_addr - ovl_base
                assert struct.unpack_from("<I", dec, o_km)[0] == km_orig
                dec[o_km:o_km + 4] = hooks_build.jal(hooks_build.load_prebuilt_blob(region)[1]["hook_kaz_menu"])
                # Hook pre-fade world map pause menu -> resident NMENU
                mn_addr, mn_tramp = rc["kaz_nmenu"]
                o_mn = mn_addr - ovl_base
                assert struct.unpack_from("<I", dec, o_mn)[0] == 0x3C101F80
                dec[o_mn:o_mn + 8] = hooks_build.j(mn_tramp) + hooks_build.ins(0)
            if path in snes_lz_sites:
                site, exp_w, lw_ra, epi = snes_lz_sites[path]
                o = site - ovl_base
                assert struct.unpack_from("<I", dec, o)[0] == exp_w, f"unexpected word at {path} {hex(site)}"
                dec[o:o + 20] = (hooks_build.jal(rc["fast_snes_lz_tramp"])
                                 + hooks_build.ins(0x02602021, lw_ra)
                                 + hooks_build.j(epi)
                                 + hooks_build.ins(0))
            dec = bytes(dec)
        trimmed = dec.rstrip(b"\0")
        src_dec = trimmed if len(dec) - len(trimmed) >= 256 else dec
        c = hooks_build.deflate(src_dec)
        assert zlib.decompress(c, -15) == src_dec
        out += bytes(-len(out) % 4)          # the inflater reads aligned halfwords
        ents.append((off, len(out), len(dec)))
        parts.append((c, src_dec))
        out += c
    return bytes(out), ents, parts


def inplace_margin(comp, dec):
    """max over the stream of (output written - input consumed), in bytes."""
    import zlib
    d = zlib.decompressobj(-15)
    o, worst = 0, 0
    step = 64
    for i in range(0, len(comp), step):
        o += len(d.decompress(comp[i:i + step]))
        worst = max(worst, o - i)
    return worst


def check_stream(path, orig_size, dz, ents, parts, region="us"):
    """Every load site: blob k's output may not reach input still unread."""
    nsect = (len(dz) + 2047) // 2048
    stream_tbl = _rcfg(region)["stream"]
    for D, dsts in stream_tbl[path]:
        S = D + orig_size - nsect * 2048
        for k, dst in enumerate(dsts):
            if dst is None:
                continue
            dst |= 0x80000000
            _, coff, size = ents[k]
            inp = S + coff
            if dst + size <= inp or dst >= S + len(dz):
                ok = all(dst + size <= S + ents[j][1] or dst >= S + len(dz)
                         for j in range(k + 1, len(ents)))
            else:
                ok = dst <= inp and inplace_margin(*parts[k]) + 16 <= inp - dst
                ok = ok and all(dst + size <= S + ents[j][1] for j in range(k + 1, len(ents)))
            assert ok, "%s site %08x blob %d overruns its input" % (path, D, k)


def original_front(region="us"):
    if region == "jp":
        return ["/SYSTEM.CNF", "/SLPS_024.30", "/ROM.BIN", "/VRAMBIN.BIN",
                "/GAME1", "/GAME1/BTL.BIN", "/GAME1/YANBIN6.BIN", "/GAME1/KOK.BIN",
                "/GAME1/K_NEW3.BIN", "/GAME1/PLYRCHR.BIN", "/GAME1/KAZ.BIN",
                "/GAME1/KAZ_ROM.BIN", "/GAME1/MENU.BIN", "/GAME1/LX01.SAV",
                "/GAME1/JWKBIN.BIN",
                "/GAME2", "/GAME2/WARP.BIN", "/GAME2/BITMAP.BIN", "/GAME2/MINIGAME.BIN",
                "/GAME2/MC_READ.BIN", "/GAME2/MC_WRITE.BIN", "/GAME2/MC_SYSTM.BIN",
                "/GAME2/MOVIE.BIN", "/GAME2/OMAKE.BIN", "/GAME2/SYSDEMO.BIN",
                "/GAME2/STAFF.BIN",
                "/BIN", "/BIN/SUGIDAT.BIN", "/BIN/INIT00.BIN", "/BIN/INIT01.BIN",
                "/BIN/ROGO.TIM"]
    return ["/SYSTEM.CNF", "/SLUS_013.63", "/ROM.BIN", "/VRAMBIN.BIN",
            "/GAME1", "/GAME1/BTL.BIN", "/GAME1/YANBIN6.BIN", "/GAME1/KOK.BIN",
            "/GAME1/K_NEW3.BIN", "/GAME1/PLYRCHR.BIN", "/GAME1/KAZ.BIN",
            "/GAME1/KAZ_ROM.BIN", "/GAME1/MENU.BIN", "/GAME1/LX01.SAV",
            "/GAME1/JWKBIN.BIN",
            "/GAME2", "/GAME2/WARP.BIN", "/GAME2/BITMAP.BIN", "/GAME2/MINIGAME.BIN",
            "/GAME2/MC_READ.BIN", "/GAME2/MC_WRITE.BIN", "/GAME2/MC_SYSTM.BIN",
            "/GAME2/MOVIE.BIN", "/GAME2/OMAKE.BIN", "/GAME2/SYSDEMO.BIN",
            "/GAME2/STAFF.BIN",
            "/BIN", "/BIN/SUGIDAT.BIN", "/BIN/INIT00.BIN", "/BIN/INIT01.BIN",
            "/BIN/SQEA.TIM", "/BIN/ROGO.TIM"]


# Music sequences, read on every music change (towns, world map) between
# the map records and ROM.BIN: placed just before ROM.BIN.
CROBGM = "/SND/CROBGM.BIN"


def pack_tail_split(raw):
    """Pack one record using 2KB tail-split into sector-aligned bytes:
    bytes 0..1: u16 c0_off (4-aligned offset from start of sector 0)
    bytes 2..3: u16 c1_len (4-aligned length of c1 at end of last sector)
    c0 sits at [c0_off .. ns*2048 - c1_len], c1 sits at [ns*2048 - c1_len .. ns*2048]."""
    import struct, zlib
    c0 = hooks_build.deflate(raw[:-2048])
    c1 = hooks_build.deflate(raw[-2048:])
    assert zlib.decompress(c0, -15) == raw[:-2048]
    assert zlib.decompress(c1, -15) == raw[-2048:]
    c0_4 = (len(c0) + 3) & ~3
    c1_4 = (len(c1) + 3) & ~3
    assert c1_4 <= 2560, f"c1_4 too big: {c1_4}"
    tot = c0_4 + c1_4
    ns = (4 + tot + 2047) // 2048
    buf = bytearray(ns * 2048)
    c0_off = ns * 2048 - tot
    assert c0_off >= 4 and (c0_off & 3) == 0
    struct.pack_into("<HH", buf, 0, c0_off, c1_4)
    buf[c0_off:c0_off + len(c0)] = c0
    c1_off = ns * 2048 - c1_4
    buf[c1_off:c1_off + len(c1)] = c1
    return bytes(buf), ns


def build_archives(img, progress=None):
    """Build compressed CROBGM.DZ, PLYRCHR.DZ, ROM.DZ, and packed SUBMAP+MONSTER."""
    # 1. CROBGM.DZ (108 x 10 sectors, 2KB tail-split)
    raw_bgm = iso.img_read(img, CROBGM)
    bgm_buf, bgm_off = bytearray(), [0]
    for i in range(108):
        blk, ns = pack_tail_split(raw_bgm[i * 20480:(i + 1) * 20480])
        bgm_buf += blk
        bgm_off.append(bgm_off[-1] + ns)
    if progress:
        progress(0.10, "Compressed music bank (CROBGM)")

    # 2. PLYRCHR.DZ (7 x 24 sectors, 2KB tail-split)
    raw_pl = iso.img_read(img, "/GAME1/PLYRCHR.BIN")
    pl_buf, pl_off = bytearray(), [0]
    for i in range(7):
        blk, ns = pack_tail_split(raw_pl[i * 49152:(i + 1) * 49152])
        pl_buf += blk
        pl_off.append(pl_off[-1] + ns)
    if progress:
        progress(0.15, "Compressed party sprites (PLYRCHR)")

    # 3. ROM.DZ (64 x 32 sectors, 2KB tail-split)
    raw_rom = iso.img_read(img, "/ROM.BIN")
    rom_buf, rom_off = bytearray(), [0]
    for i in range(64):
        blk, ns = pack_tail_split(raw_rom[i * 65536:(i + 1) * 65536])
        rom_buf += blk
        rom_off.append(rom_off[-1] + ns)
    if progress:
        progress(0.30, "Compressed game ROM (ROM.BIN)")

    # 4. Packed SUBMAP + MONSTER (496 contiguous pairs at SUBMAP's original LBA)
    sl, ssz = img.files[SUBMAP]
    ml, msz = img.files[MONSTER]
    assert ssz == 496 * MAP_S * 2048 and msz == 496 * MAP_M * 2048
    raw_sub = iso.img_read(img, SUBMAP)
    raw_mon = iso.img_read(img, MONSTER)
    map_buf = bytearray()
    map_lba, map_sub_ns, map_mon_ns = [], [], []
    cur = 0
    for m in range(496):
        sblk, sns = pack_tail_split(raw_sub[m * MAP_S * 2048:(m + 1) * MAP_S * 2048])
        mblk, mns = pack_tail_split(raw_mon[m * MAP_M * 2048:(m + 1) * MAP_M * 2048])
        map_lba.append(cur)
        map_sub_ns.append(sns)
        map_mon_ns.append(mns)
        map_buf += sblk
        cur += sns
        map_buf += mblk
        cur += mns
        if progress and (m & 63) == 63:
            progress(0.30 + 0.70 * (m + 1) / 496, f"Compressed maps ({m + 1}/496)")
    assert cur <= 496 * (MAP_S + MAP_M)

    return {
        "crobgm_dz": bytes(bgm_buf),
        "plyr_dz": bytes(pl_buf),
        "rom_dz": bytes(rom_buf),
        "map_lba_base": sl,
        "map_data": bytes(map_buf),
        "map_nsect": cur,
        "arcs": {
            "crobgm_off": bgm_off,
            "plyr_off": pl_off,
            "rom_off": rom_off,
            "map_lba": map_lba,
            "map_sub_ns": map_sub_ns,
            "map_mon_ns": map_mon_ns,
        },
    }


def patch_mc_read(raw0, region="us"):
    """Hook /GAME2/MC_READ.BIN main-menu draw epilogue -> hook_title_badge."""
    import struct
    rc = _rcfg(region)
    epi_addr, tramp = rc["mc_read_epi"]
    buf = bytearray(raw0)
    off = epi_addr - rc["ovl_base"]
    assert struct.unpack_from("<I", buf, off)[0] == 0x03E00008, "unexpected MC_READ epilogue"
    buf[off:off + 4] = hooks_build.j(tramp)
    return bytes(buf)


# Single-load files packed with 2KB tail-split into /SDZ.DZ (556 sectors saved!)
SINGLE_DZ = [
    "/VRAMBIN.BIN",
    "/BIN/SQEA.TIM",
    "/BIN/ROGO.TIM",
    "/BIN/INIT00.BIN",
    "/BIN/INIT01.BIN",
    # not /IMAI/MC_READ.TIM: packed here the US title menu came up without the CHRONO TRIGGER
    # logo (its texture never reached VRAM; regress.py _check_title_badges logo_px)
    "/GAME2/MC_READ.BIN",
    "/GAME2/MC_WRITE.BIN",
    "/GAME2/MC_SYSTM.BIN",
    "/IMAI/F8_WIN.TIM",
    "/IMAI/ZAKO.TIM",
    "/GAME2/WARP.BIN",
    "/GAME2/OMAKE.BIN",
    "/GAME2/STAFF.BIN",
]


def plan(relayout, stream=(), compress_arcs=False, use_sdz=False, region="us", avail_files=None):
    rc = _rcfg(region)
    front = original_front(region)
    for p in stream:
        front.insert(front.index(p) + 1, dz_path(p))
    tail = []
    if relayout:
        front = [p for p in front if p not in EVICT]
        tail = list(EVICT)
        i = front.index("/GAME1/PLYRCHR.BIN") + 1
        tiny = [p for p in TINY if avail_files is None or p in avail_files]
        front[i:i] = tiny
        if stream:
            # originals only serve partial loads now (KOK's is used at 0x8003a058)
            gone = [p for p in stream if p != "/GAME1/KOK.BIN"]
            front = [p for p in front if p not in gone]
            tail += gone
            if compress_arcs:
                # Move uncompressed originals to tail; pack compressed hot files tight
                # at the END of the front region right next to SUBMAP/MONSTER!
                for orig_p in ("/ROM.BIN", "/GAME1/PLYRCHR.BIN"):
                    front.remove(orig_p)
                    tail.append(orig_p)
                tail.append(CROBGM)
                if use_sdz:
                    for sp in rc["single_dz"]:
                        if sp in front:
                            front.remove(sp)
                            tail.append(sp)
                # Put cold files (GAME2, BIN, TINY) earlier, hot gameplay files last
                # with BTL.DZ + KOK.DZ + CROBGM.DZ contiguous right before SUBMAP!
                hot = ["/GAME1/KAZ.DZ", "/GAME1/MENU.DZ", "/GAME1/KOK.BIN",
                       "/ROM.DZ", "/GAME1/PLYRCHR.DZ",
                       "/GAME1/BTL.DZ", "/GAME1/KOK.DZ", "/SND/CROBGM.DZ"]
                front = [p for p in front if p not in hot]
                front += ["__GAP__"] + hot
            else:
                front.insert(front.index("/ROM.BIN"), CROBGM)
    return front, tail


def run_build(src_path, out_path=None, overlay=None, *,
              relayout=True, hooks=True, cache=True, irq=True,
              interleave=True, stream_overlays=True, logo=True,
              defines=(), park=8, write_sidecars=False,
              progress=None, log=print):
    """Run the full Chrono Trigger Fast Load Patch build (USA SLUS-01363 or Japan SLPS-02430).
    Shared by both tools/build.py (CLI) and tools/web_plugin.py (browser) so
    both produce byte-for-byte identical output."""
    def prog(stage, frac, text=""):
        if progress:
            progress(stage, frac, text)

    img = iso.Image(src_path)
    try:
        region = iso.detect_region(img)
        rc = _rcfg(region)
        exe_path = rc["exe_path"]
        stream = [] if not stream_overlays or not hooks else list(rc["stream"])
        compress_arcs = hooks and stream_overlays and relayout and interleave
        use_sdz = compress_arcs and cache
        front, tail = plan(relayout, stream, compress_arcs=compress_arcs, use_sdz=use_sdz,
                           region=region, avail_files=img.files)
        if hooks and cache:
            front.insert(front.index(exe_path) + 1, "/RES.DZ")
            front.insert(front.index("/RES.DZ") + 1, "/NMENU.DZ")
            front.insert(front.index("/NMENU.DZ") + 1, "/RAM8.BIN")
            if use_sdz:
                front.insert(front.index("/RAM8.BIN") + 1, "/SDZ.DZ")

        contents, dz, sdz = {}, [], []
        exe0 = iso.img_read(img, exe_path)
        names0 = iso.table_names(exe0, region=region)

        prog("compress", 0.0, "Compressing overlays and game files...")
        if hooks:
            contents["/GAME2/MC_READ.BIN"] = patch_mc_read(iso.img_read(img, "/GAME2/MC_READ.BIN"), region=region)

        if use_sdz:
            sdz_buf = bytearray()
            sdz_off_sect = 0
            for sp in rc["single_dz"]:
                raw0 = contents.get(sp, iso.img_read(img, sp))
                rsz = ((len(raw0) + 2047) // 2048) * 2048
                raw = raw0 + bytes(rsz - len(raw0))
                blk, ns = pack_tail_split(raw)
                c0_off = int.from_bytes(blk[0:2], "little")
                c1_len = int.from_bytes(blk[2:4], "little")
                c0 = blk[c0_off: ns * 2048 - c1_len]
                assert inplace_margin(c0, raw[:-2048]) + 16 <= rsz - ns * 2048 + c0_off, f"SDZ overrun: {sp}"
                sdz.append((names0.index(iso.table_name_of(sp)), ns, sdz_off_sect))
                sdz_buf += blk
                sdz_off_sect += ns
            contents["/SDZ.DZ"] = bytes(sdz_buf)
            log("sdz %d files -> %d sectors (%d bytes)" % (len(sdz), sdz_off_sect, len(sdz_buf)))

        prog("compress", 0.10, "Compressing music, sprites, ROM, and maps...")
        arc_data = build_archives(
            img,
            progress=(lambda f, t: prog("compress", 0.10 + 0.65 * f, t)) if progress else None,
        ) if compress_arcs else None
        if arc_data:
            contents["/SND/CROBGM.DZ"] = arc_data["crobgm_dz"]
            contents["/GAME1/PLYRCHR.DZ"] = arc_data["plyr_dz"]
            contents["/ROM.DZ"] = arc_data["rom_dz"]
            log("archives: CROBGM %d sec, PLYRCHR %d sec, ROM %d sec, MAPS %d sec" % (
                len(arc_data["crobgm_dz"]) // 2048, len(arc_data["plyr_dz"]) // 2048,
                len(arc_data["rom_dz"]) // 2048, arc_data["map_nsect"]))

        menu_blobs = None
        for idx_s, p in enumerate(stream):
            raw = iso.img_read(img, p)
            data, ents, parts = make_dz(raw, p, region=region)
            if p == "/GAME1/MENU.BIN":
                menu_blobs = [dec for _, dec in parts]
            orig = (len(raw) + 2047) // 2048 * 2048
            check_stream(p, orig, data, ents, parts, region=region)
            contents[dz_path(p)] = data
            dz.append((names0.index(iso.table_name_of(p)),
                       (len(data) + 2047) // 2048, orig, ents))
            log("stream %-16s %7d -> %7d bytes" % (p, len(raw), len(data)))
            prog("compress", 0.75 + 0.25 * (idx_s + 1) / len(stream), f"Compressed {p}")

        prog("patch", 0.0, "Building resident menu, cache pack, and executable...")
        side = os.path.splitext(out_path)[0] + ".ram.json" if (write_sidecars and out_path) else None
        if not hooks:
            patch = lambda exe, pos: iso.patch_table(exe, pos, region=region)  # noqa: E731
            if side and os.path.exists(side):
                os.remove(side)
        else:
            res = {}
            res_pack = None
            nmenu_raw = nmenu_dz = None
            nmenu_sig = 0
            if cache:
                for p in rc["embed"]:
                    res[names0.index(iso.table_name_of(p))] = iso.img_read(img, p)
                prog("patch", 0.15, "Packing resident resources (Zopfli)...")
                res_pack = hooks_build.build_res_pack(res, arcs=arc_data["arcs"] if arc_data else None)
                contents["/RES.DZ"] = res_pack
                log("res_pack %d bytes (%d sectors)" % (len(res_pack), (len(res_pack) + 2047) // 2048))

                prog("patch", 0.50, "Assembling resident pause menu (NMENU)...")
                nmenu_raw, nmenu_dz, nmenu_sig = hooks_build.build_nmenu(img, menu_blobs=menu_blobs, region=region)
                nm_ns = (len(nmenu_dz) + 2047) // 2048
                assert inplace_margin(nmenu_dz, nmenu_raw) + 64 <= 0xC000 - nm_ns * 2048, "NMENU in-place overrun"
                contents["/NMENU.DZ"] = nmenu_dz
                log("nmenu %d -> %d bytes (%d sectors, sig %08x)" % (
                    len(nmenu_raw), len(nmenu_dz), nm_ns, nmenu_sig))

                ram8_raw = hooks_build.load_prebuilt_ram8()
                contents["/RAM8.BIN"] = ram8_raw
                log("ram8 %d bytes (%d sectors)" % (len(ram8_raw), len(ram8_raw) // 2048))

            hb_rc = hooks_build.REGION_CFG[region]
            if defines or not interleave:
                blob, syms, fntdead = hooks_build.compile_blob(
                    res, defines=(() if not interleave else ("INTERLEAVE",)) + tuple(defines),
                    dz=dz, arcs=arc_data["arcs"] if arc_data else None, sdz=sdz, region=region)
                # make_dz patched KAZ with the prebuilt blob's hook_kaz_menu address
                assert syms["hook_kaz_menu"] == hooks_build.load_prebuilt_blob(region)[1]["hook_kaz_menu"], \
                    "hook_kaz_menu moved: rebuild tools/prebuilt (tools/build_prebuilt.py)"
            else:
                blob, syms, fntdead = hooks_build.load_prebuilt_blob(region)
            log("hook blob %d bytes, end %08x, free %d bytes (dead slots %d B)" % (
                len(blob), syms["__blob_end"], hb_rc["blob_end"] - syms["__blob_end"],
                sum(len(r) for _, r in fntdead)))
            if write_sidecars and out_path:
                json.dump({k: "%08x" % v for k, v in syms.items()},
                          open(os.path.splitext(out_path)[0] + ".syms.json", "w"), indent=1)

            def patch(exe, pos):
                lbas = [pos[dz_path(p)][0] if dz_path(p) in pos else None for p in stream]
                rpos = pos.get("/RES.DZ")
                r8pos = pos.get("/RAM8.BIN")
                nm_info = None
                if nmenu_raw is not None and "/NMENU.DZ" in pos:
                    nlba, ndz_sz = pos["/NMENU.DZ"]
                    nm_info = (nlba, ndz_sz, len(nmenu_raw), nmenu_sig)
                arc_lbas = None
                if arc_data and "/ROM.DZ" in pos:
                    arc_lbas = [pos["/SND/CROBGM.DZ"][0], pos["/GAME1/PLYRCHR.DZ"][0],
                                pos["/ROM.DZ"][0], arc_data["map_lba_base"]]
                sdz_lbas = []
                if sdz and "/SDZ.DZ" in pos:
                    sbase = pos["/SDZ.DZ"][0]
                    sdz_lbas = [sbase + off_s for _, _, off_s in sdz]
                out = hooks_build.patch_exe(
                    exe, pos, blob, syms, irq, lbas, park,
                    res_pos=rpos, arc_lbas=arc_lbas, nmenu_info=nm_info,
                    sdz_lbas=sdz_lbas, ram8_pos=r8pos, fntdead=fntdead,
                    dz=dz, sdz=sdz, region=region,
                )
                if logo and pos:
                    out = bootcards.apply_to_exe(
                        out, img, menu_m2=menu_blobs[2] if menu_blobs else None, log=log, region=region
                    )
                if side and pos:
                    json.dump(hooks_build.ram_extra(out, res_pack, nmenu_raw, region=region), open(side, "w"))
                return out

        prog("patch", 1.0, "Executable and overlays ready")
        prog("image", 0.0, "Writing disc layout and sealing EDC/ECC...")
        fixed = None
        if arc_data:
            sl, ssz = img.files[SUBMAP]
            ml, msz = img.files[MONSTER]
            fixed = {SUBMAP: (sl, ssz, arc_data["map_data"]), MONSTER: (sl, msz, None)}
        elif interleave:
            fixed = interleave_maps(img)

        pos, free = iso.build(img, front, tail, contents, out_path,
                              exe_patch=patch, fixed=fixed, overlay=overlay)
        prog("image", 1.0, "Disc image ready")
        return pos, free, front
    finally:
        img.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(paths.IMAGE_BIN))
    ap.add_argument("--out", default=str(paths.OUT_BIN))
    ap.add_argument("--no-relayout", action="store_true")
    ap.add_argument("--no-hooks", action="store_true")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--no-irq", action="store_true")
    ap.add_argument("--no-interleave", action="store_true")
    ap.add_argument("--no-stream", action="store_true")
    ap.add_argument("--no-logo", action="store_true", help="skip Pepa Soft House & disclaimer boot cards")
    ap.add_argument("--define", action="append", default=[], help="extra -D for the hooks")
    ap.add_argument("--park", type=int, default=8, help="idle frames before the drive pauses (0 = game's 3 min)")
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    pos, free, front = run_build(
        a.src, a.out,
        relayout=not a.no_relayout,
        hooks=not a.no_hooks,
        cache=not a.no_cache,
        irq=not a.no_irq,
        interleave=not a.no_interleave,
        stream_overlays=not a.no_stream,
        logo=not a.no_logo,
        defines=tuple(a.define),
        park=a.park,
        write_sidecars=True,
    )
    print("front free sectors:", free)
    for p in front:
        if p == "__GAP__":
            continue
        print("%7d %9d %s" % (pos[p][0], pos[p][1], p))


if __name__ == "__main__":
    main()
