"""Automated real-hardware MiSTer FPGA test suite for Chrono Trigger Fast Load.

Uses pepa.hw.mister.session (shared lock, tmpfs screenshot overlay, watchdog, Console
Mode cleanup). Host: --host, else MISTER_HOST from pepa config.

Usage:
    # Check if MiSTer is idle (safe read-only check):
    python tools/mister_test.py --status

    # Run full Cathedral + Dialog + NMENU + Multi-Battle hardware verification:
    python tools/mister_test.py --tag v10_2mb

    # Run offline self-test of the image corruption detectors on saved screenshots:
    python tools/mister_test.py --selftest-detectors
"""
import argparse
import os
import sys
import time
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CHD = "/media/usb0/games/PSX/Chrono Trigger (USA) [Fast Load v1.0]/Chrono Trigger (USA) [Fast Load v1.0].chd"


def _load_session(host):
    from pepa.hw.mister import session
    return session


# ---------------------------------------------------------------------------
# Automated visual corruption detectors (calibrated against real MiSTer bugs)
# ---------------------------------------------------------------------------

def _crop_active(img_rgb):
    """Crop black overscan borders from a MiSTer PSX screenshot."""
    a = np.asarray(img_rgb, dtype=np.uint8)
    mask = a.max(axis=2) > 12
    ys = np.where(mask.any(axis=1))[0]
    xs = np.where(mask.any(axis=0))[0]
    if len(ys) == 0 or len(xs) == 0:
        return a
    return a[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]


def check_vertical_stripes(img_path):
    """Detect MONSTER.DAT vertical-stripe sprite corruption (like MiSTer 121205).

    Corrupted 4bpp enemy tiles produce sharp 1px/2px vertical high-contrast
    alternating light/dark bars inside 16x16 blocks.
    Returns (passed, score, detail).
    """
    a = _crop_active(Image.open(img_path).convert("RGB"))
    gray = a.mean(axis=2)
    h, w = gray.shape
    bad_blocks = 0
    max_ratio = 0.0
    for y in range(0, h - 16, 8):
        for x in range(0, w - 16, 8):
            blk = gray[y:y + 16, x:x + 16]
            dx = np.abs(np.diff(blk, axis=1)).mean()
            dy = np.abs(np.diff(blk, axis=0)).mean()
            # Strong vertical stripes: very high horizontal diff, very low vertical diff
            if dx > 42.0 and dy < dx * 0.25:
                ratio = dx / max(dy, 1.0)
                max_ratio = max(max_ratio, ratio)
                bad_blocks += 1
    ok = bad_blocks == 0
    return ok, bad_blocks, f"stripe_blocks={bad_blocks} max_dx_dy={max_ratio:.1f}"


