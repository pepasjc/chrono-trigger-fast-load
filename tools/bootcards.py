"""Pepa Soft House boot card (Card 1) + Chrono Trigger fan-patch disclaimer artwork (Card 2).

Follows the exact bare-metal architecture and visual branding of the Pepa Soft House PS1 hacks:
  - Card 1: "PEPA SOFT HOUSE" (320x240 1-bit monochrome, 2.6 s hold)
  - Card 2: 7 slanted character portrait panels (all 7 Chrono Trigger heroes extracted at build
    time from the user's own disc — zero game art committed to source!) + title, subtitle,
    free fan-patch notice, project link, and @pepasjc follow line (4.5 s hold, START/X skip after 1 s).

Memory placement (inside SLUS_013.63's existing all-zero BSS gap 0x80062D00..0x80099F30):
  - IMG_AT   0x80064000 .. 0x80089800  Card 2 picture (320x240 15-bit RGB555, 153,600 B)
  - STUB_AT  0x80089800 .. < 0x80090000 Card 2 bare-metal stub (hooks/card2.S)
  - LOGO_AT  0x80094000 .. < 0x80099000 Card 1 stub + 1-bit bitmap (hooks/logo.S)
  - PS-EXE header pc0 (0x10): 0x80035E98 -> LOGO_AT
  - Zero extra bytes added to SLUS_013.63; both cards self-wipe before jumping to 0x80035E98.

Usage:
  python tools/bootcards.py preview ["disc/Final Fantasy Chronicles - Chrono Trigger (USA).bin"]
"""
import os
import struct
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PREBUILT = os.path.join(HERE, "prebuilt")
HOOKS = os.path.join(ROOT, "hooks")
OBJ = os.path.join(ROOT, "work", "logoobj")
from hooks_build import GCC  # noqa: E402  (MIPS_PREFIX from pepa config)

sys.path.insert(0, HERE)
import iso  # noqa: E402
from blobs import blobs  # noqa: E402
import nmenu_data  # noqa: E402

EXE_BASE = iso.EXE_BASE          # 0x80034500
EXE_HDR = 0x800
ENTRY = 0x80035E98               # stock SLUS_013.63 pc0
ZERO = (0x80062D00, 0x80099F30)  # all-zero BSS region in grown SLUS_013.63

W, H = 320, 240
IMG_AT = 0x80064000
IMG_LEN = W * H * 2              # 153,600 bytes (0x25800)
STUB_AT = IMG_AT + IMG_LEN       # 0x80089800
STUB_END = 0x80090000
LOGO_AT = 0x80094000
LOGO_END = 0x80099000

REGION_CFG = {
    "us": {
        "entry": 0x80035E98,
        "img_at": 0x80064000,
        "stub_at": 0x80089800,
        "stub_end": 0x80090000,
        "logo_at": 0x80094000,
        "logo_end": 0x80099000,
        "prebuilt_sub": "",
    },
    "jp": {
        "entry": 0x80035FE8,
        "img_at": 0x80065000,
        "stub_at": 0x8008A800,
        "stub_end": 0x80090000,
        "logo_at": 0x80094000,
        "logo_end": 0x80099000,
        "prebuilt_sub": "jp",
    },
}


def _prebuilt_dir(region="us"):
    sub = REGION_CFG[region]["prebuilt_sub"]
    return os.path.join(PREBUILT, sub) if sub else PREBUILT

# Card 1 timing & branding (exact match to Pepa Soft House PS1 hacks)
HOLD_S, ROUNDS = 2.6, 2
HBLANKS = int(HOLD_S / ROUNDS * 15734)
assert HBLANKS < 0x8000
CARD1_TITLE = "PEPA SOFT HOUSE"
CARD1_FONT = ("impact.ttf", 26)

# Card 2 timing & layout (TV-safe margins for SwanStation 8px top/bottom crop)
HOLD_FRAMES, SKIP_AFTER, LINES = 270, 60, 263  # 4.5 s; START/X skip after 1.0 s

TOP, BOT = 16, 88
PH = BOT - TOP                   # 72 px tall panels (exact fit for 72x72 portraits, zero top strip!)
SLANT = 10

