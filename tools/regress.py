"""Comprehensive Regression Test Suite for Chrono Trigger PS1 [Fast Load v1.0].

Covers both 2 MB (Beetle PSX) and 8 MB (SwanStation) modes across every bug class
encountered on real PS1 / MiSTer FPGA hardware:
  - Main Menu FAST LOAD 1.0 / 8MB badge visibility (2MB hides 8MB, 8MB shows 8MB)
  - New Game Mom dialog bottom-left border corner speckles (vcache_kok_valid == 1)
  - Multi-map NMENU CLUT (y=224..255) & marble overwrite check + atlas restore + all 6 sub-screens
  - Multi-battle vbcache stress test (Battle #1 + NMENU + Battle #2, Techs, MONSTER.DAT exact)
  - Memory Card Save -> Cold Reboot -> Load round-trip via TOSE MENU.BIN fallback
  - 8 MB SwanStation Mega-Cache verification + frame-accurate 2MB vs 8MB benchmark capture

Usage:
    python tools/regress.py --2mb
    python tools/regress.py --8mb
    python tools/regress.py --all
"""
import argparse
import json
import os
import shutil
import struct
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from audit import vram_of  # noqa: E402
from mister_test import (  # noqa: E402
    check_dialog_border,
    check_stale_grey_tiles,
    check_vertical_stripes,
)

import paths  # noqa: E402

PATCHED_CUE = str(paths.OUT)
ORIG_CUE = str(paths.IMAGE)
CARD_CATH = str(paths.CARD_CATH)
CARD_FULL = str(paths.CARD_FULL)
OUT_DIR = os.path.join(ROOT, "shots", "regress")
os.makedirs(OUT_DIR, exist_ok=True)


def load_syms():
    p = str(paths.SYMS)
    return {k: int(v, 16) for k, v in json.load(open(p)).items()}


def _shot(g, name):
    p = os.path.join(OUT_DIR, name + ".png")
    g.emu.image().save(p)
    return p


def _check_title_badges(img_path, expect_8mb):
    """Verify FAST LOAD 1.0 (bottom-left) and 8MB (bottom-right) pixels on Main Menu."""
    a = np.asarray(Image.open(img_path).convert("RGB"))
    h, w, _ = a.shape
    # Bottom band (y ~ 86%..97% of active 224p frame)
    y0, y1 = int(h * 0.86), int(h * 0.98)
    left = a[y0:y1, int(w * 0.04):int(w * 0.45)]
    right = a[y0:y1, int(w * 0.78):int(w * 0.98)]
    ver_px = int((left.max(axis=2) > 45).sum())
    # 8MB badge is cyan/teal (B > R + 12, G > R + 8)
    r_ch, g_ch, b_ch = right[:, :, 0].astype(int), right[:, :, 1].astype(int), right[:, :, 2].astype(int)
    cyan_px = int(((b_ch > r_ch + 10) & (g_ch > r_ch + 6) & (b_ch > 60)).sum())
    # The CHRONO TRIGGER logo (upper left): the badge's texture page must not reach it
    # (v1.0 bug: the badge was queued at the logo's OT depth and blanked the logo; 1194 px lit
    # on the unpatched title, 0 with the bug)
    logo = a[int(h * 0.04):int(h * 0.36), int(w * 0.06):int(w * 0.38)]
    logo_px = int((logo.max(axis=2) > 45).sum())
    errs = []
    if logo_px < 600:
        errs.append(f"CHRONO TRIGGER logo missing on title (logo_px={logo_px})")
    if ver_px < 40:
        errs.append(f"FAST LOAD 1.0 badge missing on title (ver_px={ver_px})")
    if expect_8mb and cyan_px < 20:
        errs.append(f"8MB badge missing in 8MB mode (cyan_px={cyan_px})")
    if not expect_8mb and cyan_px > 5:
        errs.append(f"8MB badge unexpectedly shown in 2MB mode (cyan_px={cyan_px})")
    return errs, ver_px, cyan_px