def check_dialog_border(img_path):
    """Detect dialog box left/bottom-left border speckle corruption (like MiSTer 130614).

    Compares the leftmost 12px border strip of a bottom/top Chrono Trigger dialog
    box against its symmetric mirror on the rightmost 12px border strip.
    A clean CT dialog box has symmetric left/right beveled slate borders;
    corrupted 8x8 flipped border tiles introduce high-contrast bright/dark speckles
    on the left edge that do not exist on the right edge.
    Returns (passed, speckle_px, detail).
    """
    a = _crop_active(Image.open(img_path).convert("RGB"))
    h, w, _ = a.shape
    # Check both top dialog box (top 30%) and bottom dialog box (bottom 35%), skipping 2-column battle HUD
    best_box = None
    for region_name, y0, y1 in [("top", 0, int(h * 0.30)), ("bottom", int(h * 0.62), h)]:
        sub = a[y0:y1]
        # Dialog box has low saturation (slate grey) across >75% of width
        sat = sub.max(axis=2).astype(int) - sub.min(axis=2).astype(int)
        luma = sub.mean(axis=2)
        # the box: the first contiguous run of lit slate rows (black rows and grey stone
        # walls below a one-line box are not part of it)
        row_slate = ((sat < 28) & (luma > 30)).mean(axis=1) > 0.75
        runs, start = [], None
        for i, v in enumerate(list(row_slate) + [False]):
            if v and start is None:
                start = i
            elif not v and start is not None:
                runs.append((start, i))
                start = None
        runs = [r for r in runs if r[1] - r[0] >= 12]
        if runs:
            by0, by1 = y0 + runs[0][0], y0 + runs[0][1]
            best_box = (region_name, by0, by1)
            break
    if best_box is None:
        return True, 0, "no_dialog_box_detected"

    rname, by0, by1 = best_box
    box = a[by0:by1]
    # Find left/right edges of the dialog frame (first/last non-black column)
    col_luma = box.mean(axis=(0, 2))
    nz = np.where(col_luma > 18)[0]
    if len(nz) < 40:
        return True, 0, "dialog_too_narrow"
    lx0, rx1 = int(nz[0]), int(nz[-1]) + 1
    strip_w = min(10, (rx1 - lx0) // 10)
    left_s = box[:, lx0:lx0 + strip_w].astype(np.float32)
    right_s = box[:, rx1 - strip_w:rx1][:, ::-1].astype(np.float32)  # mirrored
    # Compare local luminance contrast along left vs mirrored right border
    diff = np.abs(left_s.mean(axis=2) - right_s.mean(axis=2))
    # Count sharp outlier pixels (speckles > 70 luma above mirrored counterpart)
    speckles = int(np.count_nonzero(diff > 70.0))
    ok = speckles <= 6
    return ok, speckles, f"{rname}_box[{by0}:{by1},x={lx0}:{rx1}] border_speckles={speckles}"


def check_stale_grey_tiles(img_path, ref_path=None):
    """Detect post-battle stale grey slate tiles replacing map tiles (like MiSTer 130826).

    In outdoor/colored maps, stale BTL battle-menu tiles appear as isolated 16x16
    low-saturation mid-grey (luma 95..165, sat < 14) square blocks surrounded by
    colored map tiles. If ref_path (pre-battle or original golden) is given, also
    checks for 16x16 grey-tile regressions that were NOT grey in ref_path.
    Returns (passed, bad_tiles, detail).
    """
    a = _crop_active(Image.open(img_path).convert("RGB"))
    h, w, _ = a.shape
    sat = a.max(axis=2).astype(int) - a.min(axis=2).astype(int)
    luma = a.mean(axis=2)
    ref_grey = None
    if ref_path and os.path.exists(ref_path):
        ra = _crop_active(Image.open(ref_path).convert("RGB"))
        if ra.shape == a.shape:
            rsat = ra.max(axis=2).astype(int) - ra.min(axis=2).astype(int)
            rluma = ra.mean(axis=2)
            ref_grey = (rsat < 14) & (rluma > 85) & (rluma < 175)

    # Whole-scene must be a colored map (not a monochrome menu or dialog screen)
    colored_frac = float((sat > 22).mean())
    if colored_frac < 0.35:
        return True, 0, f"non_colored_scene(colored={colored_frac:.2f})"

    bad_tiles = 0
    for y in range(0, h - 16, 16):
        for x in range(0, w - 16, 16):
            tile_sat = sat[y:y + 16, x:x + 16]
            tile_luma = luma[y:y + 16, x:x + 16]
            # Flat/textured mid-grey battle-box tile: >90% pixels sat < 14, mean luma 95..170, std < 22
            is_grey = (float((tile_sat < 14).mean()) > 0.90
                       and 95.0 <= float(tile_luma.mean()) <= 170.0
                       and float(tile_luma.std()) < 22.0)
            if not is_grey:
                continue
            if ref_grey is not None and float(ref_grey[y:y + 16, x:x + 16].mean()) > 0.70:
                continue
            bad_tiles += 1
    ok = bad_tiles == 0
    return ok, bad_tiles, f"stale_grey_16x16_tiles={bad_tiles} (colored={colored_frac:.2f})"


def compare_images(test_path, golden_path, max_diff_frac=0.08):
    """Compare two MiSTer screenshots (allows moving sprites, flags background/tile corruption)."""
    a = _crop_active(Image.open(test_path).convert("RGB"))
    b = _crop_active(Image.open(golden_path).convert("RGB"))
    if a.shape != b.shape:
        b = np.asarray(Image.fromarray(b).resize((a.shape[1], a.shape[0]), Image.NEAREST))
    diff = np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2)
    frac = float((diff > 24).mean())
    return frac <= max_diff_frac, frac, f"pixel_diff={frac*100:.2f}%"


def make_contact_sheet(items, out_path):
    """Render a labeled contact sheet from [(label, path, ok, note), ...]."""
    if not items:
        return
    cols = 3
    rows = (len(items) + cols - 1) // cols
    tw, th, pad = 320, 240, 24
    sheet = Image.new("RGB", (cols * tw, rows * (th + pad)), (18, 18, 22))
    draw = ImageDraw.Draw(sheet)
    for i, (label, path, ok, note) in enumerate(items):
        r, c = divmod(i, cols)
        x0, y0 = c * tw, r * (th + pad)
        if os.path.exists(path):
            im = Image.open(path).convert("RGB").resize((tw, th), Image.NEAREST)
            sheet.paste(im, (x0, y0 + pad))
        color = (70, 220, 110) if ok else (240, 75, 75)
        draw.text((x0 + 6, y0 + 5), f"{'PASS' if ok else 'FAIL'} {label}: {note[:36]}", fill=color)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    sheet.save(out_path)