# 7 slanted panels across x=9..310 (equal 9px left/right margins, all 7 Chrono Trigger heroes):
# Left 3 face inward-right (Crono, Marle, Lucca), center (Frog), right 3 face inward-left (Robo, Ayla, Magus)
PANELS = [
    (10, 51),
    (53, 94),
    (96, 137),
    (139, 180),
    (182, 223),
    (225, 266),
    (268, 309),
]

# (char_id, mirror_x, (top_rgb, bot_rgb), (dx, dy) nudge to center face/eyes in slanted panel)
CHARS = [
    (0, False, ((38, 86, 175), (10, 20, 58)),   (3, 0)),   # Crono (facing right-center)
    (1, False, ((24, 128, 178), (8, 34, 62)),   (0, 0)),   # Marle (facing center)
    (2, False, ((168, 38, 32), (52, 10, 12)),   (-1, 0)),  # Lucca (facing center)
    (4, False, ((28, 126, 72), (8, 36, 22)),    (-2, 0)),  # Frog (center hero)
    (3, True,  ((166, 114, 24), (50, 30, 8)),   (2, 0)),   # Robo (facing left-center)
    (5, False, ((176, 78, 22), (56, 20, 8)),    (1, 0)),   # Ayla (facing left-center)
    (6, False, ((110, 36, 152), (32, 10, 48)),  (2, 0)),   # Magus (facing left-center, bookends Crono!)
]

TITLE = "CHRONO TRIGGER"
SUB = "FAST LOAD PATCH v1.0"
LINES_TEXT = [
    "A free fan-made patch. Not affiliated with",
    "or endorsed by Square or Square Enix.",
    "This patch is free. If you paid for it,",
    "you were scammed.",
]
URL = "github.com/pepasjc/chrono-trigger-fast-load"
FOLLOW = "Follow me @pepasjc"
TEXT_GAPS = [8, 2, 6, 2, 6, 2, 7, 2]


def _rgb_to_c15(rgb):
    a = rgb.astype(np.uint16) >> 3
    return (a[..., 0] | (a[..., 1] << 5) | (a[..., 2] << 10)).astype(np.uint16)


def _c15_to_rgb(c15):
    return np.dstack([
        ((c15 & 31) << 3).astype(np.uint8),
        (((c15 >> 5) & 31) << 3).astype(np.uint8),
        (((c15 >> 10) & 31) << 3).astype(np.uint8),
    ])


def _grad(c0, c1, n):
    t = np.linspace(0.0, 1.0, n)[:, None]
    rgb = np.round((1.0 - t) * np.array(c0) + t * np.array(c1)).astype(np.uint16) >> 3
    return (rgb[:, 0] | (rgb[:, 1] << 5) | (rgb[:, 2] << 10)).astype(np.uint16)


