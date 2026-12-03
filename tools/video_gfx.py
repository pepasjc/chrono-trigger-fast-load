"""1080p60 visual components for Chrono Trigger PS1 Fast Load v1.0 YouTube Video.

Provides:
  - Native PS1 frame auto-cropping (350x240 -> 320x240, 280x240 -> 256x224) + crisp scaling
  - Blurred darkened 16:9 backdrop generator
  - Bold Pepa Soft House gold/silver/cyan captions & title cards
  - Live frame-accurate on-screen stopwatch clocks (seconds + frames + DONE!/INSTANT! badges)
  - Part 2 Technical Deep Dive slides: syntax-highlighted C/MIPS code panels, TOSE overlay cycle
    diagram, Disc LBA before/after map, 2 MB RAM & 1 MB VRAM layout map, benchmark bar chart,
    and high-contrast bottom subtitle bar.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080

# Palette
BG_DARK = (10, 14, 26)
BG_PANEL = (17, 24, 42)
BG_CODE = (13, 18, 30)
BORDER_DIM = (48, 66, 102)
GOLD = (255, 212, 64)
GOLD_DARK = (176, 126, 20)
CYAN = (92, 225, 255)
GREEN = (62, 232, 138)
GREEN_BG = (16, 62, 40)
RED = (255, 92, 82)
RED_BG = (72, 22, 24)
AMBER = (255, 178, 56)
SILVER = (205, 216, 236)
WHITE = (248, 250, 255)
MUTED = (132, 148, 178)
PURPLE = (182, 132, 255)

_FONTS = {}


def font(name, size):
    k = (name, size)
    if k not in _FONTS:
        try:
            _FONTS[k] = ImageFont.truetype(name, size)
        except OSError:
            _FONTS[k] = ImageFont.truetype("arialbd.ttf", size)
    return _FONTS[k]


def crop_ps1(im):
    """Strip Beetle PSX black overscan pillars so 4:3 footage fills its box edge-to-edge."""
    w, h = im.size
    if (w, h) == (350, 240):
        return im.crop((15, 0, 335, 240))
    if (w, h) == (280, 240):
        return im.crop((12, 8, 268, 232))
    if (w, h) == (400, 240):
        return im.crop((34, 10, 386, 234))
    return im


def scale_crisp(im, tw, th):
    """Nearest-neighbor integer pre-scale then Lanczos fit for razor-sharp pixel art at 1080p."""
    im = crop_ps1(im)
    sw, sh = im.size
    mul = max(1, min(tw // sw, th // sh))
    if mul > 1:
        im = im.resize((sw * mul, sh * mul), Image.NEAREST)
    if im.size != (tw, th):
        im = im.resize((tw, th), Image.LANCZOS)
    return im


def blur_backdrop(im, brightness=0.34):
    """16:9 blurred darkened backdrop from a gameplay frame (matching Capcom trailer style)."""
    im = crop_ps1(im)
    bg = im.resize((W // 4, H // 4), Image.BILINEAR)
    bg = bg.filter(ImageFilter.GaussianBlur(radius=9))
    bg = bg.resize((W, H), Image.BILINEAR)
    arr = (np.asarray(bg, dtype=np.float32) * brightness).clip(0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def dark_gradient_bg():
    y = np.linspace(0.0, 1.0, H)[:, None]
    c0 = np.array([10, 15, 30], dtype=np.float32)
    c1 = np.array([18, 26, 48], dtype=np.float32)
    col = (c0 * (1 - y) + c1 * y).astype(np.uint8)
    arr = np.repeat(col[:, None, :], W, axis=1)
    # Subtle radial glow behind top-center
    yy, xx = np.mgrid[0:H, 0:W]
    dist = ((xx - W * 0.5) / 900.0) ** 2 + ((yy - H * 0.25) / 520.0) ** 2
    glow = np.exp(-dist * 1.4)[..., None] * np.array([18, 32, 56], dtype=np.float32)
    arr = np.clip(arr.astype(np.float32) + glow, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


_GRAD_BG = None


def get_grad_bg():
    global _GRAD_BG
    if _GRAD_BG is None:
        _GRAD_BG = dark_gradient_bg()
    return _GRAD_BG.copy()


def draw_shadow_text(d, xy, text, fnt, fill, shadow=(0, 0, 0), off=3, anchor=None):
    x, y = xy
    if anchor:
        d.text((x + off, y + off), text, font=fnt, fill=shadow, anchor=anchor)
        d.text((x, y), text, font=fnt, fill=fill, anchor=anchor)
    else:
        d.text((x + off, y + off), text, font=fnt, fill=shadow)
        d.text((x, y), text, font=fnt, fill=fill)


def draw_centered(d, y, text, fnt, fill, shadow=(0, 0, 0), off=4):
    bb = d.textbbox((0, 0), text, font=fnt)
    tw = bb[2] - bb[0]
    x = (W - tw) // 2 - bb[0]
    draw_shadow_text(d, (x, y - bb[1]), text, fnt, fill, shadow=shadow, off=off)
    return bb[3] - bb[1]


def draw_rounded_box(d, box, fill, outline=None, width=2, radius=14):
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def fit_font(d, text, font_name, max_size, max_w, min_size=11):
    """Return the largest font <= max_size whose rendered width fits strictly inside max_w."""
    for sz in range(max_size, min_size - 1, -1):
        fnt = font(font_name, sz)
        bb = d.textbbox((0, 0), text, font=fnt)
        if (bb[2] - bb[0]) <= max_w:
            return fnt
    return font(font_name, min_size)


def draw_fit_text(d, xy, text, font_name, max_size, max_w, fill, shadow=(0, 0, 0), off=1, anchor="lm", min_size=11):
    """Draw single-line text strictly auto-fitted inside max_w so it NEVER overflows its box."""
    fnt = fit_font(d, text, font_name, max_size, max_w, min_size=min_size)
    draw_shadow_text(d, xy, text, fnt, fill, shadow=shadow, off=off, anchor=anchor)
    return fnt


# ------------------------------------------------------------------ Part 1: Trailer Frames

def compose_single_shot(game_im, title=None, subtitle=None, badge=None, raw_fill=False):
    """Single 4:3 gameplay shot over blurred backdrop with bold gold/silver captions below."""
    if raw_fill:
        # Full-height 4:3 centered on pure black (for crisp boot cards!)
        canvas = Image.new("RGB", (W, H), (0, 0, 0))
        fg = scale_crisp(game_im, 1440, 1080)
        canvas.paste(fg, ((W - 1440) // 2, 0))
        return canvas

    canvas = blur_backdrop(game_im, brightness=0.30)
    d = ImageDraw.Draw(canvas)
    gw, gh = 1140, 824
    gx = (W - gw) // 2
    gy = 36
    # Outer glow border
    d.rectangle([gx - 5, gy - 5, gx + gw + 5, gy + gh + 5], outline=GOLD, width=3)
    canvas.paste(scale_crisp(game_im, gw, gh), (gx, gy))

    if badge:
        fb = font("arialbd.ttf", 24)
        bb = d.textbbox((0, 0), badge, font=fb)
        bw = bb[2] - bb[0] + 36
        draw_rounded_box(d, [gx + gw - bw - 18, gy + 18, gx + gw - 18, gy + 64],
                         fill=(14, 22, 40), outline=CYAN, width=2, radius=10)
        draw_shadow_text(d, (gx + gw - bw // 2 - 18, gy + 41), badge, fb, CYAN, off=2, anchor="mm")

    if title:
        bar = Image.new("RGBA", (W, 188), (8, 12, 22, 206))
        canvas.paste(bar, (0, H - 188), bar)
        d = ImageDraw.Draw(canvas)
        draw_fit_text(d, (W // 2, 938), title, "segoeuib.ttf", 48, W - 120, GOLD, off=3, anchor="mm")
        if subtitle:
            draw_fit_text(d, (W // 2, 1008), subtitle, "segoeui.ttf", 28, W - 120, SILVER, off=2, anchor="mm")
    return canvas


def compose_title_card(bg_im, lines, subtitle=None, pill=None, flash_alpha=0.0):
    """Clean editorial title / transition card over darkened Chrono Trigger footage."""
    canvas = blur_backdrop(bg_im, brightness=0.26) if bg_im is not None else get_grad_bg()
    d = ImageDraw.Draw(canvas)
    if pill:
        fp = fit_font(d, pill, "segoeuib.ttf", 26, W - 240)
        bb = d.textbbox((0, 0), pill, font=fp)
        pw = bb[2] - bb[0] + 56
        x0 = (W - pw) // 2
        draw_rounded_box(d, [x0, 256, x0 + pw, 310], fill=(18, 28, 52), outline=GOLD, width=2, radius=24)
        draw_shadow_text(d, (W // 2, 283), pill, fp, GOLD, off=2, anchor="mm")

    y = 368 if len(lines) == 2 else 318
    for idx, (txt, sz, col) in enumerate(lines):
        fnt = fit_font(d, txt, "segoeuib.ttf", int(sz * 0.92), W - 140)
        bb = d.textbbox((0, 0), txt, font=fnt)
        h = bb[3] - bb[1]
        draw_shadow_text(d, (W // 2, y + h // 2), txt, fnt, col, off=4, anchor="mm")
        y += h + 30

    if subtitle:
        d.rectangle([W // 2 - 380, y + 14, W // 2 + 380, y + 17], fill=GOLD)
        draw_fit_text(d, (W // 2, y + 54), subtitle, "segoeui.ttf", 31, W - 140, SILVER, off=2, anchor="mm")

    if flash_alpha > 0.01:
        arr = np.asarray(canvas, dtype=np.float32)
        arr = arr * (1.0 - flash_alpha) + 255.0 * flash_alpha
        canvas = Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGB")
    return canvas


def compose_sbs_clock(left_im, right_im, headline, subline,
                      left_state, right_state, bottom_summary=None):
    """Side-by-side comparison with LIVE synced stopwatch clocks (seconds + frames) on both panels!

    left_state / right_state = dict(
        mode='ready' | 'running' | 'done',
        frames=int,
        tag=str,          # e.g. 'INSTANT!' or '3.0x FASTER!' or 'LOADING...'
        is_fast=bool,
    )
    """
    canvas = get_grad_bg()
    d = ImageDraw.Draw(canvas)

    # Top Header
    draw_centered(d, 22, headline, font("impact.ttf", 58), GOLD, off=4)
    if subline:
        draw_centered(d, 90, subline, font("arialbd.ttf", 26), CYAN, off=2)

    pw, ph = 896, 650
    lx, rx = 44, W - 44 - pw
    py = 148

    # Column labels above each screen
    draw_rounded_box(d, [lx, py - 2, lx + pw, py + 44], fill=(24, 30, 44), outline=(110, 124, 152), width=2, radius=10)
    draw_fit_text(d, (lx + pw // 2, py + 21), "ORIGINAL PS1  (1999)", "segoeuib.ttf", 28, pw - 40, SILVER, off=1, anchor="mm")

    draw_rounded_box(d, [rx, py - 2, rx + pw, py + 44], fill=(20, 46, 36), outline=GREEN, width=2, radius=10)
    draw_fit_text(d, (rx + pw // 2, py + 21), "FAST LOAD v1.0  (2 MB & 8 MB)", "segoeuib.ttf", 28, pw - 40, GREEN, off=1, anchor="mm")

    # Video panels
    vy = py + 50
    d.rectangle([lx - 3, vy - 3, lx + pw + 3, vy + ph + 3], outline=(110, 122, 146), width=3)
    d.rectangle([rx - 3, vy - 3, rx + pw + 3, vy + ph + 3], outline=GOLD, width=3)
    canvas.paste(scale_crisp(left_im, pw, ph), (lx, vy))
    canvas.paste(scale_crisp(right_im, pw, ph), (rx, vy))

    # Live Stopwatch Clock Cards beneath BOTH panels!
    cy = vy + ph + 16
    ch = 114

    def draw_clock(x0, st):
        mode = st["mode"]
        f = st["frames"]
        sec = f / 60.0
        tag = st.get("tag", "")
        is_fast = st.get("is_fast", False)
        if mode == "ready":
            bg, bd, tcol, pcol = (20, 28, 44), BORDER_DIM, SILVER, MUTED
            t_str = "0.00s   (  0f)"
            pill_txt = tag or "READY"
        elif mode == "running":
            bg, bd, tcol, pcol = RED_BG, RED, AMBER, RED
            t_str = f"{sec:5.2f}s   ({f:3d}f)"
            pill_txt = tag or "LOADING..."
        else:  # done
            if is_fast:
                bg, bd, tcol, pcol = GREEN_BG, GREEN, GREEN, GREEN
            else:
                bg, bd, tcol, pcol = (44, 22, 26), RED, RED, AMBER
            t_str = f"{sec:5.2f}s   ({f:3d}f)"
            pill_txt = tag or "DONE"

        draw_rounded_box(d, [x0, cy, x0 + pw, cy + ch], fill=bg, outline=bd, width=4, radius=14)
        # Stopwatch icon dot
        dot_col = pcol if mode != "ready" else MUTED
        d.ellipse([x0 + 26, cy + 43, x0 + 54, cy + 71], fill=dot_col)
        # Main big numeric clock
        draw_shadow_text(d, (x0 + 76, cy + 57), t_str, font("consolab.ttf", 52), tcol, off=3, anchor="lm")
        # Status badge on right side of clock box
        fp = font("impact.ttf", 34)
        bb = d.textbbox((0, 0), pill_txt, font=fp)
        tw = bb[2] - bb[0]
        draw_shadow_text(d, (x0 + pw - 28 - tw // 2, cy + 57), pill_txt, fp, pcol, off=2, anchor="mm")

    draw_clock(lx, left_state)
    draw_clock(rx, right_state)

    if bottom_summary:
        draw_centered(d, cy + ch + 18, bottom_summary, font("arialbd.ttf", 32), WHITE, off=3)

    return canvas


# ------------------------------------------------------------------ Part 2: Technical Deep Dive

def draw_subtitles(canvas, text):
    """Clean editorial floating dark subtitle pill (matching the Making Of PS1 Tag Team style)."""
    if not text:
        return canvas
    lines = text.split("\n")
    tmp = ImageDraw.Draw(canvas)
    max_text_w = W - 260
    # Auto-fit subtitle font so even long 1-2 line captions sit cleanly inside the floating pill
    sz = 36
    while sz > 24:
        fnt = font("segoeuib.ttf", sz)
        if all((tmp.textbbox((0, 0), ln, font=fnt)[2] - tmp.textbbox((0, 0), ln, font=fnt)[0]) <= max_text_w for ln in lines):
            break
        sz -= 1
    fnt = font("segoeuib.ttf", sz)
    widths = [tmp.textbbox((0, 0), ln, font=fnt)[2] - tmp.textbbox((0, 0), ln, font=fnt)[0] for ln in lines]
    line_h = int(sz * 1.36)
    pad_x, pad_y = 44, 22
    pill_w = min(W - 120, max(widths) + pad_x * 2)
    pill_h = line_h * len(lines) + pad_y * 2
    x0 = (W - pill_w) // 2
    y0 = H - pill_h - 26

    # Fast local alpha composite ONLY on the pill bounding box (3x faster render!)
    pill_rgba = Image.new("RGBA", (pill_w, pill_h), (0, 0, 0, 0))
    od = ImageDraw.Draw(pill_rgba)
    od.rounded_rectangle([0, 0, pill_w - 1, pill_h - 1], radius=18, fill=(10, 12, 18, 226), outline=(58, 72, 102, 170), width=2)
    roi = canvas.crop((x0, y0, x0 + pill_w, y0 + pill_h)).convert("RGBA")
    blended = Image.alpha_composite(roi, pill_rgba).convert("RGB")
    canvas.paste(blended, (x0, y0))
    d = ImageDraw.Draw(canvas)

    yy = y0 + pad_y + line_h // 2
    for ln in lines:
        draw_shadow_text(d, (W // 2, yy), ln, fnt, WHITE, off=2, anchor="mm")
        yy += line_h
    return canvas


def compose_tech_frame(chapter_num, chapter_title, left_panel_im, broll_im, broll_label, subtitle):
    """Part 2 widescreen split frame:
      - Top header (chapter pill + title)
      - Left: crisp architecture diagram or syntax-highlighted code panel (1040 x 760)
      - Right: live 60fps Chrono Trigger gameplay B-roll (760 x 570) + live metric caption
      - Bottom: high-contrast burned-in subtitles
    """
    canvas = get_grad_bg()
    d = ImageDraw.Draw(canvas)

    # Top Header Bar
    d.rectangle([0, 0, W, 94], fill=(12, 18, 34))
    d.rectangle([0, 92, W, 96], fill=CYAN)

    pill = f"DEEP DIVE  {chapter_num:02d} / 08"
    draw_rounded_box(d, [40, 20, 290, 72], fill=(24, 42, 78), outline=CYAN, width=2, radius=12)
    draw_shadow_text(d, (165, 46), pill, font("arialbd.ttf", 24), CYAN, off=2, anchor="mm")
    draw_shadow_text(d, (318, 46), chapter_title, font("impact.ttf", 44), GOLD, off=3, anchor="lm")
    draw_shadow_text(d, (W - 44, 46), "CHRONO TRIGGER PS1  •  FAST LOAD v1.0", font("arialbd.ttf", 22), MUTED, off=1, anchor="rm")

    # Left technical panel (1040 x 770)
    lx, ly, lw, lh = 44, 122, 1040, 770
    if left_panel_im is not None:
        if left_panel_im.size != (lw, lh):
            left_panel_im = left_panel_im.resize((lw, lh), Image.LANCZOS)
        canvas.paste(left_panel_im, (lx, ly))
        d.rounded_rectangle([lx, ly, lx + lw, ly + lh], radius=14, outline=BORDER_DIM, width=3)

    # Right live gameplay B-roll panel (752 x 564) + info card below it
    rx, ry, rw, rh = 1120, 122, 756, 568
    if broll_im is not None:
        d.rectangle([rx - 3, ry - 3, rx + rw + 3, ry + rh + 3], outline=GOLD, width=3)
        canvas.paste(scale_crisp(broll_im, rw, rh), (rx, ry))
        # Live indicator tag
        draw_rounded_box(d, [rx + 16, ry + 16, rx + 266, ry + 54], fill=(12, 18, 32), outline=GREEN, width=2, radius=8)
        d.ellipse([rx + 30, ry + 28, rx + 44, ry + 42], fill=GREEN)
        draw_shadow_text(d, (rx + 56, ry + 35), "LIVE PS1 CAPTURE", font("arialbd.ttf", 19), WHITE, off=1, anchor="lm")

    # Right-bottom contextual callout card (756 x 180)
    by = ry + rh + 22
    bh = 180
    draw_rounded_box(d, [rx, by, rx + rw, by + bh], fill=BG_PANEL, outline=BORDER_DIM, width=2, radius=14)
    if broll_label:
        lbl_lines = broll_label.split("\n")
        draw_shadow_text(d, (rx + 28, by + 34), lbl_lines[0], font("impact.ttf", 34), GOLD, off=2, anchor="lm")
        yy = by + 76
        for ln in lbl_lines[1:]:
            draw_shadow_text(d, (rx + 28, yy), ln, font("arialbd.ttf", 24), SILVER, off=1, anchor="lm")
            yy += 34

    return draw_subtitles(canvas, subtitle)


def render_code_panel(filename, title, lines, highlight_rows=()):
    """Render a crisp 1040x770 syntax-highlighted C / MIPS code card."""
    W_P, H_P = 1040, 770
    im = Image.new("RGB", (W_P, H_P), BG_CODE)
    d = ImageDraw.Draw(im)

    # Window title bar
    d.rectangle([0, 0, W_P, 62], fill=(22, 32, 54))
    d.rectangle([0, 60, W_P, 63], fill=(48, 72, 118))
    # Traffic-light dots + filename
    for i, col in enumerate(((240, 92, 88), (246, 194, 68), (74, 212, 128))):
        d.ellipse([22 + i * 26, 22, 38 + i * 26, 38], fill=col)
    draw_shadow_text(d, (116, 31), filename, font("consolab.ttf", 21), CYAN, off=1, anchor="lm")
    draw_shadow_text(d, (W_P - 24, 31), title, font("arialbd.ttf", 20), GOLD, off=1, anchor="rm")

    # Auto-size code font so the longest line strictly fits inside W_P - 88!
    max_len = max((len(ln) for ln in lines), default=60)
    code_sz = 22
    while code_sz > 15:
        if d.textlength("M" * max_len, font=font("consola.ttf", code_sz)) <= (W_P - 88):
            break
        code_sz -= 1
    f_code = font("consola.ttf", code_sz)
    f_code_b = font("consolab.ttf", code_sz)
    f_num = font("consola.ttf", max(14, code_sz - 3))
    y = 84
    row_h = min(33, max(24, (H_P - 104) // max(1, len(lines))))

    KW = {"static", "void", "int", "u8", "u16", "u32", "const", "volatile", "if", "while", "for", "return",
          "lui", "ori", "addiu", "sw", "lw", "srl", "beqz", "bne", "bnez", "jalr", "jr", "la", "move", "nop"}

    for idx, raw in enumerate(lines):
        if idx in highlight_rows:
            d.rectangle([0, y - 4, W_P, y + row_h - 4], fill=(30, 52, 86))
            d.rectangle([0, y - 4, 6, y + row_h - 4], fill=GOLD)

        d.text((18, y + 2), f"{idx + 1:2d}", font=f_num, fill=(84, 100, 132))
        x = 64

        # Simple clean syntax colorizer
        s = raw
        comment = ""
        for mark in ("/*", "//", "#"):
            p = s.find(mark)
            if p >= 0 and not (mark == "#" and s.lstrip().startswith("#define")):
                comment = s[p:]
                s = s[:p]
                break

        if s.lstrip().startswith("#define"):
            draw_shadow_text(d, (x, y), s, f_code_b, PURPLE, off=0)
            x += d.textlength(s, font=f_code_b)
        else:
            # Tokenize by spaces/punctuation lightly
            tok = ""
            for ch in s + " ":
                if ch.isalnum() or ch in "_$":
                    tok += ch
                else:
                    if tok:
                        if tok in KW:
                            col, f = CYAN, f_code_b
                        elif tok.startswith("0x") or tok.isdigit():
                            col, f = AMBER, f_code_b
                        elif tok.startswith("$"):
                            col, f = GREEN, f_code_b
                        elif tok.isupper() and len(tok) >= 3:
                            col, f = GOLD, f_code_b
                        else:
                            col, f = WHITE, f_code
                        d.text((x, y), tok, font=f, fill=col)
                        x += d.textlength(tok, font=f)
                        tok = ""
                    if ch != " " or x > 64:
                        d.text((x, y), ch, font=f_code, fill=SILVER)
                        x += d.textlength(ch, font=f_code)
        if comment:
            d.text((x, y), comment, font=f_code, fill=(116, 178, 134))
        y += row_h
        if y > H_P - 24:
            break
    return im


def render_diagram_tose_problem():
    """Chapter 1: Why PS1 Chrono Trigger Was So Slow (TOSE Overlay Swap Cycle)."""
    W_P, H_P = 1040, 770
    im = Image.new("RGB", (W_P, H_P), BG_PANEL)
    d = ImageDraw.Draw(im)

    draw_fit_text(d, (46, 40), "Why every pause menu took 11 seconds on PS1", "segoeuib.ttf", 32, W_P - 92, GOLD, off=1, anchor="lm")

    steps = [
        ("1. Press Triangle in town", "The active town overlay (KOK.BIN, 346 KB) is unloaded and flushed from RAM.", RED),
        ("2. Seek + read MENU.BIN", "The 2x CD-ROM seeks across the disc and reads 649 KB of MENU.BIN (~3.2s).", AMBER),
        ("3. Slow LZ16 decompression", "Three compressed blobs unpack byte-by-byte and rebuild VRAM (~2.2s).", AMBER),
        ("4. Press Circle to close", "MENU.BIN is discarded, the drive seeks back, and KOK.BIN reloads from scratch.", RED),
        ("5. Rebuild town & sprites", "Town tiles, sprites, and VRAM regenerate from zero (~5.7s black screen).", RED),
    ]
    y = 86
    for title, desc, col in steps:
        draw_rounded_box(d, [46, y, W_P - 46, y + 96], fill=(22, 30, 48), outline=col, width=2, radius=10)
        draw_fit_text(d, (72, y + 28), title, "segoeuib.ttf", 24, W_P - 144, col, off=1, anchor="lm")
        draw_fit_text(d, (72, y + 66), desc, "segoeui.ttf", 21, W_P - 144, SILVER, off=0, anchor="lm")
        if y < 520:
            cx = W_P // 2
            d.line([(cx, y + 96), (cx, y + 112)], fill=GOLD, width=3)
            d.polygon([(cx - 8, y + 110), (cx + 8, y + 110), (cx, y + 120)], fill=GOLD)
        y += 122

    draw_rounded_box(d, [46, 698, W_P - 46, 748], fill=RED_BG, outline=RED, width=2, radius=10)
    draw_fit_text(d, (W_P // 2, 723), "Result: 5.40s open + 5.73s close = 11.13s of black screens per visit", "segoeuib.ttf", 24, W_P - 130, WHITE, off=1, anchor="mm")
    return im


def render_diagram_disc_layout():
    """Chapter 2: Disc Relayout, Contiguous Battle Band & Tail-Split DEFLATE (zero-overflow fit)."""
    W_P, H_P = 1040, 770
    im = Image.new("RGB", (W_P, H_P), BG_PANEL)
    d = ImageDraw.Draw(im)

    draw_fit_text(d, (46, 38), "Disc relayout, interleaved maps & tail-split DEFLATE", "segoeuib.ttf", 31, W_P - 92, GOLD, off=1, anchor="lm")

    # Original disc bar (total width = 948px: x=46..994)
    draw_fit_text(d, (46, 90), "Original disc: long head seeks between SLUS, overlays, ROM, SUBMAP and MONSTER", "segoeuib.ttf", 20, W_P - 92, RED, off=0, anchor="lm")
    segs_orig = [
        ("SLUS", 76, (108, 76, 148)),
        ("UNUSED DUPS", 142, (132, 48, 52)),
        ("OVERLAYS", 174, (148, 86, 48)),
        ("ROM + SND", 160, (78, 102, 142)),
        ("SUBMAP (496)", 198, (158, 66, 60)),
        ("MONSTER (496)", 198, (158, 112, 42)),
    ]
    x = 46
    for lbl, w, col in segs_orig:
        d.rectangle([x, 114, x + w - 4, 174], fill=col, outline=(180, 195, 220), width=1)
        draw_fit_text(d, (x + (w - 4) // 2, 144), lbl, "segoeuib.ttf", 16, w - 16, WHITE, off=1, anchor="mm")
        x += w
    d.arc([240, 168, 860, 218], 0, 180, fill=RED, width=3)
    draw_fit_text(d, (550, 228), "496 long head seeks across 22,320 sectors", "segoeuib.ttf", 19, 640, RED, off=0, anchor="mm")

    # Patched disc bar with Contiguous Battle Band (total width = 948px: x=46..994)
    draw_fit_text(d, (46, 278), "Fast Load v1.0: contiguous battle band (BTL -> KOK -> BGM -> MAPS = zero seeks)", "segoeuib.ttf", 20, W_P - 92, GREEN, off=0, anchor="lm")
    segs_new = [
        ("SLUS + NMENU + SDZ", 200, (38, 138, 96)),
        ("KAZ / MENU / ROM.DZ", 196, (44, 96, 156)),
        ("BTL + KOK + BGM.DZ", 196, (30, 146, 162)),
        ("PACKED [S+M] x496", 252, (176, 132, 34)),
        ("EVICTED", 104, (62, 70, 88)),
    ]
    x = 46
    for lbl, w, col in segs_new:
        d.rectangle([x, 302, x + w - 4, 362], fill=col, outline=(200, 214, 236), width=1)
        draw_fit_text(d, (x + (w - 4) // 2, 332), lbl, "segoeuib.ttf", 15, w - 16, WHITE, off=1, anchor="mm")
        x += w
    draw_fit_text(d, (W_P // 2, 384), "LBA 5199..5617: Battle, field, music and maps sit strictly back-to-back", "segoeui.ttf", 19, W_P - 100, CYAN, off=0, anchor="mm")

    # Bottom compression savings table (generous column widths, 100% fit-clamped)
    draw_fit_text(d, (46, 434), "Tail-split in-place compression (/SDZ.DZ + archives)", "segoeuib.ttf", 24, W_P - 92, GOLD, off=1, anchor="lm")
    rows = [
        ("/GAME2/WARP.BIN (Time Gate)", "95 sect", "7 sect", "-93.3%"),
        ("/GAME2/MC_READ & MC_WRITE", "126 sect", "46 sect", "-63.5%"),
        ("/DATA/SUBMAP + MONSTER", "22,320 sect", "10,380 sect", "-53.5%"),
        ("/ROM.BIN -> /ROM.DZ", "2,048 sect", "1,519 sect", "-25.8%"),
        ("/GAME1/KOK + KAZ + BTL + MENU", "1,120 sect", "777 sect", "-30.6%"),
    ]
    y = 468
    for name, before, after, pct in rows:
        draw_rounded_box(d, [46, y, W_P - 46, y + 48], fill=(22, 30, 48), outline=BORDER_DIM, width=1, radius=8)
        draw_fit_text(d, (64, y + 24), name, "consolab.ttf", 20, 420, WHITE, off=0, anchor="lm")
        draw_fit_text(d, (635, y + 24), before, "consola.ttf", 19, 130, MUTED, off=0, anchor="rm")
        draw_fit_text(d, (664, y + 24), "->", "consolab.ttf", 19, 36, CYAN, off=0, anchor="mm")
        draw_fit_text(d, (694, y + 24), after, "consolab.ttf", 19, 145, GOLD, off=0, anchor="lm")
        draw_fit_text(d, (W_P - 64, y + 24), pct, "segoeuib.ttf", 22, 110, GREEN, off=0, anchor="rm")
        y += 56
    return im


def render_diagram_memory_map():
    """Chapter 3: 2 MB PS1 RAM + 1 MB VRAM Map for Resident 0.00s NMENU (zero-overflow fit)."""
    W_P, H_P = 1040, 770
    im = Image.new("RGB", (W_P, H_P), BG_PANEL)
    d = ImageDraw.Draw(im)

    draw_fit_text(d, (40, 38), "2 MB PS1 main RAM & 1 MB VRAM map (resident 0.00s NMENU)", "segoeuib.ttf", 30, W_P - 80, GOLD, off=1, anchor="lm")

    # Left Column: 2 MB Main RAM Map (x=40..498, width=458)
    draw_fit_text(d, (40, 84), "MAIN RAM  (0x80000000 - 0x801FFFFF)", "segoeuib.ttf", 21, 458, CYAN, off=0, anchor="lm")
    ram_blocks = [
        ("0x8001E000 - 0x80032DFF", "SNES WRAM + save state + dslots", 60, (48, 60, 88)),
        ("0x80032E00 - 0x800343DF", "5.5 KB 4bpp LUT + load log", 48, (36, 98, 128)),
        ("0x80034500 - 0x80062CFF", "SLUS_013.63 + self-wiping boot cards", 60, (56, 72, 108)),
        ("0x80099F30 - 0x8009E188", "16.8 KB hook blob (432 B free)", 60, (152, 110, 26)),
        ("0x8009FC30 - 0x801DFFFF", "Active game overlay (KOK / KAZ / BTL)", 114, (44, 56, 82)),
        ("0x801E4000 - 0x801EF7FF", "Resident NMENU (46 KB LZSS packed)", 76, (28, 134, 82)),
        ("0x801F0000 - 0x801F3FFF", "Live SPU BGM sequence (untouched)", 64, (144, 48, 72)),
        ("0x801EF800 / F4000 / F5800", "8 KB split stash (zero BGM touch)", 56, (96, 58, 146)),
        ("0x801F9800 - 0x801FFFFF", "RES_PACK (10 KB) + stack", 54, (38, 88, 118)),
    ]
    y = 108
    for addr, label, h, col in ram_blocks:
        draw_rounded_box(d, [40, y, 498, y + h - 5], fill=col, outline=(190, 204, 228), width=1, radius=8)
        draw_fit_text(d, (54, y + (h - 5) // 2 - 11), addr, "consolab.ttf", 15, 430, GOLD if col[1] < 120 else WHITE, off=0, anchor="lm")
        draw_fit_text(d, (54, y + (h - 5) // 2 + 11), label, "segoeuib.ttf", 17, 430, WHITE, off=0, anchor="lm")
        y += h

    # Right Column: 1 MB VRAM Map (x=532..1000, width=468)
    draw_fit_text(d, (532, 84), "1 MB PS1 VRAM  (1024 x 512)", "segoeuib.ttf", 21, 468, CYAN, off=0, anchor="lm")
    vx, vy, vw, vh = 532, 108, 468, 286
    d.rectangle([vx, vy, vx + vw, vy + vh], fill=(22, 30, 48), outline=(180, 196, 224), width=2)
    d.rectangle([vx + 4, vy + 4, vx + 146, vy + 140], fill=(42, 74, 124), outline=CYAN, width=1)
    draw_fit_text(d, (vx + 75, vy + 60), "FB 0", "segoeuib.ttf", 18, 128, WHITE, off=0, anchor="mm")
    draw_fit_text(d, (vx + 75, vy + 84), "(0, 0)", "consola.ttf", 16, 128, SILVER, off=0, anchor="mm")
    d.rectangle([vx + 4, vy + 144, vx + 146, vy + 282], fill=(34, 60, 104), outline=CYAN, width=1)
    draw_fit_text(d, (vx + 75, vy + 201), "FB 1", "segoeuib.ttf", 18, 128, WHITE, off=0, anchor="mm")
    draw_fit_text(d, (vx + 75, vy + 225), "(0, 256)", "consola.ttf", 16, 128, SILVER, off=0, anchor="mm")

    d.rectangle([vx + 150, vy + 4, vx + 464, vy + 210], fill=(36, 48, 74), outline=BORDER_DIM, width=1)
    draw_fit_text(d, (vx + 307, vy + 84), "Live town & world map", "segoeuib.ttf", 20, 290, SILVER, off=0, anchor="mm")
    draw_fit_text(d, (vx + 307, vy + 112), "textures, sprites & CLUTs", "segoeuib.ttf", 18, 290, SILVER, off=0, anchor="mm")
    draw_fit_text(d, (vx + 307, vy + 138), "(never overwritten)", "segoeui.ttf", 17, 290, MUTED, off=0, anchor="mm")

    d.rectangle([vx + 382, vy + 214, vx + 464, vy + 282], fill=(28, 134, 82), outline=GOLD, width=2)
    draw_fit_text(d, (vx + 423, vy + 238), "NMENU", "segoeuib.ttf", 14, 72, WHITE, off=0, anchor="mm")
    draw_fit_text(d, (vx + 423, vy + 258), "8 KB", "consolab.ttf", 14, 72, GOLD, off=0, anchor="mm")

    d.rectangle([vx + 150, vy + 214, vx + 378, vy + 282], fill=(118, 82, 24), outline=GOLD, width=1)
    draw_fit_text(d, (vx + 264, vy + 238), "VRAM KOK + VBCACHE", "segoeuib.ttf", 16, 212, WHITE, off=0, anchor="mm")
    draw_fit_text(d, (vx + 264, vy + 260), "(FNV-1a verified)", "segoeui.ttf", 15, 212, GOLD, off=0, anchor="mm")

    # Flow box below VRAM (x=532..1000)
    draw_rounded_box(d, [532, 418, 1000, 742], fill=(20, 28, 46), outline=GREEN, width=2, radius=12)
    draw_fit_text(d, (556, 452), "How 0.00s open & close works", "segoeuib.ttf", 24, 420, GREEN, off=0, anchor="lm")
    bullets = [
        "1. Intercept Triangle before fade-out",
        "2. Stash 8 KB VRAM -> unused VRAM / RAM",
        "3. LZSS-unpack font, portraits & 16 CLUTs",
        "4. Run Equip, Item, Tech, Status & Config",
        "5. Trigger native SPU SFX @ 0x8003E80C",
        "6. On Circle: restore 8 KB VRAM verbatim",
        "   -> Back to live gameplay in 0 frames",
    ]
    yy = 494
    for b in bullets:
        draw_fit_text(d, (556, yy), b, "segoeui.ttf", 20, 424, GOLD if b.startswith("   ") else WHITE, off=0, anchor="lm")
        yy += 35
    return im


def render_diagram_data_extraction():
    """Chapter 3b: Authentic UI Data & Exact Stat Math (zero-overflow fit)."""
    W_P, H_P = 1040, 770
    im = Image.new("RGB", (W_P, H_P), BG_PANEL)
    d = ImageDraw.Draw(im)

    draw_fit_text(d, (42, 38), "Authentic UI extraction & exact stat formulas", "segoeuib.ttf", 31, W_P - 84, GOLD, off=1, anchor="lm")

    items = [
        ("7 Akira Toriyama portraits + CLUTs", "Extracted from /GAME1/MENU.BIN ($FF 0x60000) and LZSS-packed.", GOLD),
        ("8x8 font, icons, marble & slate tiles", "Extracted from /IMAI/8X8E.TIM, LIGHT4.TIM, TECH.TIM and MENU2.", CYAN),
        ("All 256 original item descriptions", "Decoded from MENU0's <e0> dictionary (0x800DF81C) + 0x93182.", GREEN),
        ("Exact stat & equipment math", "Cross-checked across 84 character records in 12 saves: 0 mismatches.", PURPLE),
    ]
    y = 86
    for title, desc, col in items:
        draw_rounded_box(d, [42, y, W_P - 42, y + 92], fill=(20, 28, 46), outline=col, width=2, radius=10)
        draw_fit_text(d, (68, y + 28), title, "segoeuib.ttf", 24, W_P - 136, col, off=0, anchor="lm")
        draw_fit_text(d, (68, y + 64), desc, "segoeui.ttf", 20, W_P - 136, SILVER, off=0, anchor="lm")
        y += 108

    draw_rounded_box(d, [42, 526, W_P - 42, 742], fill=BG_CODE, outline=GOLD, width=2, radius=10)
    draw_fit_text(d, (68, 560), "Exact Chrono Trigger stat math (nmenu/nmenu.c)", "segoeuib.ttf", 23, W_P - 136, GOLD, off=0, anchor="lm")
    eqs = [
        ("Marle / Lucca ATK :", "((HIT + weapon_atk) * 2) / 3"),
        ("Ayla Fist ATK     :", "(PWR * 7 + (LV * LV * 4) / 43) / 4"),
        ("All Other ATK     :", "(PWR * 12 + weapon_atk * 5) / 9"),
        ("Equip / Acc Bonus :", "aux6[3] table + acc[2] == 0x40  ->  84 / 84 exact"),
    ]
    yy = 604
    for lhs, rhs in eqs:
        draw_fit_text(d, (68, yy), lhs, "consolab.ttf", 20, 235, CYAN, off=0, anchor="lm")
        draw_fit_text(d, (314, yy), rhs, "consola.ttf", 20, W_P - 380, WHITE, off=0, anchor="lm")
        yy += 33
    return im


def render_diagram_qa_bootcards():
    """Chapter 5b: Additional Real-Hardware Fixes & Self-Wiping Boot Cards (zero-overflow fit)."""
    W_P, H_P = 1040, 770
    im = Image.new("RGB", (W_P, H_P), BG_PANEL)
    d = ImageDraw.Draw(im)

    draw_fit_text(d, (42, 38), "More edge cases fixed & self-wiping boot cards", "segoeuib.ttf", 31, W_P - 84, GOLD, off=1, anchor="lm")

    bugs = [
        ("1. BGM silenced on menu open",
         "Early NMENU's 16 KB stash overlapped live SPU SEQ at 0x801F0000.\nFix: packed atlas into 8 KB + LZSS graphics -> zero bytes touched.",
         RED),
        ("2. VRAM cache collision on menu exit",
         "vcache_save_begin overwrote SLUS's {384,256,128,256} VRAM stash.\nFix: guard on *(gp+0x144) != 1 before saving KOK.BIN in VRAM.",
         AMBER),
        ("3. SNES LZ tail-block loop",
         "Compressed blocks ending with <8 literals looped in fast_snes_lz.\nFix: require bits_left == 8 before checking the block terminator.",
         CYAN),
        ("4. Bare-metal self-wiping boot cards",
         "Boot cards live inside SLUS's zero BSS gap (0 extra disc sectors),\nrun with zero BIOS calls, and wipe themselves clean before gameplay.",
         GREEN),
    ]
    y = 84
    for title, desc, col in bugs:
        draw_rounded_box(d, [42, y, W_P - 42, y + 150], fill=(20, 28, 46), outline=col, width=2, radius=10)
        draw_fit_text(d, (66, y + 32), title, "segoeuib.ttf", 24, W_P - 132, col, off=0, anchor="lm")
        yy = y + 72
        for ln in desc.split("\n"):
            draw_fit_text(d, (66, yy), ln, "segoeui.ttf", 20, W_P - 132, SILVER, off=0, anchor="lm")
            yy += 34
        y += 166
    return im


def compose_teaser_cota(game_im, phase_idx, flash_alpha=0.0):
    """Post-credits teaser for X-Men: Children of the Atom (PS1) with updated features."""
    canvas = blur_backdrop(game_im, brightness=0.34)
    d = ImageDraw.Draw(canvas)

    gw, gh = 1140, 810
    gx = (W - gw) // 2
    gy = 48
    d.rectangle([gx - 6, gy - 6, gx + gw + 6, gy + gh + 6], outline=(255, 214, 0), width=4)
    d.rectangle([gx - 11, gy - 11, gx + gw + 11, gy + gh + 11], outline=(56, 168, 255), width=2)
    canvas.paste(scale_crisp(game_im, gw, gh), (gx, gy))

    # Clean "COMING NEXT" pill (no studio banner!)
    pill = "COMING NEXT"
    fp = font("segoeuib.ttf", 28)
    bb = d.textbbox((0, 0), pill, font=fp)
    pw = bb[2] - bb[0] + 64
    x0 = (W - pw) // 2
    draw_rounded_box(d, [x0, 14, x0 + pw, 66], fill=(16, 24, 46), outline=(255, 214, 0), width=2, radius=14)
    draw_shadow_text(d, (W // 2, 40), pill, fp, (255, 214, 0), off=2, anchor="mm")

    # Bottom caption bar
    bar = Image.new("RGBA", (W, 198), (8, 12, 22, 218))
    canvas.paste(bar, (0, H - 198), bar)
    d = ImageDraw.Draw(canvas)
    if phase_idx == 0:
        draw_fit_text(d, (W // 2, 932), "X-MEN: CHILDREN OF THE ATOM  (PS1)", "segoeuib.ttf", 54, W - 120, (255, 214, 0), off=3, anchor="mm")
        draw_fit_text(d, (W // 2, 1004), "+3,734 Cut Arcade Frames Restored (92.7% CPS2)   •   Stock 2 MB RAM", "segoeuib.ttf", 28, W - 120, CYAN, off=2, anchor="mm")
    else:
        draw_fit_text(d, (W // 2, 932), "60 FPS ENGINE   •   FAST BOOT   •   VISIBLE HIDDEN BOSSES", "segoeuib.ttf", 48, W - 120, (255, 214, 0), off=3, anchor="mm")
        draw_fit_text(d, (W // 2, 1004), "Playable Akuma, Juggernaut & Magneto   •   29 Achievements   •   EX Options", "segoeuib.ttf", 28, W - 120, WHITE, off=2, anchor="mm")

    if flash_alpha > 0.01:
        arr = np.asarray(canvas, dtype=np.float32)
        arr = arr * (1.0 - flash_alpha) + 255.0 * flash_alpha
        canvas = Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGB")
    return canvas


# ------------------------------------------------------------------ V2: 3-Way Showdowns & Making-Of Style Diagrams

def compose_3way_clock(orig_im, mb2_im, mb8_im, headline, subline,
                       st_orig, st_2mb, st_8mb, bottom_summary=None):
    """3-way side-by-side comparison (Original PS1 vs Fast Load 2 MB vs Fast Load 8 MB)
    with LIVE synced stopwatch clocks beneath all three panels."""
    canvas = get_grad_bg()
    d = ImageDraw.Draw(canvas)

    draw_fit_text(d, (W // 2, 46), headline, "segoeuib.ttf", 48, W - 96, GOLD, off=3, anchor="mm")
    if subline:
        draw_fit_text(d, (W // 2, 102), subline, "segoeui.ttf", 25, W - 110, SILVER, off=1, anchor="mm")

    pw, ph = 594, 446
    gap = 28
    x0 = (W - (pw * 3 + gap * 2)) // 2
    xs = [x0, x0 + pw + gap, x0 + (pw + gap) * 2]
    py = 148

    headers = [
        ("ORIGINAL PS1 (1999)", "Stock 2 MB  •  2x CD-ROM", (44, 24, 28), RED, SILVER),
        ("FAST LOAD v1.0 (2 MB)", "Stock 2 MB  •  Real Hardware", (18, 46, 34), GREEN, GREEN),
        ("FAST LOAD v1.0 (8 MB)", "Auto-Detected 8 MB RAM", (16, 40, 60), CYAN, CYAN),
    ]
    ims = [orig_im, mb2_im, mb8_im]
    sts = [st_orig, st_2mb, st_8mb]

    vy = py + 76
    cy = vy + ph + 20
    ch = 152

    for k in range(3):
        lx = xs[k]
        h1, h2, hbg, hbd, hcol = headers[k]
        draw_rounded_box(d, [lx, py, lx + pw, py + 68], fill=hbg, outline=hbd, width=2, radius=10)
        draw_fit_text(d, (lx + pw // 2, py + 23), h1, "segoeuib.ttf", 26, pw - 36, hcol, off=1, anchor="mm")
        draw_fit_text(d, (lx + pw // 2, py + 52), h2, "segoeui.ttf", 18, pw - 36, SILVER, off=0, anchor="mm")

        d.rectangle([lx - 3, vy - 3, lx + pw + 3, vy + ph + 3], outline=hbd, width=3)
        canvas.paste(scale_crisp(ims[k], pw, ph), (lx, vy))

        st = sts[k]
        mode = st["mode"]
        f = st["frames"]
        sec = f / 60.0
        tag = st.get("tag", "")
        if mode == "ready":
            bg, bd, tcol, pcol = (20, 28, 44), BORDER_DIM, SILVER, MUTED
            t_str = "0.00s  (  0f)"
            pill_txt = tag or "READY"
        elif mode == "running":
            bg, bd, tcol, pcol = RED_BG, RED, AMBER, RED
            t_str = f"{sec:5.2f}s  ({f:3d}f)"
            pill_txt = tag or "LOADING..."
        else:
            if k == 0:
                bg, bd, tcol, pcol = (44, 22, 26), RED, RED, AMBER
            elif k == 1:
                bg, bd, tcol, pcol = GREEN_BG, GREEN, GREEN, GOLD
            else:
                bg, bd, tcol, pcol = (14, 46, 66), CYAN, CYAN, GOLD
            t_str = f"{sec:5.2f}s  ({f:3d}f)"
            pill_txt = tag or "DONE"

        draw_rounded_box(d, [lx, cy, lx + pw, cy + ch], fill=bg, outline=bd, width=3, radius=14)
        d.ellipse([lx + 24, cy + 32, lx + 48, cy + 56], fill=pcol if mode != "ready" else MUTED)
        draw_fit_text(d, (lx + 64, cy + 44), t_str, "consolab.ttf", 42, pw - 88, tcol, off=2, anchor="lm")
        draw_fit_text(d, (lx + pw // 2, cy + 110), pill_txt, "segoeuib.ttf", 30, pw - 44, pcol, off=1, anchor="mm")

    if bottom_summary:
        draw_rounded_box(d, [44, cy + ch + 28, W - 44, H - 30], fill=(14, 20, 36), outline=BORDER_DIM, width=2, radius=12)
        draw_fit_text(d, (W // 2, (cy + ch + 28 + H - 30) // 2), bottom_summary, "segoeuib.ttf", 28, W - 140, WHITE, off=1, anchor="mm")
    return canvas


def compose_title_2mb_8mb(im_2mb, im_8mb):
    """Side-by-side Main Menu reveal: stock 2 MB (FAST LOAD 1.0) vs auto-detected 8 MB (8MB badge)."""
    canvas = get_grad_bg()
    d = ImageDraw.Draw(canvas)
    draw_fit_text(d, (W // 2, 52), "One Disc. Auto-Detects 2 MB & 8 MB Hardware.", "segoeuib.ttf", 50, W - 100, GOLD, off=3, anchor="mm")
    draw_fit_text(d, (W // 2, 110), "Zero configuration — probes expansion RAM safely at boot", "segoeui.ttf", 26, W - 120, SILVER, off=1, anchor="mm")

    pw, ph = 860, 645
    lx, rx = 64, W - 64 - pw
    py = 158

    draw_rounded_box(d, [lx, py, lx + pw, py + 54], fill=(18, 46, 34), outline=GREEN, width=2, radius=10)
    draw_fit_text(d, (lx + pw // 2, py + 27), "STOCK 2 MB  •  REAL PS1 HARDWARE", "segoeuib.ttf", 26, pw - 40, GREEN, off=1, anchor="mm")
    draw_rounded_box(d, [rx, py, rx + pw, py + 54], fill=(16, 40, 60), outline=CYAN, width=2, radius=10)
    draw_fit_text(d, (rx + pw // 2, py + 27), "8 MB MODE  (AUTO-DETECTED EXPANSION RAM)", "segoeuib.ttf", 26, pw - 40, CYAN, off=1, anchor="mm")

    vy = py + 62
    d.rectangle([lx - 3, vy - 3, lx + pw + 3, vy + ph + 3], outline=GREEN, width=3)
    d.rectangle([rx - 3, vy - 3, rx + pw + 3, vy + ph + 3], outline=CYAN, width=3)
    canvas.paste(scale_crisp(im_2mb, pw, ph), (lx, vy))
    canvas.paste(scale_crisp(im_8mb, pw, ph), (rx, vy))

    # Highlight callout ring around bottom-right 8MB badge
    d.rounded_rectangle([rx + pw - 165, vy + ph - 66, rx + pw - 18, vy + ph - 10], radius=8, outline=GOLD, width=4)

    draw_rounded_box(d, [64, vy + ph + 28, W - 64, H - 36], fill=(14, 20, 36), outline=BORDER_DIM, width=2, radius=12)
    draw_fit_text(d, (W // 2, (vy + ph + 28 + H - 36) // 2),
                  "2 MB: VRAM + battle-safe cache + 0.00s NMENU   •   8 MB: +6 MB full overlay & archive mega-cache",
                  "segoeuib.ttf", 26, W - 180, WHITE, off=1, anchor="mm")
    return canvas


def compose_tech_frame_v2(chapter_num, total_chapters, chapter_title, left_panel_im, broll_im, broll_label, subtitle, broll_badge="LIVE CAPTURE"):
    """Clean editorial Making-Of frame inspired by Making of the CAPCOM VS Tag Team Hacks on PS1."""
    canvas = get_grad_bg()
    d = ImageDraw.Draw(canvas)

    # Subtle top editorial header (no loud neon bar)
    eyebrow = f"CHAPTER {chapter_num:02d} / {total_chapters:02d}   •   {chapter_title}"
    draw_fit_text(d, (46, 46), eyebrow, "segoeuib.ttf", 26, 1340, GOLD, off=2, anchor="lm")
    draw_fit_text(d, (W - 46, 46), "CHRONO TRIGGER PS1  •  FAST LOAD v1.0", "segoeui.ttf", 20, 480, MUTED, off=0, anchor="rm")
    d.line([(46, 78), (W - 46, 78)], fill=(44, 58, 86), width=2)

    lx, ly, lw, lh = 44, 102, 1040, 770
    if left_panel_im is not None:
        if left_panel_im.size != (lw, lh):
            left_panel_im = left_panel_im.resize((lw, lh), Image.LANCZOS)
        canvas.paste(left_panel_im, (lx, ly))
        d.rounded_rectangle([lx, ly, lx + lw, ly + lh], radius=14, outline=(56, 74, 108), width=2)

    rx, ry, rw, rh = 1120, 102, 756, 568
    if broll_im is not None:
        d.rectangle([rx - 2, ry - 2, rx + rw + 2, ry + rh + 2], outline=(74, 96, 136), width=2)
        canvas.paste(scale_crisp(broll_im, rw, rh), (rx, ry))
        draw_rounded_box(d, [rx + 16, ry + 16, rx + 236, ry + 50], fill=(10, 14, 24), outline=GREEN, width=2, radius=8)
        d.ellipse([rx + 28, ry + 27, rx + 40, ry + 39], fill=GREEN)
        draw_fit_text(d, (rx + 50, ry + 33), broll_badge, "segoeuib.ttf", 17, 174, WHITE, off=0, anchor="lm")

    by = ry + rh + 22
    bh = 180
    draw_rounded_box(d, [rx, by, rx + rw, by + bh], fill=BG_PANEL, outline=(56, 74, 108), width=2, radius=14)
    if broll_label:
        lbl_lines = broll_label.split("\n")
        draw_fit_text(d, (rx + 28, by + 36), lbl_lines[0], "segoeuib.ttf", 28, rw - 56, GOLD, off=1, anchor="lm")
        yy = by + 82
        for ln in lbl_lines[1:]:
            draw_fit_text(d, (rx + 28, yy), ln, "segoeui.ttf", 22, rw - 56, SILVER, off=0, anchor="lm")
            yy += 36

    return draw_subtitles(canvas, subtitle)


def render_diagram_snes_vs_ps1_arch():
    """Chapter 1: 1995 SNES Cartridge vs 1999 TOSE PS1 Overlay Architecture (zero-overflow fit)."""
    W_P, H_P = 1040, 770
    im = Image.new("RGB", (W_P, H_P), BG_PANEL)
    d = ImageDraw.Draw(im)

    draw_fit_text(d, (36, 38), "1995 SNES cartridge vs. 1999 PS1 port", "segoeuib.ttf", 32, W_P - 72, GOLD, off=1, anchor="lm")

    # Left: 1995 SNES Cartridge (x=36..502, w=466)
    draw_rounded_box(d, [36, 76, 502, 464], fill=(18, 36, 32), outline=GREEN, width=2, radius=12)
    draw_fit_text(d, (269, 108), "1995 SNES CARTRIDGE", "segoeuib.ttf", 24, 430, GREEN, off=0, anchor="mm")
    snes_rows = [
        ("4 MB Mask ROM", "Mapped straight on the CPU bus (0 ms seek)", (26, 66, 50)),
        ("128 KB WRAM + 64 KB VRAM", "Instant DMA straight from ROM to PPU/APU", (26, 66, 50)),
        ("Zero overlays", "Town, battle & menu code always resident", (26, 66, 50)),
        ("Result: 0.00s transitions", "Instant menus, instant battle entry & exit", (20, 88, 58)),
    ]
    y = 140
    for t, s, c in snes_rows:
        draw_rounded_box(d, [54, y, 484, y + 68], fill=c, outline=GREEN, width=1, radius=8)
        draw_fit_text(d, (70, y + 22), t, "segoeuib.ttf", 19, 398, GOLD, off=0, anchor="lm")
        draw_fit_text(d, (70, y + 48), s, "segoeui.ttf", 17, 398, WHITE, off=0, anchor="lm")
        y += 78

    # Right: 1999 TOSE PS1 Port (x=538..1004, w=466)
    draw_rounded_box(d, [538, 76, 1004, 464], fill=(42, 20, 24), outline=RED, width=2, radius=12)
    draw_fit_text(d, (771, 108), "1999 PS1 PORT (TOSE)", "segoeuib.ttf", 24, 430, RED, off=0, anchor="mm")
    ps1_rows = [
        ("4 MB ROM -> 2x CD-ROM", "300 KB/s drive + 200-400 ms optical seeks", (76, 28, 34)),
        ("Only 2 MB Main RAM", "Cannot hold 4 MB ROM + PS1 engine together", (76, 28, 34)),
        ("1 shared overlay slot", "KOK, KAZ, BTL & MENU overwrite 0x800A0000", (76, 28, 34)),
        ("Software emulation loops", "SNES 4bpp tiles, MVN & LZ16 decoded on CPU", (96, 28, 34)),
    ]
    y = 140
    for t, s, c in ps1_rows:
        draw_rounded_box(d, [556, y, 986, y + 68], fill=c, outline=RED, width=1, radius=8)
        draw_fit_text(d, (572, y + 22), t, "segoeuib.ttf", 19, 398, AMBER, off=0, anchor="lm")
        draw_fit_text(d, (572, y + 48), s, "segoeui.ttf", 17, 398, WHITE, off=0, anchor="lm")
        y += 78

    # Bottom: Overlay Thrash Diagram
    draw_rounded_box(d, [36, 488, 1004, 742], fill=(16, 22, 38), outline=AMBER, width=2, radius=12)
    draw_fit_text(d, (W_P // 2, 520), "One shared 0x800A0000 overlay slot inside 2 MB RAM", "segoeuib.ttf", 24, W_P - 110, AMBER, off=0, anchor="mm")

    boxes = [
        ("KOK.BIN", "Town / Dungeon", "346 KB", 64, (48, 80, 134)),
        ("MENU.BIN", "Pause Menu", "649 KB", 308, (148, 48, 54)),
        ("BTL.BIN", "Battle Engine", "575 KB", 552, (152, 88, 34)),
        ("KAZ.BIN", "World Map", "715 KB", 796, (86, 56, 136)),
    ]
    for l1, l2, l3, bx, col in boxes:
        draw_rounded_box(d, [bx, 554, bx + 184, 660], fill=col, outline=(210, 220, 238), width=1, radius=10)
        draw_fit_text(d, (bx + 92, 582), l1, "segoeuib.ttf", 20, 164, WHITE, off=0, anchor="mm")
        draw_fit_text(d, (bx + 92, 610), l2, "segoeui.ttf", 17, 164, SILVER, off=0, anchor="mm")
        draw_fit_text(d, (bx + 92, 638), l3, "consolab.ttf", 17, 164, GOLD, off=0, anchor="mm")

    draw_fit_text(d, (W_P // 2, 704), "Every pause or battle tears down the live overlay -> full CD seek + LZ16 unpack + reload", "segoeuib.ttf", 20, W_P - 110, RED, off=0, anchor="mm")
    return im


def render_diagram_disc_layout_v2():
    """Chapter 2: Disc Relayout with Contiguous Battle Band + Tail-Split DEFLATE."""
    return render_diagram_disc_layout()


def render_diagram_2mb_vs_8mb():
    """Chapter 4: Stock 2 MB (vcache + vbcache) vs Auto-Detected 8 MB Mega-Cache (zero-overflow fit)."""
    W_P, H_P = 1040, 770
    im = Image.new("RGB", (W_P, H_P), BG_PANEL)
    d = ImageDraw.Draw(im)

    draw_fit_text(d, (36, 38), "Two hardware tiers on one disc: stock 2 MB vs. auto 8 MB", "segoeuib.ttf", 31, W_P - 72, GOLD, off=1, anchor="lm")

    # Left: Stock 2 MB Architecture (x=36..504, w=468)
    draw_rounded_box(d, [36, 76, 504, 742], fill=(16, 32, 28), outline=GREEN, width=2, radius=12)
    draw_fit_text(d, (270, 108), "STOCK 2 MB MODE", "segoeuib.ttf", 25, 430, GREEN, off=0, anchor="mm")
    draw_fit_text(d, (270, 138), "Real PS1 Hardware  •  2 MB Emulators", "segoeui.ttf", 18, 430, SILVER, off=0, anchor="mm")

    mb2_blocks = [
        ("104.75-sector VRAM cache (vpool)",
         "Caches KOK.DZ across world maps & menus.\nAudited for 0 overlap across all 496 maps.",
         (26, 70, 52)),
        ("24-sector battle-safe VRAM (vbcache)",
         "Survives BTL.BIN untouched: keeps room SUBMAP\n+ 3 BGM tracks in VRAM -> 1.48s battle exit.",
         (30, 88, 66)),
        ("76 KB RAM ring + m+1 prefetcher",
         "dcache @ 0x801BC000 + dslots @ 0x80031800\nstreams the next room while you walk.",
         (26, 70, 52)),
        ("46 KB resident NMENU + 12 dead slots",
         "Pure VRAM-to-VRAM stash (zero BGM touched).\n3 KB of hooks packed into dead SLUS code.",
         (26, 70, 52)),
    ]
    y = 168
    for t, s, c in mb2_blocks:
        draw_rounded_box(d, [54, y, 486, y + 126], fill=c, outline=GREEN, width=1, radius=10)
        draw_fit_text(d, (70, y + 28), t, "segoeuib.ttf", 19, 400, GOLD, off=0, anchor="lm")
        yy = y + 64
        for ln in s.split("\n"):
            draw_fit_text(d, (70, yy), ln, "segoeui.ttf", 17, 400, WHITE, off=0, anchor="lm")
            yy += 28
        y += 140

    # Right: Auto-Detected 8 MB Architecture (x=536..1004, w=468)
    draw_rounded_box(d, [536, 76, 1004, 742], fill=(16, 28, 46), outline=CYAN, width=2, radius=12)
    draw_fit_text(d, (770, 108), "AUTO 8 MB MEGA-CACHE", "segoeuib.ttf", 25, 430, CYAN, off=0, anchor="mm")
    draw_fit_text(d, (770, 138), "8 MB Expansion RAM  (8MB Title Badge)", "segoeui.ttf", 18, 430, SILVER, off=0, anchor="mm")

    mb8_blocks = [
        ("Safe hardware-proof 8 MB probe",
         "Mirror check + BIOS read flushes the R3000A\n4-word write buffer so real 2 MB never false-hits.",
         (22, 56, 84)),
        ("RAM8.BIN @ 0x80200000 (6 MB pool)",
         "Decompressed KOK, KAZ, BTL and MENU stay\nresident in expansion RAM after first load.",
         (24, 70, 104)),
        ("0.65s warm battle start (9.8x faster)",
         "Battle #2+ copies BTL & BGM straight from\n8 MB RAM: 2-frame overlay copy, 0.57s exit.",
         (24, 84, 118)),
        ("Smart idle dungeon prefetcher",
         "Background-loads nearby SUBMAP, MONSTER,\nROM and BGM chunks into 6 MB RAM during play.",
         (22, 56, 84)),
    ]
    y = 168
    for t, s, c in mb8_blocks:
        draw_rounded_box(d, [554, y, 986, y + 126], fill=c, outline=CYAN, width=1, radius=10)
        draw_fit_text(d, (570, y + 28), t, "segoeuib.ttf", 19, 400, GOLD, off=0, anchor="lm")
        yy = y + 64
        for ln in s.split("\n"):
            draw_fit_text(d, (570, yy), ln, "segoeui.ttf", 17, 400, WHITE, off=0, anchor="lm")
            yy += 28
        y += 140
    return im


def render_diagram_qa_warstories():
    """Chapter 5: Real-Hardware QA Bugs Found & Fixed (zero-overflow fit)."""
    W_P, H_P = 1040, 770
    im = Image.new("RGB", (W_P, H_P), BG_PANEL)
    d = ImageDraw.Draw(im)

    draw_fit_text(d, (38, 38), "Bugs caught on real hardware & how I fixed them", "segoeuib.ttf", 31, W_P - 76, GOLD, off=1, anchor="lm")

    bugs = [
        ("1. Mt. Denadoro grey squares after closing NMENU",
         "NMENU placed FB1 at y=240, painting marble over live CLUTs at y=240..255.\nFix: aligned FB1 to y=256 with 224p clipping -> 0 CLUT pixels touched.",
         RED),
        ("2. Dialog box bottom-left corner speckles",
         "vpool[11] overlapped Chrono Trigger's 4-line dialog canvas (384,256,64,64).\nFix: live sensitivity probe mapped the exact canvas + 496-map VRAM sweep.",
         AMBER),
        ("3. RAM cache metadata vs. inflate buffer overlap",
         "dslots (0x80033200) overlapped InflateSm, silently wiping cached entries.\nFix: moved dslots and vbcache metadata to verified-zero 0x80031800.",
         CYAN),
        ("4. Lavos Song 63 & automated regression suite",
         "Lavos Song 63 writes 0x801EC000 -> NMENU self-heals via FNV-1a signature.\nAutomated suite passes: 496 maps, 87 BGM tracks, 2 MB & 8 MB (0 failures).",
         GREEN),
    ]
    y = 84
    for title, desc, col in bugs:
        draw_rounded_box(d, [38, y, W_P - 38, y + 150], fill=(20, 28, 46), outline=col, width=2, radius=10)
        draw_fit_text(d, (64, y + 32), title, "segoeuib.ttf", 24, W_P - 128, col, off=0, anchor="lm")
        yy = y + 72
        for ln in desc.split("\n"):
            draw_fit_text(d, (64, yy), ln, "segoeui.ttf", 20, W_P - 128, SILVER, off=0, anchor="lm")
            yy += 34
        y += 166
    return im


def render_benchmark_chart_3way(metrics):
    """Chapter 6: Clean 3-Way Verified Benchmark Chart (Original PS1 vs 2 MB vs 8 MB)."""
    W_P, H_P = 1040, 770
    im = Image.new("RGB", (W_P, H_P), BG_PANEL)
    d = ImageDraw.Draw(im)

    draw_fit_text(d, (38, 38), "Verified load times: Original PS1 vs. 2 MB vs. 8 MB", "segoeuib.ttf", 31, W_P - 76, GOLD, off=1, anchor="lm")

    # Legend
    d.rectangle([38, 76, 62, 94], fill=(196, 66, 66))
    draw_fit_text(d, (72, 85), "Original PS1", "segoeui.ttf", 20, 150, SILVER, off=0, anchor="lm")
    d.rectangle([240, 76, 264, 94], fill=GREEN)
    draw_fit_text(d, (274, 85), "Fast Load 2 MB", "segoeui.ttf", 20, 180, GREEN, off=0, anchor="lm")
    d.rectangle([476, 76, 500, 94], fill=CYAN)
    draw_fit_text(d, (510, 85), "Fast Load 8 MB", "segoeui.ttf", 20, 180, CYAN, off=0, anchor="lm")

    max_s = max(m[1] for m in metrics) * 1.05
    bx0 = 264
    bw_max = 490
    y = 114
    row_step = 94
    for label, orig_s, mb2_s, mb8_s, badge in metrics:
        draw_fit_text(d, (38, y + 36), label, "segoeuib.ttf", 21, 214, WHITE, off=0, anchor="lm")

        for idx, (val, col, tcol) in enumerate(((orig_s, (196, 66, 66), AMBER), (mb2_s, GREEN, GREEN), (mb8_s, CYAN, CYAN))):
            by = y + 4 + idx * 26
            w = max(10, int(bw_max * val / max_s)) if val > 0.01 else 10
            draw_rounded_box(d, [bx0, by, bx0 + w, by + 20], fill=col, outline=None, radius=5)
            draw_fit_text(d, (bx0 + w + 10, by + 10), f"{val:.2f}s", "consolab.ttf", 18, 90, tcol, off=0, anchor="lm")

        draw_fit_text(d, (W_P - 34, y + 36), badge, "segoeuib.ttf", 21, 180, GOLD if mb8_s <= 0.05 else CYAN, off=0, anchor="rm")
        y += row_step

    draw_rounded_box(d, [38, 690, W_P - 38, 746], fill=GREEN_BG, outline=GREEN, width=2, radius=10)
    draw_fit_text(d, (W_P // 2, 718), "Releasing 12/02/2026   •   github.com/pepasjc/chrono-trigger-fast-load", "segoeuib.ttf", 24, W_P - 120, WHITE, off=1, anchor="mm")
    return im


def compose_prologue_card(bg_im, lines, eyebrow=None, dim=0.22):
    """Cinematic dark prologue card for the 1999 PS1 opening context."""
    if bg_im is not None:
        canvas = blur_backdrop(bg_im, brightness=dim)
    else:
        canvas = Image.new("RGB", (W, H), (6, 8, 14))
    d = ImageDraw.Draw(canvas)

    if eyebrow:
        draw_fit_text(d, (W // 2, 310), eyebrow, "segoeuib.ttf", 26, W - 200, GOLD, off=2, anchor="mm")

    total_h = sum(int(sz * 1.38) for _, sz, _ in lines)
    y = (H - total_h) // 2 + (24 if eyebrow else 0)
    for txt, sz, col in lines:
        draw_fit_text(d, (W // 2, y + sz // 2), txt, "segoeuib.ttf", sz, W - 220, col, off=4, anchor="mm")
        y += int(sz * 1.42)
    return canvas


def render_diagram_autopilot():
    """Chapter 7 (Beat 1): How the Automated Autopilot Testing Framework Works."""
    W_P, H_P = 1040, 770
    im = Image.new("RGB", (W_P, H_P), BG_PANEL)
    d = ImageDraw.Draw(im)

    draw_fit_text(d, (38, 38), "Automated autopilot: testing every corner of the game", "segoeuib.ttf", 30, W_P - 76, GOLD, off=1, anchor="lm")

    cards = [
        ("1. Headless 2 MB & 8 MB emulator pilots",
         "Drives real controller inputs across Beetle PSX (2 MB) and SwanStation (8 MB),\nbooting the patched disc cold with zero manual intervention.",
         CYAN),
        ("2. Exhaustive 496-map & 87-BGM sweep",
         "Warps through every single map in Chrono Trigger, verifying 0 VRAM overlap\nin vpool, heap ceiling < 0x801A7000, and every live SPU song track.",
         GREEN),
        ("3. Automated pixel & VRAM corruption detectors",
         "Exercises all 6 NMENU screens, battles, techs & saves — asserting 0 CLUT\nmarble pixels in y=224..255, 0 grey tiles, 0 stripes, and 0 atlas diffs.",
         GOLD),
        ("4. Every build gated before release",
         "Catches subtle real-hardware bugs in minutes instead of weeks — guaranteeing\n0 regressions across all 1,171 compressed archives and overlays.",
         PURPLE),
    ]
    y = 84
    for title, desc, col in cards:
        draw_rounded_box(d, [38, y, W_P - 38, y + 150], fill=(20, 28, 46), outline=col, width=2, radius=10)
        draw_fit_text(d, (64, y + 32), title, "segoeuib.ttf", 24, W_P - 128, col, off=0, anchor="lm")
        yy = y + 72
        for ln in desc.split("\n"):
            draw_fit_text(d, (64, yy), ln, "segoeui.ttf", 20, W_P - 128, SILVER, off=0, anchor="lm")
            yy += 34
        y += 166
    return im


def compose_autopilot_wall(chapter_num, total_chapters, chapter_title, pip_items, subtitle,
                           layout_mode="grid9", stats_banner=None, active_count=None, flash_idx=-1):
    """Multi-window live 60fps Autopilot PiP cascade wall:
    supports grid4 (2x2=4), grid9 (3x3=9), grid16 (4x4=16), and grid25 (5x5=25 simultaneous live screens!).

    pip_items = [(PIL.Image, label_str, status_str), ...]
    active_count: if set, only the first active_count cells are lit (for cascading reel pop-in!).
    flash_idx: optional cell index currently flashing cyan/gold as it comes online.
    """
    canvas = get_grad_bg()
    d = ImageDraw.Draw(canvas)

    eyebrow = f"CHAPTER {chapter_num:02d} / {total_chapters:02d}   •   {chapter_title}"
    draw_fit_text(d, (46, 42), eyebrow, "segoeuib.ttf", 26, 1280, GOLD, off=2, anchor="lm")
    if stats_banner:
        draw_fit_text(d, (W - 46, 42), stats_banner, "segoeuib.ttf", 19, 600, GREEN, off=0, anchor="rm")
    else:
        draw_fit_text(d, (W - 46, 42), "CHRONO TRIGGER PS1  •  FAST LOAD v1.0", "segoeui.ttf", 20, 480, MUTED, off=0, anchor="rm")
    d.line([(46, 72), (W - 46, 72)], fill=(44, 58, 86), width=2)

    top_y = 82
    bot_y = 886  # clean 22px dark gap above the floating bottom subtitle pill!
    avail_h = bot_y - top_y
    avail_w = W - 76

    grid_cfg = {
        "grid4":  (2, 2, 26, 18, 34, 18, 16, 6),
        "grid9":  (3, 3, 18, 14, 28, 14, 13, 4),
        "grid16": (4, 4, 12, 10, 22, 12, 11, 3),
        "grid25": (5, 5, 10,  8, 18, 11, 10, 3),
    }
    cols, rows, gap_x, gap_y, hdr_h, lbl_sz, st_sz, dot_r = grid_cfg.get(layout_mode, grid_cfg["grid9"])

    cell_w = (avail_w - gap_x * (cols - 1)) // cols
    cell_h = (avail_h - gap_y * (rows - 1)) // rows
    vid_h = max(32, cell_h - hdr_h - 3)
    # Keep 4:3 aspect on smaller grids; allow slight fill on 4x4 & 5x5 so the wall spans widescreen dramatically!
    if cols <= 3:
        vid_w = min(cell_w - 6, int(round(vid_h * 4 / 3)))
    else:
        vid_w = min(cell_w - 4, int(round(vid_h * 1.48)))
    card_w = vid_w + 4
    total_grid_w = card_w * cols + gap_x * (cols - 1)
    start_x = (W - total_grid_w) // 2

    max_cells = cols * rows
    n_lit = max_cells if active_count is None else min(max_cells, active_count)

    for idx in range(min(max_cells, len(pip_items))):
        r, c = divmod(idx, cols)
        cx = start_x + c * (card_w + gap_x)
        cy = top_y + r * (cell_h + gap_y)

        if idx >= n_lit:
            # Subtle standby slot waiting to spin up in the cascade!
            draw_rounded_box(d, [cx, cy, cx + card_w, cy + cell_h], fill=(12, 16, 28), outline=(30, 42, 66), width=1, radius=6)
            continue

        im_fr, lbl, status = pip_items[idx]
        is_flash = (idx == flash_idx)
        bd_col = GOLD if is_flash else (58, 84, 124)
        bd_w = 3 if is_flash else (1 if cols >= 4 else 2)

        draw_rounded_box(d, [cx, cy, cx + card_w, cy + cell_h], fill=(14, 20, 34), outline=bd_col, width=bd_w, radius=6)
        d.rectangle([cx + 2, cy + 2, cx + card_w - 2, cy + hdr_h], fill=(22, 34, 58) if is_flash else (18, 28, 48))
        d.ellipse([cx + 7, cy + hdr_h // 2 - dot_r, cx + 7 + dot_r * 2, cy + hdr_h // 2 + dot_r], fill=GOLD if is_flash else GREEN)
        status_reserve = 56 if cols == 5 else (72 if cols == 4 else (110 if cols == 3 else 134))
        draw_fit_text(d, (cx + 12 + dot_r * 2, cy + hdr_h // 2), lbl, "segoeuib.ttf", lbl_sz, max(40, card_w - status_reserve - dot_r * 2), WHITE, off=0, anchor="lm", min_size=9)
        if cols <= 4:
            draw_fit_text(d, (cx + card_w - 7, cy + hdr_h // 2), status, "consolab.ttf", st_sz, status_reserve - 16, GREEN, off=0, anchor="rm", min_size=9)
        else:
            draw_fit_text(d, (cx + card_w - 6, cy + hdr_h // 2), "OK", "consolab.ttf", st_sz, 34, GREEN, off=0, anchor="rm", min_size=9)

        fr_scaled = scale_crisp(im_fr, vid_w, vid_h)
        canvas.paste(fr_scaled, (cx + 2, cy + hdr_h))

    return draw_subtitles(canvas, subtitle)