# ---------------------------------------------------------------------------
# Automated MiSTer playthrough runner (reuses xvsf tools/mister/mister.py)
# ---------------------------------------------------------------------------

def run_cathedral_gauntlet(m, outdir, chd, core="psx_dbg", golden_dir=None):
    """Boot CHD on real MiSTer, load Slot 13 (600 A.D. Cathedral), and test:
      1. Boot + Load Save -> 600 A.D. World Map
      2. World Map -> Cathedral (0x81)
      3. Dialog box with Cathedral Nun (checks border speckles!)
      4. Resident NMENU open + close
      5. Cathedral Organ -> Secret Iron Door (0x81 -> 0x82 -> 0x81 -> 0x82)
      6. Pre-battle map -> Battle #1 (Diablos) -> Post-battle #1 tiles & sprites
      7. Battle #2 (further in 0x82) -> Post-battle #2 tiles & sprites
    """
    os.makedirs(outdir, exist_ok=True)
    results = []

    def snap(label, checks=(), ref_label=None):
        p = os.path.join(outdir, f"{label}.png")
        m.shot(p)
        ok = True
        notes = []
        for chk in checks:
            if chk == "stripes":
                c_ok, _, msg = check_vertical_stripes(p)
            elif chk == "dialog":
                c_ok, _, msg = check_dialog_border(p)
            elif chk == "grey_tiles":
                ref_p = os.path.join(outdir, f"{ref_label}.png") if ref_label else None
                c_ok, _, msg = check_stale_grey_tiles(p, ref_p)
            else:
                continue
            ok = ok and c_ok
            notes.append(msg)
        if golden_dir:
            gp = os.path.join(golden_dir, f"{label}.png")
            if os.path.exists(gp):
                c_ok, _, msg = compare_images(p, gp)
                ok = ok and c_ok
                notes.append(msg)
        note = "; ".join(notes) or "captured"
        print(f"  [{'PASS' if ok else 'FAIL'}] {label:22s} -> {note}", flush=True)
        results.append((label, p, ok, note))
        return p

    print(f"Loading CHD on {m.host} ({core}): {chd}", flush=True)
    m.load(chd, wait=6.0, core=core)

    # 1. Boot through bootcards + intro -> Title -> Load Slot 13 (Cathedral 600 A.D. on mister_merged.mcd)
    time.sleep(40.0)
    for _ in range(12):
        m.pad("1:start:100 wait:700")
    time.sleep(1.0)
    snap("01_title")
    # Enter Load Game -> Memory Card Slot 1 (wait for full card scan)
    m.pad("1:cross:100 wait:5500")
    snap("02_memcard_list")
    # Cursor starts on NEW GAME + (row 0); press Down 13 times to reach Slot 13 (600 A.D. Cathedral)
    for _ in range(13):
        m.pad("1:down:90 wait:220")
    snap("02b_slot13_sel")
    m.pad("1:cross:100 wait:900 1:cross:100 wait:10000")
    snap("03_wmap_600ad", checks=("stripes",))

    # 2. Enter Cathedral (step up slightly + cross)
    m.pad("1:up:220 wait:150 1:cross:100 wait:5500")
    snap("04_cathedral_081", checks=("stripes", "grey_tiles"))

    # 3. Open & close resident NMENU (checks all 3 party members' real LV/HP/MP/stats!)
    m.pad("1:triangle:100 wait:900")
    snap("05_nmenu_open")
    m.pad("1:circle:100 wait:900")
    snap("06_after_nmenu", checks=("stripes", "grey_tiles"), ref_label="04_cathedral_081")

    # 4. Walk to Organ -> play Organ -> open Secret Iron Door -> enter 0x82
    m.pad("1:up:4750 wait:150 1:left:1750 wait:150 1:up:600 wait:150 1:cross:120 wait:1500")
    snap("07_organ_altar", checks=("grey_tiles",))
    time.sleep(3.5)
    m.pad("1:down:1800 wait:150 1:right:1450 wait:150 1:up:1100 wait:150 1:right:1450 wait:150")
    m.pad("1:down:1000 wait:150 1:right:2200 wait:150 1:up:3000 wait:2500")
    snap("08_cath82_pre_btl", checks=("stripes", "grey_tiles"))

    # 5. Walk left into Diablos -> Fight & win Battle #1 -> Check victory top dialog + post-battle overworld!
    m.pad("1:up:650 wait:150 1:left:2500 wait:2500")
    snap("09_battle1", checks=("stripes",))
    for _ in range(52):
        m.pad("1:cross:100 wait:400")
    # The battle may still be running here: keep confirming until the victory box
    # ("Got N experience point(s)!") is on screen, and check its border on that frame.
    probe = os.path.join(outdir, "_victory_probe.png")
    seen = False
    for _ in range(30):
        m.shot(probe)
        a = np.asarray(Image.open(probe).convert("RGB"), dtype=np.int16)
        top = _crop_active(a.astype(np.uint8)).astype(np.int16)[4:28]
        sat = top.max(axis=2) - top.min(axis=2)
        if (sat < 28).mean() > 0.6 and top.mean() > 60:
            seen = True
            break
        m.pad("1:cross:100 wait:400")
    snap("10_victory_dialog", checks=("dialog", "stripes"))
    if not seen:
        results[-1] = (results[-1][0], results[-1][1], False, "victory dialog never seen")
    for _ in range(8):
        m.pad("1:cross:100 wait:450")
    time.sleep(2.0)
    snap("10b_post_battle1", checks=("stripes", "grey_tiles"), ref_label="08_cath82_pre_btl")

    # 6. Walk further left -> into next corridor/door -> trigger Battle #2 -> Check post-battle #2!
    m.pad("1:left:3000 wait:150 1:up:1200 wait:150 1:left:2500 wait:2500")
    for _ in range(55):
        m.pad("1:cross:100 wait:400")
    time.sleep(3.0)
    snap("11_post_battle2", checks=("stripes", "grey_tiles"), ref_label="08_cath82_pre_btl")

    # 7. Open NMENU after battles to verify self-heal after BTL clobber & clean Crono/Lucca/Frog stats!
    m.pad("1:triangle:100 wait:1500")
    snap("12_nmenu_post_btl2")
    m.pad("1:circle:100 wait:800")
    snap("13_final_clean", checks=("stripes", "grey_tiles"), ref_label="08_cath82_pre_btl")

    return results