def render_card1_image():
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(*CARD1_FONT)
    bb = d.textbbox((0, 0), CARD1_TITLE, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    cx, cy = W // 2, H // 2
    bar_w = tw + 24
    d.rectangle([cx - bar_w // 2, cy - th // 2 - 14, cx + bar_w // 2, cy - th // 2 - 10], fill=(0, 0, 0))
    d.rectangle([cx - bar_w // 2, cy + th // 2 + 10, cx + bar_w // 2, cy + th // 2 + 14], fill=(0, 0, 0))
    d.text((cx - tw // 2 - bb[0], cy - th // 2 - bb[1]), CARD1_TITLE, font=f, fill=(0, 0, 0))
    return im


def render_card1_bits():
    px = render_card1_image().convert("L").load()
    out = bytearray()
    for y in range(H):
        acc = 0
        for x in range(W):
            acc = (acc << 1) | (1 if px[x, y] < 128 else 0)
            if x % 8 == 7:
                out.append(acc)
                acc = 0
    return bytes(out)


def render_card2_overlay():
    """Render ONLY our own Card 2 static layout (black backdrop, white slanted
    panel borders, polygon panel map, and our fan-patch text). Zero game art!
    Returns (ov_c15[H,W] uint16, pmap[H,W] uint8, opaque_ov[H,W] uint8)."""
    from PIL import Image, ImageDraw, ImageFont
    polys = []
    for k, (xl, xr) in enumerate(PANELS):
        tl = xl if k == 0 else xl + SLANT
        tr = xr if k == len(PANELS) - 1 else xr + SLANT
        polys.append([(tl, TOP), (tr, TOP), (xr, BOT), (xl, BOT)])

    im = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(im)
    pm = Image.new("L", (W, H), 0)
    dp = ImageDraw.Draw(pm)
    bm = Image.new("L", (W, H), 0)
    db = ImageDraw.Draw(bm)
    for k, p in enumerate(polys):
        dp.polygon(p, fill=k + 1)
    for p in polys:
        d.line(p + [p[0]], fill=(255, 255, 255), width=2)
        db.line(p + [p[0]], fill=255, width=2)

    F = ImageFont.truetype
    rows = [
        (TITLE, F("impact.ttf", 20), (255, 210, 40), True),
        (SUB, F("impact.ttf", 15), (240, 50, 40), False),
    ]
    rows += [(s, F("arialbd.ttf", 12), (235, 235, 235), True) for s in LINES_TEXT]
    rows += [
        (URL, F("arialbd.ttf", 13), (110, 200, 255), True),
        (FOLLOW, F("arialbd.ttf", 11), (255, 210, 40), True),
    ]
    y = BOT + 2
    for (s, font, fill, shadow), g in zip(rows, TEXT_GAPS):
        y += g
        bb = d.textbbox((0, 0), s, font=font)
        x = W // 2 - (bb[2] - bb[0]) // 2 - bb[0]
        if shadow:
            for dx, dy in ((1, 1), (2, 2), (1, 2), (2, 1)):
                d.text((x + dx, y + dy - bb[1]), s, font=font, fill=(0, 0, 0))
        d.text((x, y - bb[1]), s, font=font, fill=fill)
        y += bb[3] - bb[1]
    assert y <= H - 10, f"Card 2 text overflowed TV-safe area: y={y}"

    ov_c15 = _rgb_to_c15(np.asarray(im))
    pmap = np.asarray(pm, dtype=np.uint8)
    opaque_ov = ((pmap == 0) | (np.asarray(bm) > 0)).astype(np.uint8)
    return ov_c15, pmap, opaque_ov


def load_card2_overlay():
    """Load pre-rendered our-own Card 2 overlay (zero PIL / font dependency)."""
    d = np.load(os.path.join(PREBUILT, "card2_overlay.npz"))
    return d["ov_c15"], d["pmap"], d["opaque_ov"].astype(bool)


def extract_portraits(img_or_path, menu_m2=None):
    """Extract all 7 Akira Toriyama 48x48 portraits from the user's disc (/GAME1/MENU.BIN chunk 2).
    Returns list of 7 (rgb_48x48_uint8, opaque_48x48_bool)."""
    if menu_m2 is None:
        img = img_or_path if hasattr(img_or_path, "files") else iso.Image(img_or_path)
        menu_raw = iso.img_read(img, "/GAME1/MENU.BIN")
        m2 = list(blobs(menu_raw))[2][1]
    else:
        m2 = menu_m2
    pal_offs = [0x61FE0, 0x62040, 0x62020, 0x61FA0, 0x61FC0, 0x62000, 0x61F80]
    out = []
    for k in range(7):
        pal15 = np.array(struct.unpack_from("<16H", m2, pal_offs[k]), dtype=np.uint16)
        pal_rgb = np.stack([
            ((pal15 & 31) << 3).astype(np.uint8),
            (((pal15 >> 5) & 31) << 3).astype(np.uint8),
            (((pal15 >> 10) & 31) << 3).astype(np.uint8),
        ], axis=-1)
        idx = np.zeros((48, 48), dtype=np.uint8)
        base = 0x60000 + k * 0x480
        for ty in range(6):
            for tx in range(6):
                t = nmenu_data.snes4bpp_tile(m2, base + (ty * 6 + tx) * 32)
                idx[ty * 8:(ty + 1) * 8, tx * 8:(tx + 1) * 8] = t
        rgb = pal_rgb[idx]
        op = idx != 0
        out.append((rgb, op))
    return out


def compose_card2(img_or_path, menu_m2=None):
    """Compose the 320x240 15-bit RGB555 Card 2 image from the user's disc portraits +
    our pre-rendered overlay. Uses pure NumPy (zero PIL / font dependency)."""
    portraits = extract_portraits(img_or_path, menu_m2=menu_m2)
    ov_c15, pmap, opaque_ov = load_card2_overlay()

    sc = 72
    idx48 = (np.arange(sc) * 48) // sc  # symmetric 2-1-2-1 nearest-neighbor 1.5x upscale

    out = np.zeros((H, W), dtype=np.uint16)
    for k, (cid, flip, (g0, g1), (ndx, ndy)) in enumerate(CHARS):
        rgb48, op48 = portraits[cid]
        if flip:
            rgb48 = rgb48[:, ::-1]
            op48 = op48[:, ::-1]

        col = _rgb_to_c15(rgb48[idx48][:, idx48])
        op = op48[idx48][:, idx48]

        xl, xr = PANELS[k]
        tl = xl if k == 0 else xl + SLANT
        tr = xr if k == len(PANELS) - 1 else xr + SLANT
        panel_cx = (xl + xr + tl + tr) / 4.0

        ox = int(round(panel_cx - sc / 2.0)) + ndx
        oy = TOP + ndy

        pan = np.repeat(_grad(g0, g1, PH + 1)[:, None], W, axis=1)
        full = np.zeros((H, W), dtype=np.uint16)
        full[TOP:BOT + 1] = pan

        y0, x0 = max(oy, 0), max(ox, 0)
        y1, x1 = min(oy + sc, H), min(ox + sc, W)
        sub = (slice(y0 - oy, y1 - oy), slice(x0 - ox, x1 - ox))
        reg = full[y0:y1, x0:x1]
        m = op[sub]
        reg[m] = col[sub][m]

        sel = pmap == (k + 1)
        out[sel] = full[sel]

    out[opaque_ov] = ov_c15[opaque_ov]
    return out


def _link(src, name, at, defs, section):
    os.makedirs(OBJ, exist_ok=True)
    subprocess.check_call(
        [GCC + "gcc", "-mips1", "-G0", "-mno-abicalls", "-fno-pic"]
        + [f"-D{k}={v}" for k, v in defs.items()]
        + ["-c", src, "-o", name + ".o"],
        cwd=OBJ,
    )
    ld_path = os.path.join(OBJ, name + ".ld")
    with open(ld_path, "w") as f:
        f.write(
            f"SECTIONS {{\n  {section} 0x{at:08x} : {{ *({section}) }}\n"
            "  /DISCARD/ : { *(.reginfo) *(.MIPS.abiflags) *(.pdr) *(.comment) *(.gnu.attributes) "
            "*(.mdebug*) *(.eh_frame) *(.bss) *(.text) *(.data) }\n}\n"
        )
    subprocess.check_call([GCC + "ld", "-T", name + ".ld", name + ".o", "-o", name + ".elf"], cwd=OBJ)
    subprocess.check_call([GCC + "objcopy", "-O", "binary", "-j", section, name + ".elf", name + ".bin"], cwd=OBJ)
    blob = open(os.path.join(OBJ, name + ".bin"), "rb").read()
    assert len(blob) % 4 == 0
    return blob


def build_card1(region="us"):
    rc = REGION_CFG[region]
    os.makedirs(OBJ, exist_ok=True)
    bits = render_card1_bits()
    with open(os.path.join(OBJ, "card.bin"), "wb") as f:
        f.write(bits)
    blob = _link(
        os.path.join(HOOKS, "logo.S"),
        "logo" if region == "us" else f"logo_{region}",
        rc["logo_at"],
        dict(NEXT_ENTRY=f"0x{rc['stub_at']:08x}", DATA_LEN=len(bits), HBLANKS=HBLANKS, ROUNDS=ROUNDS),
        ".logo",
    )
    assert rc["logo_at"] + len(blob) <= rc["logo_end"], f"Card 1 too large: {len(blob)}"
    return blob


def build_card2_stub(entry=None, region="us"):
    rc = REGION_CFG[region]
    if entry is None:
        entry = rc["entry"]
    blob = _link(
        os.path.join(HOOKS, "card2.S"),
        "card2" if region == "us" else f"card2_{region}",
        rc["stub_at"],
        dict(
            ENTRY=f"0x{entry:08x}",
            IMG_AT=f"0x{rc['img_at']:08x}",
            IMG_WORDS=IMG_LEN // 4,
            HOLD_FRAMES=HOLD_FRAMES,
            SKIP_AFTER=SKIP_AFTER,
            LINES=LINES,
        ),
        ".card2",
    )
    assert rc["stub_at"] + len(blob) <= rc["stub_end"], f"Card 2 stub too large: {len(blob)}"
    return blob


def load_prebuilt_card1(region="us"):
    return open(os.path.join(_prebuilt_dir(region), "card1.bin"), "rb").read()


def load_prebuilt_card2_stub(region="us"):
    return open(os.path.join(_prebuilt_dir(region), "card2_stub.bin"), "rb").read()


def apply_to_exe(exe_bytes, img_or_path, menu_m2=None, log=print, region=None):
    """Inject Card 1 + Card 2 into the already-patched PS-EXE bytes.
    Does not grow the exe at all; uses existing all-zero BSS gap.
    Uses prebuilt card1.bin + card2_stub.bin + card2_overlay.npz (zero gcc / PIL at patch time)."""
    region = region or iso.detect_exe_region(exe_bytes)
    rc = REGION_CFG[region]
    exe = bytearray(exe_bytes)
    cur_entry = struct.unpack_from("<I", exe, 0x10)[0]
    assert cur_entry == rc["entry"], f"Unexpected {region} exe pc0: {cur_entry:#x}"

    def off(addr):
        return EXE_HDR + (addr - EXE_BASE)

    img_at, stub_at, stub_end = rc["img_at"], rc["stub_at"], rc["stub_end"]
    logo_at, logo_end = rc["logo_at"], rc["logo_end"]
    assert not any(exe[off(img_at):off(stub_end)]), f"{region} exe not zero at Card 2 region"
    assert not any(exe[off(logo_at):off(logo_end)]), f"{region} exe not zero at Card 1 region"

    c1 = load_prebuilt_card1(region)
    c2_img = compose_card2(img_or_path, menu_m2=menu_m2).astype("<u2").tobytes()
    c2_stub = load_prebuilt_card2_stub(region)

    exe[off(img_at):off(img_at) + len(c2_img)] = c2_img
    exe[off(stub_at):off(stub_at) + len(c2_stub)] = c2_stub
    exe[off(logo_at):off(logo_at) + len(c1)] = c1
    struct.pack_into("<I", exe, 0x10, logo_at)

    if log:
        log(f"bootcards: card1 {len(c1)} B @ {logo_at:08x}, card2 img {len(c2_img)} B @ {img_at:08x}, "
            f"stub {len(c2_stub)} B @ {stub_at:08x}, entry {cur_entry:08x} -> {logo_at:08x}")
    return bytes(exe)


def preview(src_bin):
    from PIL import Image
    out_dir = os.path.join(ROOT, "work", "logo")
    os.makedirs(out_dir, exist_ok=True)
    c1_im = render_card1_image()
    c1_path = os.path.join(out_dir, "card1_preview.png")
    c1_im.resize((W * 2, H * 2), Image.NEAREST).save(c1_path)

    c2_c15 = compose_card2(src_bin)
    c2_rgb = _c15_to_rgb(c2_c15)
    c2_im = Image.fromarray(c2_rgb, "RGB")
    c2_path = os.path.join(out_dir, "card2_preview.png")
    c2_2x_path = os.path.join(out_dir, "card2_preview_2x.png")
    c2_im.save(c2_path)
    c2_im.resize((W * 2, H * 2), Image.NEAREST).save(c2_2x_path)
    print(c1_path)
    print(c2_2x_path)


if __name__ == "__main__":
    src = sys.argv[2] if len(sys.argv) > 2 else str(__import__("paths").IMAGE_BIN)
    if len(sys.argv) > 1 and sys.argv[1] == "preview":
        preview(src)
    else:
        preview(src)