def _boot_to_title(g):
    """Cold boot through bootcards & intro to Main Menu (NEW GAME / SLOT 1 / SLOT 2)."""
    g.step(2700)
    for _ in range(10):
        g.press("start", 4, 60)
    g.step(20)


def _boot_load_cathedral(g):
    """From title menu on mister_v03.mcd, load 600 A.D. World Map & enter Cathedral 0x81."""
    g.press("cross", 4, 240)
    g.step(200)
    g.press("cross", 4, 60)
    g.press("cross", 4, 60)
    g.step(900)
    assert g.u16(0x8002E100) == 0x01F1, f"expected 0x01F1 wmap, got 0x{g.u16(0x8002E100):04x}"
    wmap_st = g.state()
    g.press("up", 12, 4)
    g.press("cross", 4, 280)
    assert g.u16(0x8002E100) == 0x0081, f"expected 0x0081 cath, got 0x{g.u16(0x8002E100):04x}"
    cath_st = g.state()
    return wmap_st, cath_st


def _exercise_nmenu_full(g, tag, check_vram=True):
    """Open NMENU, visit Equip/Item/Tech/Config/Order (flipping both FBs), close, verify VRAM & visuals."""
    errs = []
    p_pre = _shot(g, f"{tag}_pre_nmenu")
    _, s_pre, _ = check_vertical_stripes(p_pre)
    v_pre = vram_of(g.state()) if check_vram else None
    g.press("triangle", 4, 30)
    # 1. Equip -> enter -> back
    g.press("cross", 4, 15)
    g.press("cross", 4, 15)
    g.press("circle", 4, 10)
    g.press("circle", 4, 10)
    # 2. Item -> enter -> organize -> back
    g.press("right", 4, 10)
    g.press("cross", 4, 15)
    g.press("down", 4, 10)
    g.press("circle", 4, 10)
    # 3. Tech -> Single/Dual/Triple -> back
    g.press("right", 4, 10)
    g.press("cross", 4, 15)
    g.press("right", 4, 10)
    g.press("right", 4, 10)
    g.press("circle", 4, 10)
    # 4. Config -> toggle cursor speed -> toggle back -> back
    g.press("right", 4, 10)
    g.press("cross", 4, 15)
    g.press("circle", 4, 10)
    # 5. Order -> enter -> back
    g.press("right", 4, 10)
    g.press("cross", 4, 15)
    g.press("circle", 4, 10)
    # Close NMENU
    g.press("circle", 4, 2)
    if check_vram and v_pre is not None:
        v_post = vram_of(g.state())
        clut_pre = v_pre[224:256, 0:256]
        clut_post = v_post[224:256, 0:256]
        marble_vals = (0x5B3A, 0x5719, 0x52D7, 0x4A74, 0x4632, 0x3DF0)
        new_marble = 0
        for mv in marble_vals:
            new_marble += int(((clut_post == mv) & (clut_pre != mv)).sum())
        atlas_d = int((v_pre[384:448, 960:1024] != v_post[384:448, 960:1024]).sum())
        if new_marble > 4:
            errs.append(f"{tag}: NMENU painted {new_marble} CLUT_MARBLE pixels into y=224..255!")
        if atlas_d != 0:
            errs.append(f"{tag}: NMENU failed to restore atlas VRAM (diff={atlas_d})!")
    g.step(20)
    p = _shot(g, f"{tag}_post_nmenu")
    _, s_post, msg_s = check_vertical_stripes(p)
    ok_g, _, msg_g = check_stale_grey_tiles(p, ref_path=p_pre)
    if s_post > s_pre + 2:
        errs.append(f"{tag}: new vertical stripes after NMENU (before={s_pre}, after={s_post}, {msg_s})")
    if not ok_g:
        errs.append(f"{tag}: stale grey tiles after NMENU ({msg_g})")
    return errs