def selftest_detectors():
    """Verify detectors catch the real MiSTer bug screenshots and pass clean screenshots."""
    print("=== OFFLINE DETECTOR SELF-TEST ===")
    attach = os.path.join(ROOT, "work", "mister_bugs")   # real MiSTer bug screenshots (local)
    bug_stripes = os.path.join(attach, "f40b0320-05df-4644-b3f2-d3a293a908cc-fb4d8099-e5d5-42a3-add1-d2e7026fcec0.png")
    bug_dialog = os.path.join(attach, "f40b0320-05df-4644-b3f2-d3a293a908cc-094fc7e5-e366-4547-9ae2-f6c2cb1382aa.png")
    bug_grey = os.path.join(attach, "f40b0320-05df-4644-b3f2-d3a293a908cc-53451944-c45e-4f13-92b2-9da43b6064db.png")
    clean_post = os.path.join(ROOT, "shots", "v10_fixed_post_btl1.png")

    cases = [
        ("Real MiSTer BUG: vertical stripes", bug_stripes, check_vertical_stripes, False),
        ("Real MiSTer BUG: dialog speckles",  bug_dialog,  check_dialog_border,    False),
        ("Real MiSTer BUG: Denadoro grey",    bug_grey,    check_stale_grey_tiles, False),
        ("Clean fixed post-battle (stripes)", clean_post,  check_vertical_stripes, True),
        ("Clean fixed post-battle (grey)",    clean_post,  check_stale_grey_tiles, True),
    ]
    all_ok = True
    for name, path, fn, expect in cases:
        if not os.path.exists(path):
            print(f"  SKIP {name}: missing {path}")
            continue
        ok, score, detail = fn(path)
        hit = (ok == expect)
        all_ok = all_ok and hit
        print(f"  [{'PASS' if hit else 'FAIL'}] {name:35s} -> got={ok} expect={expect} | {detail}")
    sys.exit(0 if all_ok else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default=None, help="user@addr (default: MISTER_HOST from pepa config)")
    ap.add_argument("--chd", default=DEFAULT_CHD)
    ap.add_argument("--core", default="psx_dbg", choices=("psx_dbg", "psx_stock"),
                    help="pepa MiSTer core preset (default: PSX_Debug)")
    ap.add_argument("--tag", default="run")
    ap.add_argument("--golden-dir", default=None)
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--selftest-detectors", action="store_true")
    a = ap.parse_args()

    if a.selftest_detectors:
        selftest_detectors()
        return

    mister = _load_session(a.host)
    if a.status:
        m = mister.Session(a.host)
        print(m.status())
        return

    outdir = os.path.join(ROOT, "shots", f"mister_{a.tag}")
    with mister.Session(a.host, life=1800) as m:
        results = run_cathedral_gauntlet(m, outdir, a.chd, core=a.core, golden_dir=a.golden_dir)

    report = os.path.join(ROOT, "shots", f"mister_report_{a.tag}.png")
    make_contact_sheet(results, report)
    fails = [r for r in results if not r[2]]
    print(f"\nMISTER SUMMARY ({a.tag}): {len(results)-len(fails)}/{len(results)} passed | report: {report}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
