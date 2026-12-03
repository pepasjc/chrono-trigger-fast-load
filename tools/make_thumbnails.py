"""Generate 1280x720 YouTube thumbnails for Chrono Trigger Fast Load Hack v1.0
using the EXACT Marvel vs. Capcom PS1 gold bitmap font (tools/mvc_gold_font.png)
and channel frame layout from thumb_mvc.py / thumbs.py.

Uses official Akira Toriyama Chrono Trigger artworks (never video captures).
"""
from collections import deque
import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART_DIR = os.path.join(ROOT, "work", "video", "thumb_art")
OUT_DIR = os.path.join(ROOT, "video")
FONT_PNG = os.path.join(ROOT, "tools", "mvc_gold_font.png")

W, H, TOP = 1280, 720, 100
BG = (14, 8, 40, 255)
GOLD = (255, 200, 40, 255)


class MvcGoldFont:
    """Exact 16x16 ASCII bitmap font extracted from MvC PS1 VRAM (CLUT y=484 x=16)."""
    def __init__(self, path=FONT_PNG):
        self.sheet = Image.open(path).convert("RGBA")
        self.glyphs = {}
        for code in range(0x21, 0x60):
            idx = code - 0x20
            cx, cy = (idx % 16) * 16, (idx // 16) * 16
            cell = self.sheet.crop((cx, cy, cx + 16, cy + 16))
            bb = cell.getbbox()
            if bb:
                # Tight horizontal crop, preserve full 16px vertical baseline
                self.glyphs[chr(code)] = cell.crop((bb[0], 0, bb[2], 16))

    def render(self, text, scale=5, kerning=0, space_w=7, shadow=True):
        text = text.upper()
        parts = []
        x = 0
        for ch in text:
            if ch == " ":
                x += space_w
                continue
            g = self.glyphs.get(ch)
            if g is None:
                x += space_w
                continue
            parts.append((x, g))
            x += g.width + kerning
        base_w = max(1, x - (kerning if parts else 0))
        base_h = 16
        pad_r = 2 if shadow else 0
        pad_b = 2 if shadow else 0
        base = Image.new("RGBA", (base_w + pad_r, base_h + pad_b), (0, 0, 0, 0))
        if shadow:
            for gx, g in parts:
                a = g.split()[3]
                sh = Image.new("RGBA", g.size, (5, 3, 13, 220))
                base.paste(sh, (gx + 1, 1), a)
        for gx, g in parts:
            base.alpha_composite(g, (gx, 0))
        return base.resize((base.width * scale, base.height * scale), Image.Resampling.NEAREST)

    def fit(self, text, max_w, scales=(7, 6, 5, 4, 3), kerning=0, space_w=7):
        for sc in scales:
            im = self.render(text, scale=sc, kerning=kerning, space_w=space_w)
            if im.width <= max_w:
                return im
        return self.render(text, scale=scales[-1], kerning=kerning, space_w=space_w)


MVC_FONT = MvcGoldFont()


def make_cosmic_party_art(tw, th):
    """Compose the crisp 1920x620 Steam official Toriyama full-party lineup
    over a rich deep-indigo Chrono Trigger Time-Vortex / starry backdrop."""
    yy, xx = np.mgrid[0:th, 0:tw].astype(np.float32)
    cx, cy = tw * 0.50, th * 0.52
    dx = (xx - cx) / (tw * 0.58)
    dy = (yy - cy) / (th * 0.65)
    r = np.sqrt(dx * dx + dy * dy)

    glow = np.exp(-r * r * 1.45)
    ring1 = np.exp(-((r - 0.55) / 0.04) ** 2) * 0.35
    ring2 = np.exp(-((r - 0.80) / 0.03) ** 2) * 0.22
    ang = np.arctan2(dy, dx)
    swirl = (0.5 + 0.5 * np.sin(ang * 6.0 - r * 9.0)) * np.exp(-r * 1.2) * 0.18

    R = np.clip(14 + 34 * glow + 18 * swirl + 45 * ring1, 0, 255)
    G = np.clip(10 + 48 * glow + 56 * swirl + 70 * ring1 + 40 * ring2, 0, 255)
    B = np.clip(46 + 115 * glow + 110 * swirl + 130 * ring1 + 85 * ring2, 0, 255)
    bg = Image.fromarray(np.stack([R, G, B], axis=-1).astype(np.uint8), "RGB")

    d = ImageDraw.Draw(bg)
    rng = np.random.default_rng(1995)
    for _ in range(130):
        sx, sy = int(rng.integers(0, tw)), int(rng.integers(0, th))
        sr = int(rng.choice([1, 1, 1, 2]))
        br = int(rng.integers(140, 255))
        d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(br, br, min(255, br + 20)))

    rad = int(th * 0.44)
    d.ellipse([int(cx) - rad, int(cy) - rad, int(cx) + rad, int(cy) + rad], outline=(85, 118, 210), width=3)
    d.ellipse([int(cx) - rad + 18, int(cy) - rad + 18, int(cx) + rad - 18, int(cy) + rad - 18], outline=(55, 82, 165), width=2)
    for k in range(12):
        a = k * math.pi / 6.0
        d.line([
            (cx + math.cos(a) * (rad - 18), cy + math.sin(a) * (rad - 18)),
            (cx + math.cos(a) * rad, cy + math.sin(a) * rad),
        ], fill=(120, 155, 235), width=3)

    hero = Image.open(os.path.join(ART_DIR, "steam_hero.jpg")).convert("RGB")
    arr = np.asarray(hero, dtype=np.int16)
    non_white = (arr[:, :, 0] < 246) | (arr[:, :, 1] < 246) | (arr[:, :, 2] < 246)
    ys, xs = np.where(non_white)
    crop = hero.crop((max(0, xs.min() - 6), max(0, ys.min() - 6),
                      min(hero.width, xs.max() + 6), min(hero.height, ys.max() + 6)))

    c_arr = np.asarray(crop, dtype=np.uint8)
    ch_h, ch_w = c_arr.shape[:2]
    is_bg_cand = (c_arr[:, :, 0] > 236) & (c_arr[:, :, 1] > 236) & (c_arr[:, :, 2] > 236)
    visited = np.zeros((ch_h, ch_w), dtype=bool)
    q = deque()
    for x in range(ch_w):
        for y in (0, ch_h - 1):
            if is_bg_cand[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    for y in range(ch_h):
        for x in (0, ch_w - 1):
            if is_bg_cand[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    while q:
        cy0, cx0 = q.popleft()
        for ny, nx in ((cy0 - 1, cx0), (cy0 + 1, cx0), (cy0, cx0 - 1), (cy0, cx0 + 1)):
            if 0 <= ny < ch_h and 0 <= nx < ch_w and not visited[ny, nx] and is_bg_cand[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    # Remove ONLY the large enclosed background pockets (area >= 900: between Robo/Marle and Marle/Crono)
    # so 100% of Toriyama's white highlights on hair, armor, swords, and clothes stay completely untouched!
    c_i16 = c_arr.astype(np.int16)
    sat = c_i16.max(axis=2) - c_i16.min(axis=2)
    pure_bg = (c_i16.min(axis=2) >= 246) & (sat <= 6)
    nw_vis = visited.copy()
    extra_bg = np.zeros_like(visited)
    for y in range(ch_h):
        for x in range(ch_w):
            if pure_bg[y, x] and not nw_vis[y, x]:
                comp = []
                qq = deque([(y, x)])
                nw_vis[y, x] = True
                while qq:
                    py0, px0 = qq.popleft()
                    comp.append((py0, px0))
                    for ny, nx in ((py0 - 1, px0), (py0 + 1, px0), (py0, px0 - 1), (py0, px0 + 1)):
                        if 0 <= ny < ch_h and 0 <= nx < ch_w and not nw_vis[ny, nx] and pure_bg[ny, nx]:
                            nw_vis[ny, nx] = True
                            qq.append((ny, nx))
                if len(comp) >= 900:
                    for py0, px0 in comp:
                        extra_bg[py0, px0] = True
    bg_mask = visited | extra_bg
    fg_mask = (~bg_mask).astype(np.uint8) * 255
    # Keep only real character foreground components (>= 3500 px), dropping tiny detached scan/logo shards
    fg_vis = np.zeros((ch_h, ch_w), dtype=bool)
    clean_fg = np.zeros((ch_h, ch_w), dtype=np.uint8)
    for y in range(ch_h):
        for x in range(ch_w):
            if fg_mask[y, x] and not fg_vis[y, x]:
                comp = []
                qq = deque([(y, x)])
                fg_vis[y, x] = True
                while qq:
                    py0, px0 = qq.popleft()
                    comp.append((py0, px0))
                    for ny, nx in ((py0 - 1, px0), (py0 + 1, px0), (py0, px0 - 1), (py0, px0 + 1)):
                        if 0 <= ny < ch_h and 0 <= nx < ch_w and not fg_vis[ny, nx] and fg_mask[ny, nx]:
                            fg_vis[ny, nx] = True
                            qq.append((ny, nx))
                if len(comp) >= 3500:
                    for py0, px0 in comp:
                        clean_fg[py0, px0] = 255
    mask_im = Image.fromarray(clean_fg, "L").filter(ImageFilter.MinFilter(3))
    mask_soft = mask_im.filter(ImageFilter.GaussianBlur(0.8))

    rgba = crop.convert("RGBA")
    rgba.putalpha(mask_soft)

    target_w = int(tw * 0.96)
    scale = min(target_w / rgba.width, (th * 0.96) / rgba.height)
    nw, nh = int(rgba.width * scale), int(rgba.height * scale)
    rgba = rgba.resize((nw, nh), Image.Resampling.LANCZOS)
    rgb_p = ImageEnhance.Color(rgba.convert("RGB")).enhance(1.18)
    rgb_p = ImageEnhance.Contrast(rgb_p).enhance(1.08)
    rgba = Image.merge("RGBA", (*rgb_p.split(), rgba.split()[3]))

    shadow_a = rgba.split()[3].filter(ImageFilter.GaussianBlur(12))
    bg_rgba = bg.convert("RGBA")
    px = (tw - nw) // 2
    py = (th - nh) // 2 - 14
    glow_layer = Image.new("RGBA", (nw, nh), (6, 8, 28, 165))
    bg_rgba.paste(glow_layer, (px + 4, py + 8), shadow_a)
    bg_rgba.alpha_composite(rgba, (px, py))
    return bg_rgba.convert("RGB")


def compose_mvc_style_thumb(art_im, top_text, bot_text, show_mem_bar=False):
    """Exact channel thumbnail composition matching thumb_mvc.py & thumbs.py."""
    c = Image.new("RGBA", (W, H), BG)
    c.paste(art_im, (0, TOP))

    # Bottom gradient fade (exact thumb_mvc.py curve)
    fh = 210 if show_mem_bar else 190
    ov = Image.new("RGBA", (W, fh))
    od = ImageDraw.Draw(ov)
    for yy in range(fh):
        od.line([(0, yy), (W, yy)], fill=(8, 4, 28, int(235 * (yy / fh) ** 0.8)))
    c.alpha_composite(ov, (0, H - fh))

    d = ImageDraw.Draw(c)
    # Top navy bar + crisp gold divider rule (exact thumb_mvc.py geometry)
    d.rectangle([0, 0, W, TOP - 5], fill=BG)
    d.rectangle([0, TOP - 5, W, TOP + 1], fill=GOLD)

    # Top MvC gold bitmap text (scale 4 for long title like MARVEL VS. CAPCOM, scale 5 for MAKING OF)
    g_top = MVC_FONT.fit(top_text, W - 200, scales=(5, 4), kerning=0, space_w=7)
    c.alpha_composite(g_top, ((W - g_top.width) // 2, (TOP - 5 - g_top.height) // 2 + 2))

    # Optional Chrono Trigger 2 MB memory bar (matching Making Of Tag Team Hacks!)
    if show_mem_bar:
        # Real 2 MB Chrono Trigger PS1 RAM map: Kernel 64 / SLUS+Hooks 576 / Shared Overlay 640 / Ring+NMENU 256 / Stack+Sound 512
        segs = [
            (64, (90, 95, 115)),
            (512, (70, 130, 230)),
            (576, (60, 180, 190)),
            (192, (80, 190, 110)),
            (256, (242, 185, 42)),
            (448, (70, 130, 230)),
        ]
        tot = sum(s for s, _ in segs)
        x, y, bw = 60, H - 150, W - 120
        d.rectangle([x - 3, y - 3, x + bw + 3, y + 21], fill=(8, 4, 28, 255))
        for sz, col in segs:
            ww = round(bw * sz / tot)
            d.rectangle([x, y, min(60 + bw, x + ww - 2), y + 18], fill=col + (255,))
            x += ww

    # Bottom MvC gold bitmap text (scale 6 like thumb_mvc.py's TAG TEAM HACK!)
    g_bot = MVC_FONT.fit(bot_text, W - 40, scales=(6, 5), kerning=0, space_w=6)
    c.alpha_composite(g_bot, ((W - g_bot.width) // 2, H - g_bot.height - 14))
    return c.convert("RGB")


def main():
    art_party = make_cosmic_party_art(W, H - TOP)

    # Primary choice: Thumb 2 artwork + exact MvC gold font ("CHRONO TRIGGER" / "FAST LOAD HACK")
    t_main = compose_mvc_style_thumb(art_party, "CHRONO TRIGGER", "FAST LOAD HACK", show_mem_bar=False)
    p_main = os.path.join(OUT_DIR, "chrono_trigger_fast_load_thumbnail.png")
    t_main.save(p_main)

    # Making Of sibling: Thumb 2 artwork + "MAKING OF" + 2 MB RAM bar + "FAST LOAD HACK"
    t_make = compose_mvc_style_thumb(art_party, "MAKING OF", "FAST LOAD HACK", show_mem_bar=True)
    p_make = os.path.join(OUT_DIR, "chrono_trigger_making_of_thumbnail.png")
    t_make.save(p_make)

    # Also update thumb_2_party_cast.png in-place so existing link stays fresh
    t_main.save(os.path.join(OUT_DIR, "thumb_2_party_cast.png"))
    print("Saved:", p_main, "and", p_make)


if __name__ == "__main__":
    main()