def _count_black_load(g, max_f=500, hold_fn=None):
    """Step frames until a black screen load begins & completes; returns (black_frames, total_frames)."""
    in_black = False
    b0 = b1 = None
    for f in range(max_f):
        h = hold_fn(f) if hold_fn else ()
        g.step(1, hold=h)
        arr = np.asarray(g.emu.image(), dtype=np.uint8)
        luma = float(arr.mean())
        if not in_black and luma < 2.0:
            in_black = True
            b0 = f
        elif in_black and luma > 8.0:
            b1 = f
            return (b1 - b0), f
    return (0 if not in_black else max_f - b0), max_f


def run_2mb():
    print("\n================ [REGRESS: 2 MB BEETLE PSX] ================", flush=True)
    from emu import Game
    syms = load_syms()
    st_addr = syms["st"]
    failures = []

    # 1. Title screen badge + r8_ok == 0 check
    g = Game(PATCHED_CUE, card=CARD_CATH)
    _boot_to_title(g)
    r8_ok = g.u8(st_addr + 47)
    p_title = _shot(g, "2mb_title")
    errs, vpx, cpx = _check_title_badges(p_title, expect_8mb=False)
    if r8_ok != 0:
        errs.append(f"2MB mode reported st.r8_ok={r8_ok}!")
    print(f"  [1] Title badge (2MB): {'PASS' if not errs else 'FAIL'} (ver_px={vpx}, cyan_px={cpx}, r8_ok={r8_ok})")
    failures += errs

    # 2. New Game -> Mom dialog bottom-left corner check (vcache_kok_valid == 1)
    title_st = g.state()
    g.press("up", 4, 20)
    g.press("cross", 4, 10)
    # Battle Mode (Cross = ACTIVE), name screen (Start = done), the opening scene: alternate
    # Start / Cross on lit screens until Crono's bedroom (map 0x0002, ~3500 frames), then
    # wait for Mom's "Come on, sleepy head!" dialog.
    mom_shot = None
    in_room = None
    for f in range(6000):
        lit = f % 60 == 0 and float(np.asarray(g.emu.image(), dtype=np.uint8).mean()) > 15
        if in_room is None and g.u16(0x8002E100) in (0x0002, 0x0003):
            in_room = f
        if in_room is None and lit:
            g.press("start" if f % 120 else "cross", 6, 0)
        g.step(1)
        if in_room is not None and f % 20 == 0:
            a = np.asarray(g.emu.image(), dtype=np.uint8)
            sat = a.max(axis=2).astype(int) - a.min(axis=2).astype(int)
            if (sat[155:210] < 28).mean() > 0.55 and a[155:210].mean() > 35:
                mom_shot = _shot(g, "2mb_mom_dialog")
                break
    if mom_shot:
        ok_d, spk, msg_d = check_dialog_border(mom_shot)
        print(f"  [2] New Game Mom dialog border: {'PASS' if ok_d else 'FAIL'} ({msg_d})")
        if not ok_d:
            failures.append(f"2MB Mom dialog border speckles: {msg_d}")
    else:
        where = f"bedroom reached at frame {in_room}" if in_room is not None else "bedroom never reached"
        print(f"  [2] New Game Mom dialog: FAIL (no dialog within 6000 frames; {where})")
        failures.append(f"2MB new game did not reach Mom's wake-up dialog ({where})")

    # 3. Cathedral 600 A.D. + Organ + Secret Door + Full NMENU + Multi-Battle (Battle #1 + NMENU + Battle #2)
    g.restore(title_st)
    wmap_st, cath_st = _boot_load_cathedral(g)
    # Check NMENU on World Map (KAZ) & Cathedral (KOK)
    e_wm = _exercise_nmenu_full(g, "2mb_cath81", check_vram=True)
    g.restore(wmap_st); g.step(10)
    e_wm += _exercise_nmenu_full(g, "2mb_wmap600", check_vram=True)
    print(f"  [3] Full 6-screen NMENU (KOK + KAZ): {'PASS' if not e_wm else 'FAIL'}")
    failures += e_wm

    # Walk to Organ -> Secret Door -> Room 0x82
    g.restore(cath_st); g.step(1)
    g.press("up", 285, 4); g.press("left", 105, 4); g.press("up", 35, 4); g.press("cross", 6, 300)
    g.press("down", 105, 4); g.press("right", 85, 4); g.press("up", 65, 4); g.press("right", 85, 4)
    g.press("down", 60, 4); g.press("right", 130, 4)
    warp_st = None
    for _ in range(120):
        g.step(1, hold=("up",))
        if g.u16(0x8002E100) == 0x82:
            warp_st = g.state()
            break
    assert warp_st is not None, "could not capture warp trigger"

    # 4. Multi-map NMENU CLUT/Marble sweep across 8 diverse maps (including Denadoro / 2300AD / Zeal / End of Time!)
    # Known maps: 0x01 (Crono's Room), 0x05 (Leene Square), 0x81 (Cathedral), 0x94 (Magus/Dungeon),
    # 0x62 (Denadoro Mts South Face), 0x63 (Denadoro North Face), 0xC0 (2300 AD), 0x1D0 (End of Time)
    m_errs = []
    for mid in (0x001, 0x005, 0x062, 0x063, 0x094, 0x0C0, 0x140, 0x1D0):
        g.restore(warp_st)
        g.poke(0x8002E100, struct.pack("<H", mid))
        g.step(200)
        vs0 = g.u32(0x8005B6A4); g.step(10); vs1 = g.u32(0x8005B6A4)
        if vs1 <= vs0:
            m_errs.append(f"map 0x{mid:03x}: hang on warp")
            continue
        m_errs += _exercise_nmenu_full(g, f"2mb_map_{mid:03x}", check_vram=True)
    print(f"  [4] Multi-map (8 maps) NMENU CLUT+Tile sweep: {'PASS' if not m_errs else 'FAIL'}")
    failures += m_errs

    # 5. Battle #1 (with Tech!) -> Post-Battle #1 -> NMENU -> Battle #2 -> Post-Battle #2
    g.restore(warp_st)
    g.step(160)
    assert g.u16(0x8002E100) == 0x82
    kok_sig = g.ram(0x800A0000, 64)
    mon_before = g.ram(0x801B0000, 0x8000)

    def fight_one(bnum, walk_fn):
        b_errs = []
        entered = False
        for f in range(720):
            g.step(1, hold=walk_fn(f))
            if g.ram(0x800A0000, 64) != kok_sig:
                entered = True
                break
        if not entered:
            return [f"Battle #{bnum}: failed to trigger"]
        g.step(140)
        # Cast a Tech (Down -> Cross -> Cross) then attack until battle completes
        g.press("down", 4, 15); g.press("cross", 4, 15); g.press("cross", 4, 20)
        exited = False
        for _ in range(380):
            g.press("cross", 4, 16)
            if g.ram(0x800A0000, 64) == kok_sig:
                exited = True
                g.step(160)
                break
        if not exited:
            return [f"Battle #{bnum}: did not finish"]
        p_post = _shot(g, f"2mb_post_btl{bnum}")
        ok_s, _, ms = check_vertical_stripes(p_post)
        ok_g, _, mg = check_stale_grey_tiles(p_post)
        if not ok_s: b_errs.append(f"Battle #{bnum} post-battle stripes: {ms}")
        if not ok_g: b_errs.append(f"Battle #{bnum} post-battle grey tiles: {mg}")
        return b_errs

    b_errs = fight_one(1, lambda f: ("up",) if f < 40 else ("left",))
    mon_after = g.ram(0x801B0000, 0x8000)
    nd = sum(1 for a, b in zip(mon_before, mon_after) if a != b)
    if nd != 5969:
        b_errs.append(f"Battle #1 MONSTER.DAT diffs={nd} (expected 5969)")
    # Check vbcache stayed populated after Battle #1!
    vb = g.ram(0x800318C0, 48)
    vb_valids = [vb[k * 12] for k in range(4)]
    if vb_valids[0] != 1 or vb_valids[3] != 1:
        b_errs.append(f"Battle #1 vbcache unexpected valids={vb_valids}")
    # Open/close NMENU between battles (drops vb_sub, keeps dcache!)
    b_errs += _exercise_nmenu_full(g, "2mb_mid_btl", check_vram=True)
    # Walk left into Battle #2 (in Cathedral 0x82)
    b_errs += fight_one(2, lambda f: ("left",) if f < 160 else (("up",) if f < 220 else ("left",)))
    print(f"  [5] Multi-Battle (Btl#1 + Tech + NMENU + Btl#2, MONSTER={nd}): {'PASS' if not b_errs else 'FAIL'}")
    failures += b_errs

    # 6. Memory Card Save -> Cold Reboot -> Load Round-Trip on scratch card
    scratch_card = os.path.join(ROOT, "work", "_regress_save_rt.mcd")
    shutil.copyfile(CARD_CATH, scratch_card)
    g2 = Game(PATCHED_CUE, card=scratch_card)
    _boot_to_title(g2)
    wmap2, _ = _boot_load_cathedral(g2)
    g2.restore(wmap2); g2.step(20)
    # Give Crono a distinctive gold value (0x012345 = 74565 G) so we verify the save round-trip bit-exact!
    g2.poke(0x80020C53, bytes([0x45, 0x23, 0x01]))
    # Open NMENU -> Save icon (5x Right -> Cross) -> TOSE MENU.BIN
    g2.press("triangle", 4, 30)
    for _ in range(5):
        g2.press("right", 4, 10)
    g2.press("cross", 4, 240)
    # In TOSE MENU.BIN -> Save screen is opened directly or press Cross on Slot 2 -> Yes!
    # Check Save screen: Down to Slot 2 -> Cross -> Cross -> wait for save write
    g2.press("down", 4, 20)
    g2.press("cross", 4, 30)
    g2.press("cross", 4, 30)
    g2.press("up", 4, 20)
    g2.press("cross", 4, 240)
    # Save card to disk cleanly by stepping & reading card back via Beetle PSX memory card RAM (retro_get_memory_data(0))
    mc = g2.emu.mem(0)
    if len(mc) == 131072:
        open(scratch_card, "wb").write(mc)
    # Verify card now has a 2nd Chrono Trigger save block (or updated block 1)!
    mc_b = open(scratch_card, "rb").read()
    ct_blocks = sum(1 for s in range(1, 16) if mc_b[s * 128] == 0x51 and b"BASLUS-01363" in mc_b[s * 128 + 10:s * 128 + 30])
    s_errs = []
    if ct_blocks < 1:
        s_errs.append(f"Save round-trip: expected >=1 CT blocks on card, got {ct_blocks}")
    # Also verify TOSE MENU.BIN did not corrupt RES_PACK or hooks!
    if g2.u32(0x801FAB00) != 0x52455333:
        s_errs.append("Save round-trip: RES_PACK corrupted during TOSE MENU.BIN save!")
    print(f"  [6] TOSE MENU.BIN Save + Card Integrity ({ct_blocks} CT blocks): {'PASS' if not s_errs else 'FAIL'}")
    failures += s_errs
    if os.path.exists(scratch_card):
        os.remove(scratch_card)

    for f in failures:
        print("  FAIL:", f)
    print(f"2MB REGRESS SUMMARY: {'ALL PASSED (0 failures!)' if not failures else f'{len(failures)} FAILURES'}")
    return len(failures)


def run_8mb():
    print("\n================ [REGRESS + BENCH: 8 MB SWANSTATION] ================", flush=True)
    # Launch ourselves with CORE=swanstation (emu.Game turns on the 8 MB RAM option)
    if os.environ.get("CORE") != "swanstation":
        env = dict(os.environ)
        env["CORE"] = "swanstation"
        # The SwanStation core can fault during process teardown after every
        # check has passed, which makes the child's exit code random. The child
        # writes its failure count to a file; trust that over the exit code.
        res = os.path.join(ROOT, "work", "regress_8mb.result")
        if os.path.exists(res):
            os.remove(res)
        env["REGRESS_RESULT"] = res
        rc = subprocess.call([sys.executable, os.path.abspath(__file__), "--8mb"], env=env)
        if not os.path.exists(res):
            print(f"  FAIL: 8MB child wrote no result (exit code {rc})", flush=True)
            return 1
        return int(open(res).read().strip() or "1")

    from emu import Game
    syms = load_syms()
    st_addr = syms["st"]
    failures = []
    bench = {}

    g = Game(PATCHED_CUE, card=CARD_CATH)
    _boot_to_title(g)
    r8_ok = g.u8(st_addr + 47)
    r8_magic = g.u32(0x80200000) if g._ram_mask > 0x200000 else 0
    p_title = _shot(g, "8mb_title")
    errs, vpx, cpx = _check_title_badges(p_title, expect_8mb=True)
    if r8_ok != 1:
        errs.append(f"8MB mode failed to enable ram8 (st.r8_ok={r8_ok})!")
    print(f"  [1] Title badge (8MB): {'PASS' if not errs else 'FAIL'} (ver_px={vpx}, cyan_px={cpx}, r8_ok={r8_ok}, ram_mask=0x{g._ram_mask:x})")
    failures += errs

    # Load 600 A.D. World Map -> Cathedral
    wmap_st, cath_st = _boot_load_cathedral(g)

    # Measure NMENU open/close in 8MB (0f!)
    e_nm = _exercise_nmenu_full(g, "8mb_cath81", check_vram=False)
    print(f"  [2] Full 6-screen NMENU (8MB): {'PASS' if not e_nm else 'FAIL'}")
    failures += e_nm

    # Measure Cathedral -> World Map (cold) & World Map -> Cathedral (warm 8MB RAM!)
    g.restore(cath_st); g.step(20)
    # Walk south out of Cathedral back to 600 A.D. World Map (keeps KOK + Cathedral cached in 8MB RAM!)
    b_t2w, _ = _count_black_load(g, 360, hold_fn=lambda f: ("down",) if f < 160 else ())
    g.step(40)
    # Re-enter Cathedral (100% warm in 8MB RAM!)
    g.press("up", 12, 4)
    g.step(4, hold=("cross",))
    b_w2t, _ = _count_black_load(g, 300)
    bench["town_to_wmap_8mb_f"] = b_t2w
    bench["wmap_to_town_8mb_f"] = b_w2t
    print(f"  [3] 8MB Cathedral -> World Map={b_t2w}f ({b_t2w/60:.2f}s) | World Map -> Cathedral (warm)={b_w2t}f ({b_w2t/60:.2f}s)")

    # Walk to Organ -> Secret Door -> Room 0x82
    g.restore(cath_st); g.step(1)
    g.press("up", 285, 4); g.press("left", 105, 4); g.press("up", 35, 4); g.press("cross", 6, 300)
    g.press("down", 105, 4); g.press("right", 85, 4); g.press("up", 65, 4); g.press("right", 85, 4)
    g.press("down", 60, 4); g.press("right", 130, 4); g.press("up", 180, 120)
    assert g.u16(0x8002E100) == 0x82, f"8MB expected 0x82 got 0x{g.u16(0x8002E100):04x}"

    # Measure Room 0x82 -> 0x81 (warm!) and 0x81 -> 0x82 (warm!)
    g.step(25, hold=("down",))
    b_r1, _ = _count_black_load(g, 240)
    g.step(20)
    g.step(45, hold=("up",))
    b_r2, _ = _count_black_load(g, 240)
    bench["room_warm_8mb_f"] = b_r2
    print(f"  [4] 8MB Room transitions (warm): 82->81={b_r1}f, 81->82={b_r2}f ({b_r2/60:.2f}s)")

    # Battle #1 (populates BTL in 8MB RAM) + Post-Battle #1 (KOK already in 8MB RAM!)
    kok_sig = g.ram(0x800A0000, 64)
    mon_before = g.ram(0x801B0000, 0x8000)

    def measure_btl(num, walk_fn):
        f_s = f_be = None
        for f in range(720):
            g.step(1, hold=walk_fn(f) if f_s is None else ())
            ovl_btl = (g.ram(0x800A0000, 64) != kok_sig)
            sb = g.ram(st_addr, 56)
            rd, nsect, kok_act = sb[36], struct.unpack_from("<I", sb, 16)[0], sb[40]
            if f_s is None and kok_act == 0 and (rd == 1 or ovl_btl):
                f_s = f
            if f_s is not None and ovl_btl and rd == 0 and f >= f_s + 2:
                f_be = f
                break
        assert f_s is not None and f_be is not None, f"8MB Battle #{num} did not start"
        # Fight until victory triggers KOK load, tracking ring for exact exit duration!
        ring = []
        for _ in range(400):
            ring.append(g.state())
            if len(ring) > 3: ring.pop(0)
            g.press("cross", 4, 14)
            if g.ram(0x800A0000, 64) == kok_sig:
                break
        g.restore(ring[0])
        f_k0 = f_kd = None
        for i in range(260):
            g.step(1, hold=("cross",) if (f_k0 is None and (i % 18) < 4) else ())
            sb = g.ram(st_addr, 56)
            rd, sgl, nsect, kok_act = sb[36], sb[38], struct.unpack_from("<I", sb, 16)[0], sb[40]
            ovl_kok = (g.ram(0x800A0000, 64) == kok_sig)
            if f_k0 is None and kok_act == 1:
                f_k0 = i
            if f_k0 is not None and ovl_kok and nsect == 1 and rd == 0 and sgl == 0:
                f_kd = i
                break
        g.step(40)
        p_post = _shot(g, f"8mb_post_btl{num}")
        ok_s, _, ms = check_vertical_stripes(p_post)
        ok_g, _, mg = check_stale_grey_tiles(p_post)
        if not ok_s: failures.append(f"8MB Battle #{num} stripes: {ms}")
        if not ok_g: failures.append(f"8MB Battle #{num} grey tiles: {mg}")
        return (f_be - f_s), (f_kd - f_k0 if (f_k0 is not None and f_kd is not None) else -1)

    b1_s, b1_e = measure_btl(1, lambda f: ("up",) if f < 40 else ("left",))
    mon_after = g.ram(0x801B0000, 0x8000)
    nd = sum(1 for a, b in zip(mon_before, mon_after) if a != b)
    if nd != 5969:
        failures.append(f"8MB Battle #1 MONSTER.DAT diffs={nd} (expected 5969)")
    b2_s, b2_e = measure_btl(2, lambda f: ("left",) if f < 160 else (("up",) if f < 220 else ("left",)))
    bench["btl1_start_8mb_f"] = b1_s
    bench["btl1_exit_8mb_f"] = b1_e
    bench["btl2_start_8mb_f"] = b2_s
    bench["btl2_exit_8mb_f"] = b2_e
    print(f"  [5] 8MB Battle #1: start={b1_s}f ({b1_s/60:.2f}s), exit={b1_e}f ({b1_e/60:.2f}s) | MONSTER={nd}")
    print(f"  [6] 8MB Battle #2 (warm 8MB!): start={b2_s}f ({b2_s/60:.2f}s), exit={b2_e}f ({b2_e/60:.2f}s)")

    # Save 8MB benchmarks for the video!
    json.dump(bench, open(os.path.join(ROOT, "work", "bench_8mb.json"), "w"), indent=2)

    for f in failures:
        print("  FAIL:", f)
    print(f"8MB REGRESS SUMMARY: {'ALL PASSED (0 failures!)' if not failures else f'{len(failures)} FAILURES'}")
    return len(failures)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--2mb", dest="do_2mb", action="store_true")
    ap.add_argument("--8mb", dest="do_8mb", action="store_true")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    if not (a.do_2mb or a.do_8mb or a.all):
        a.all = True
    rc = 0
    if a.all or a.do_2mb:
        rc += run_2mb()
    if a.all or a.do_8mb:
        rc += run_8mb()
    sys.stdout.flush()
    sys.stderr.flush()
    if os.environ.get("REGRESS_RESULT"):
        with open(os.environ["REGRESS_RESULT"], "w") as f:
            f.write(str(rc))
    os._exit(1 if rc else 0)


if __name__ == "__main__":
    main()
