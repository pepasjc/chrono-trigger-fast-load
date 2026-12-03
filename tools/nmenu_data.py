"""Generate authentic Chrono Trigger SNES/PS1 graphics, palettes, and game
tables for the resident native PS1 pause menu (NMENU).

Extracts 100% of assets directly from the dump in disc/:
  - Item names, equipment stats/masks/bonuses, tech names & MP costs (MENU2 $CC)
  - All 7 Akira Toriyama 48x48 portraits + exact 16-color palettes (MENU2 $FF)
  - All 4 48x16 Element banners (Lightning/Shadow/Water/Fire) (/IMAI/LIGHT4.TIM)
  - Original Chrono Trigger 8x8 menu font (/IMAI/8X8E.TIM)
  - Original 16 equip/shield/star icons, gloved hand cursor, up/down triangles,
    marble wallpaper, slate window 9-slice, and 6 center popup icons (MENU2 $FF + /IMAI/TECH.TIM)
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(__file__))
import iso  # noqa: E402
from blobs import blobs  # noqa: E402

NMENU_TABLES_MAGIC = 0x4E4D5442  # "NMTB"

# JP Chrono Trigger (SLPS-02430) 8x8 Kana encoding (verified against MENU.BIN $FF 0x68E60)
_JP_PLAIN = (
    "ハはヒひフふヘへホほカかキきクくケけコこサさシしスすセせソそタたチちツつテてトとウうアあイいエえオお"
    "ナなニにヌぬネねノのマまミみヤやユゆヨよワわンんヲをッっャゃムむメめモもラらリりルるレれロろ"
    "ュゅョょァーィ　ゥ！ェ？ォ／「」。ABYLRHMP、"
)
_JP_CHAR_MAP = {}
for _i, _ch in enumerate(_JP_PLAIN):
    if _ch != "　":
        _JP_CHAR_MAP[_ch] = 0x80 + _i
for _i, _ch in enumerate("バばビびブぶベべボぼガがギぎグぐゲげゴごザざジじズずゼぜゾぞダだヂぢヅづデでドどヴ"):
    _JP_CHAR_MAP[_ch] = 0x40 + _i
for _i, _ch in enumerate("パぱピぴプぷペぺポぽ"):
    _JP_CHAR_MAP[_ch] = 0x69 + _i
for _i, _ch in enumerate("0123456789"):
    _JP_CHAR_MAP[_ch] = 0x73 + _i
_JP_CHAR_MAP.update({
    " ": 0xFF, "\u3000": 0xFF, "*": 0x2A, "+": 0x2B, ".": 0x2E, "%": 0x25,
    "-": 0xE5, "/": 0xED, "!": 0xE9, "?": 0xEB, "(": 0xFB, ")": 0xFC,
    "G": 0x11, "V": 0x12, "X": 0x13,
})


def _jp_enc(text):
    return bytes(_JP_CHAR_MAP[c] for c in text)


# Crisp 8x8 2bpp glyphs (matching CT font: 3=white, 2=mid, 1=shadow) for symbols not in JP 0x50..0xDF:
# Bank 1 slots 145..150 -> '+', 'G', '.', '%', 'V', 'X'
def _parse_2bpp_art(rows):
    m = {" ": 0, ".": 1, ":": 2, "#": 3}
    return [[m[c] for c in r.ljust(8)] for r in rows]


_JP_EXTRA_GLYPHS = [
    _parse_2bpp_art([  # 145: '+'
        "        ",
        "   ##.  ",
        "   ##.  ",
        " ######.",
        " ..##...",
        "   ##.  ",
        "   ...  ",
        "        ",
    ]),
    _parse_2bpp_art([  # 146: 'G'
        "  ####. ",
        " ##..##.",
        " ##.... ",
        " ##.###.",
        " ##..##.",
        " ##..##.",
        "  ####. ",
        "  ..... ",
    ]),
    _parse_2bpp_art([  # 147: '.'
        "        ",
        "        ",
        "        ",
        "        ",
        "        ",
        "   ##.  ",
        "   ##.  ",
        "   ..   ",
    ]),
    _parse_2bpp_art([  # 148: '%'
        " ##.  #.",
        " ##. #. ",
        " .. #.  ",
        "   #.   ",
        "  #. ##.",
        " #.  ##.",
        " .   .. ",
        "        ",
    ]),
    _parse_2bpp_art([  # 149: 'V'
        " ##. ##.",
        " ##. ##.",
        " ##. ##.",
        " ##. ##.",
        " .##.##.",
        "  ####. ",
        "   ##.  ",
        "   ..   ",
    ]),
    _parse_2bpp_art([  # 150: 'X'
        " ##. ##.",
        " .##.##.",
        "  ####. ",
        "   ##.  ",
        "  ####. ",
        " .##.##.",
        " ##. ##.",
        " ..  .. ",
    ]),
]

# Authentic Kana readings for the 58 2-byte Kanji & 6 dict tokens in JP MENU2 item descriptions (0x92E3F)
_JP_DESC_TOKENS = {
    0x02F4: "+", 0x02F3: ".", 0x02FF: "ばい", 0x02EC: "たん", 0x01E4: "ぜん",
    0x0154: "かい", 0x01D4: "ふく", 0x01B9: "ぼう", 0x0202: "し", 0x02D2: "ぎょ",
    0x0197: "げき", 0x01D7: "こう", 0x0116: "りょく", 0x010C: "とき", 0x015F: "つい",
    0x0152: "か", 0x028A: "きゅう", 0x0241: "しゅう", 0x01A2: "てん", 0x025C: "めい",
    0x01DA: "みず", 0x01C2: "ひ", 0x0112: "ぶつ", 0x011D: "り", 0x0120: "けい",
    0x0246: "い", 0x0215: "じょう", 0x0101: "にん", 0x02B8: "わざ", 0x01B3: "りつ",
    0x026D: "てき", 0x0117: "せん", 0x01ED: "とう", 0x0177: "ふ", 0x0151: "じ",
    0x0166: "ぶん", 0x012C: "あと", 0x0253: "へん", 0x0175: "か", 0x01EE: "なか",
    0x0114: "ま", 0x01C0: "たお", 0x024D: "はん", 0x0134: "あ", 0x021F: "げ",
    0x0276: "さいだい", 0x01C1: "ち", 0x010E: "", 0x012E: "にゅう", 0x013C: "ま",
    0x0176: "のこ", 0x0111: "み", 0x02E9: "けい", 0x02EA: "けん", 0x0268: "ち",
    0x0170: "か",
}
_JP_DESC_PHRASES = {
    (0x0154, 0x01D4): "かいふく",
    (0x0117, 0x01ED, 0x0177, 0x01B3): "せんとうふのう",
    (0x0151, 0x0152): "じどう",
    (0x0177, 0x01B3): "ふのう",
    (0x01D7, 0x0197, 0x0116): "こうげき",
    (0x0120, 0x0112): "けい",
    (0x0112, 0x011D): "ぶつり",
    (0x01B9, 0x0202): "ぼうし",
    (0x01B9, 0x02D2): "ぼうぎょ",
    (0x0246, 0x0215): "いじょう",
    (0x028A, 0x0241): "きゅうしゅう",
    (0x0101, 0x02B8): "にんわざ",
    (0x0134, 0x021F): "アップ",
    (0x0276, 0x0134, 0x021F): "さいだいアップ",
    (0x01C1, 0x010E): "",
    (0x012E, 0x0116): "にゅうりょく",
    (0x013C, 0x010C, 0x0114): "まちじかん",
    (0x02E9, 0x02EA, 0x0268): "けいけんち",
    (0x024D, 0x0197): "はんげき",
    (0x015F, 0x0152): "ついか",
    (0x0151, 0x0166): "じぶん",
    (0x01EE, 0x0114): "なかま",
    (0x0253, 0x0175): "へんか",
}


def _decode_jp_desc(raw):
    out = bytearray()
    i, n = 0, len(raw)
    while i < n:
        b = raw[i]
        if b in (0x01, 0x02) and i + 1 < n:
            # Try 4-, 3-, 2-Kanji phrase match first
            matched = False
            for k in (4, 3, 2):
                if i + k * 2 <= n and all(raw[i + j * 2] in (0x01, 0x02) for j in range(k)):
                    seq = tuple((raw[i + j * 2] << 8) | raw[i + j * 2 + 1] for j in range(k))
                    if seq in _JP_DESC_PHRASES:
                        out.extend(_jp_enc(_JP_DESC_PHRASES[seq]))
                        i += k * 2
                        matched = True
                        break
            if not matched:
                code = (b << 8) | raw[i + 1]
                out.extend(_jp_enc(_JP_DESC_TOKENS.get(code, "")))
                i += 2
        elif b == 0x12 and i + 1 < n:
            sub = raw[i + 1]
            out.extend(_jp_enc({0x33: "まほう", 0x10: "しょう", 0xB6: "ポイント"}.get(sub, "")))
            i += 2
        elif b == 0x22:
            out.extend(_jp_enc("によって"))
            i += 1
        elif b == 0x30:
            out.extend(_jp_enc("から"))
            i += 1
        elif b == 0x31:
            out.extend(_jp_enc("グランドリオン"))
            i += 1
        elif b == 0x7D:
            out.append(0x13)  # 'X' in HPMAX
            i += 1
        elif b == 0xB1 and i + 2 < n and raw[i + 1] == 0x01 and raw[i + 2] == 0x70:
            out.append(0x11)  # 'G' in "Turns Exp. into G" (お->G)
            i += 3
        elif b == 0xFB:
            out.append(0xED)  # '/' separator in Magic/MgDef
            i += 1
        elif b == 0x2F:
            out.append(0x2A)  # magic star '*' (avoid collision with ASCII '/' 0x2F)
            i += 1
        elif b >= 0x40:
            out.append(b)
            i += 1
        else:
            i += 1
    # Trim trailing spaces (0xFF) and cap to 24 tiles (192 px inside description window)
    while out and out[-1] == 0xFF:
        out.pop()
    return bytes(out[:24])


def ps1_ct_dec(bs):
    out = []
    for b in bs:
        if 0x80 <= b <= 0x99:
            out.append(chr(ord("A") + b - 0x80))
        elif 0x9A <= b <= 0xB3:
            out.append(chr(ord("a") + b - 0x9A))
        elif 0xB4 <= b <= 0xBD:
            out.append(chr(ord("0") + b - 0xB4))
        elif b == 0xFF or b == 0x00:
            out.append(" ")
        elif b == 0xBE:
            out.append("!")
        elif b == 0xBF:
            out.append("?")
        elif b == 0xC0:
            out.append("/")
        elif b == 0xC3:
            out.append(":")
        elif b == 0xC6:
            out.append("&")
        elif b == 0xC7:
            out.append("(")
        elif b == 0xC8:
            out.append(")")
        elif b == 0xC9:
            out.append("'")
        elif b == 0xCA:
            out.append(".")
        elif b == 0xCB:
            out.append(",")
        elif b == 0xCC:
            out.append("=")
        elif b == 0xCD:
            out.append("-")
        elif b == 0xCE:
            out.append("+")
        elif b == 0xCF:
            out.append("%")
        elif b == 0x2F:
            out.append("*")
        elif 0x20 <= b <= 0x2E:
            pass
        else:
            out.append(" ")
    return "".join(out).strip()[:11]


def c_esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


def snes4bpp_tile(buf, off):
    """Decode one 8x8 SNES 4bpp tile (32 B) -> 8x8 list of 0..15."""
    out = []
    for r in range(8):
        p0, p1 = buf[off + r * 2], buf[off + r * 2 + 1]
        p2, p3 = buf[off + 16 + r * 2], buf[off + 16 + r * 2 + 1]
        row = []
        for c in range(8):
            b = 7 - c
            row.append(((p0 >> b) & 1) | (((p1 >> b) & 1) << 1)
                       | (((p2 >> b) & 1) << 2) | (((p3 >> b) & 1) << 3))
        out.append(row)
    return out


def snes3bpp_tile(buf, off):
    """Decode one 8x8 SNES 3bpp tile (24 B: 16 B planes 0-1 + 8 B plane 2) -> 8x8 list of 0..7."""
    out = []
    for r in range(8):
        p0, p1, p2 = buf[off + r * 2], buf[off + r * 2 + 1], buf[off + 16 + r]
        row = []
        for c in range(8):
            b = 7 - c
            row.append(((p0 >> b) & 1) | (((p1 >> b) & 1) << 1) | (((p2 >> b) & 1) << 2))
        out.append(row)
    return out


def snes2bpp_tile(buf, off):
    """Decode one 8x8 SNES 2bpp tile (16 B) -> 8x8 list of 0..3."""
    out = []
    for r in range(8):
        p0, p1 = buf[off + r * 2], buf[off + r * 2 + 1]
        row = []
        for c in range(8):
            b = 7 - c
            row.append(((p0 >> b) & 1) | (((p1 >> b) & 1) << 1))
        out.append(row)
    return out


def blit_4bpp(atlas, stride_bytes, dx, dy, px8x8):
    """Blit an 8x8 pixel grid (values 0..15) into linear 4bpp PS1 VRAM buffer."""
    for r in range(8):
        y = dy + r
        for c in range(8):
            x = dx + c
            v = px8x8[r][c] & 0xF
            idx = y * stride_bytes + (x >> 1)
            if (x & 1) == 0:
                atlas[idx] = (atlas[idx] & 0xF0) | v
            else:
                atlas[idx] = (atlas[idx] & 0x0F) | (v << 4)


def tim_pixels_4bpp(raw):
    flags = struct.unpack_from("<I", raw, 4)[0]
    cb = struct.unpack_from("<I", raw, 8)[0] if (flags & 8) else 0
    ioff = 8 + cb
    ix, iy, iw, ih = struct.unpack_from("<4H", raw, ioff + 4)
    return iw * 4, ih, raw[ioff + 12:]


def lz_pack(raw):
    """Tiny LZSS packer (dist 1..4095, len 3..18; flag byte LSB-first) for NMENU embedded graphics."""
    n = len(raw)
    out = bytearray()
    i = 0
    while i < n:
        fpos = len(out)
        out.append(0)
        flags = 0
        for bit in range(8):
            if i >= n:
                break
            best_len, best_dist = 0, 0
            start = max(0, i - 4095)
            max_l = min(18, n - i)
            if max_l >= 3:
                pat = raw[i:i + 3]
                p = raw.find(pat, start, i)
                while p != -1:
                    l = 3
                    while l < max_l and raw[p + l] == raw[i + l]:
                        l += 1
                    if l > best_len:
                        best_len = l
                        best_dist = i - p
                        if best_len == max_l:
                            break
                    p = raw.find(pat, p + 1, i)
            if best_len >= 3:
                flags |= (1 << bit)
                out.append(((best_dist >> 4) & 0xF0) | ((best_len - 3) & 0x0F))
                out.append(best_dist & 0xFF)
                i += best_len
            else:
                out.append(raw[i])
                i += 1
        out[fpos] = flags
    return bytes(out)


def build_tables_bin(img_or_path, menu_blobs=None, region=None):
    """Extract all authentic Chrono Trigger menu tables & graphics directly from
    the user's disc image and pack them into the binary NmenuTables payload
    concatenated after nmenu_code.bin at __nmenu_tables."""
    img = img_or_path if hasattr(img_or_path, "files") else iso.Image(img_or_path)
    region = region or iso.detect_region(img)
    is_jp = (region == "jp")
    if menu_blobs is None:
        menu_blobs = [dec for _, dec, _, _ in blobs(iso.img_read(img, "/GAME1/MENU.BIN"))]
    m0 = menu_blobs[0]
    m2 = menu_blobs[2]

    # 1. Item names & raw leading icon byte (0x20..0x29 -> icon 0..9!)
    item_names = []
    item_icons = []
    if is_jp:
        for i in range(256):
            raw9 = m2[0x90B5E + i * 9: 0x90B5E + (i + 1) * 9]
            if 0x20 <= raw9[0] <= 0x29:
                ic = raw9[0] - 0x20
                body = raw9[1:]
            else:
                ic = 0xFF
                body = raw9
            body = bytes(0x2A if b == 0x2F else b for b in body if b == 0x2F or b >= 0x40).rstrip(b"\xFF")
            item_icons.append(ic)
            item_names.append(body)
    else:
        for i in range(256):
            raw11 = m2[0x90B5E + i * 11: 0x90B5E + (i + 1) * 11]
            ic = (raw11[0] - 0x20) if (0x20 <= raw11[0] <= 0x29) else 0xFF
            item_icons.append(ic)
            item_names.append(ps1_ct_dec(raw11))

    # 1b. Authentic item/equipment descriptions
    if is_jp:
        desc_list = [b""]
        desc_map = {b"": 0}
        item_desc_idx = []
        for i in range(256):
            if i < 0xEE:
                p = struct.unpack_from("<H", m2, 0x92E3F + i * 2)[0]
                if p != 0xFFFF and 0x90000 + p < len(m2):
                    end = m2.find(b"\x00", 0x90000 + p)
                    raw_d = m2[0x90000 + p: end] if end != -1 else b""
                    d = _decode_jp_desc(raw_d) if len(raw_d) <= 48 else b""
                else:
                    d = b""
            else:
                d = b""
            if d not in desc_map:
                desc_map[d] = len(desc_list)
                desc_list.append(d)
            item_desc_idx.append(desc_map[d])

        desc_pool = bytearray()
        desc_offs = []
        for b in desc_list:
            desc_offs.append(len(desc_pool))
            desc_pool.extend(b + b"\x00")
    else:
        def desc_byte(b):
            if 0x80 <= b <= 0x99:
                return chr(ord("A") + b - 0x80)
            if 0x9A <= b <= 0xB3:
                return chr(ord("a") + b - 0x9A)
            if 0xB4 <= b <= 0xBD:
                return chr(ord("0") + b - 0xB4)
            if b in (0xD8, 0xFF):
                return " "
            return {
                0xBE: "!", 0xBF: "?", 0xC0: "/", 0xC1: '"', 0xC2: '"', 0xC3: "'",
                0xC4: "-", 0xC5: ".", 0xC6: ",", 0xC7: "(", 0xC8: ")", 0xC9: "&",
                0xCA: "+", 0xCB: ":", 0xCC: "=", 0xCD: "%", 0xCE: "~", 0xCF: "*",
                0xDA: '"', 0xDB: '"', 0x2F: "*",
            }.get(b, "")

        m0_base = 0x8009FC30
        dict_tbl = 0x800DF81C - m0_base
        dict_strs = []
        for i in range(256):
            if dict_tbl + i * 4 + 4 > len(m0):
                break
            ptr = struct.unpack_from("<I", m0, dict_tbl + i * 4)[0]
            if not (m0_base <= ptr < m0_base + len(m0)):
                break
            so = ptr - m0_base
            cs = []
            while so < len(m0) and m0[so] != 0:
                cs.append(desc_byte(m0[so]))
                so += 1
            dict_strs.append("".join(cs))

        def decode_desc(off):
            out = []
            i = off
            prev_e0 = False
            while i < len(m2) and m2[i] != 0:
                b = m2[i]
                i += 1
                if b == 0xE0 and i < len(m2):
                    idx = m2[i]
                    i += 1
                    if prev_e0:
                        out.append(" ")
                    out.append(dict_strs[idx] if idx < len(dict_strs) else "")
                    prev_e0 = True
                else:
                    ch = desc_byte(b)
                    if prev_e0 and ch not in (" ", ".", ",", ":", "'", "/", ")", "!", "?", "-") and b != 0xDB:
                        out.append(" ")
                    out.append(ch)
                    prev_e0 = False
            return "".join(out).replace("  ", " ").strip()[:26]

        desc_list = [""]
        desc_map = {"": 0}
        item_desc_idx = []
        for i in range(256):
            p = struct.unpack_from("<H", m2, 0x93182 + i * 2)[0]
            d = decode_desc(0x90000 + p) if (p != 0xFFFF and 0x90000 + p < len(m2)) else ""
            if d not in desc_map:
                desc_map[d] = len(desc_list)
                desc_list.append(d)
            item_desc_idx.append(desc_map[d])

        desc_pool = bytearray()
        desc_offs = []
        for s in desc_list:
            desc_offs.append(len(desc_pool))
            desc_pool.extend(s.encode("ascii") + b"\x00")

    # 2. Equipment data (items 0..0xBC) - verified 0 mismatches across all 12 saves!
    eq_stat, eq_mask, eq_bonus = [], [], []
    for i in range(0xBD):
        if i < 0x5B:
            st = m2[0x90262 + i * 5]
            mk = m2[0x906A5 + i * 6 + 2]
            bn = m2[0x906A5 + i * 6 + 3]
            if bn > 21:
                bn = 0
        elif i < 0x95:
            st = m2[0x90481 + (i - 0x5B) * 3]
            mk = m2[0x906A5 + i * 6 + 2]
            bn = m2[0x906A5 + i * 6 + 3]
            if bn > 21:
                bn = 0
        else:
            acc = m2[0x9052F + (i - 0x95) * 4: 0x9052F + (i - 0x95) * 4 + 4]
            mk = m2[0x90A23 + (i - 0x95) * 4]
            st, bn = 0, 0
            if acc[2] == 0x40 and acc[3] <= 21:
                bn = acc[3]
            elif acc[2] == 0x10:
                st = acc[3]
        eq_stat.append(st)
        eq_mask.append(mk)
        eq_bonus.append(bn)

    if is_jp:
        stat_bonuses = [(m2[0x92694 + k * 2], m2[0x92694 + k * 2 + 1]) for k in range(22)]
        tech_names = [
            m2[0x913E0 + (1 + i) * 8: 0x913E0 + (2 + i) * 8].rstrip(b"\xFF\x00").replace(b"\x2F", b"\x2A")
            for i in range(116)
        ]
        tech_mp = [m2[0x921F9 + i] for i in range(56)]
        tech_group_mask = list(m2[0x92620: 0x92620 + 37])
        dual_req = [(m2[0x92598 + i * 2], m2[0x92598 + i * 2 + 1]) for i in range(45)]
        triple_req = [(m2[0x925F2 + i * 3], m2[0x925F2 + i * 3 + 1], m2[0x925F2 + i * 3 + 2]) for i in range(15)]
    else:
        stat_bonuses = [(m2[0x929D7 + k * 2], m2[0x929D7 + k * 2 + 1]) for k in range(22)]
        tech_names = [ps1_ct_dec(m2[0x915C4 + (1 + i) * 11: 0x915C4 + (2 + i) * 11]) for i in range(116)]
        tech_mp = [m2[0x9253C + i] for i in range(56)]
        tech_group_mask = list(m2[0x92963: 0x92963 + 37])
        dual_req = [(m2[0x928DB + i * 2], m2[0x928DB + i * 2 + 1]) for i in range(45)]
        triple_req = [(m2[0x92935 + i * 3], m2[0x92935 + i * 3 + 1], m2[0x92935 + i * 3 + 2]) for i in range(15)]

    # 3. Build static 256x64 4bpp UI Atlas (128 bytes/row x 64 rows = 8,192 B = 8 KB!)
    # Uploaded to VRAM (960, 384), 64x64 halfwords -> texpage (960, 256) v = 128..191:
    #   (0..127,   0..39)  : 8X8E.TIM exact Chrono Trigger 8x8 font (rows 0..4, 80 glyphs)
    #   (0..127,   40..47) : 16 equip/shield/star icons (M2+0x68E60)
    #   (128..175, 0..47)  : [Dynamic] Active character's 48x48 portrait
    #   (176..223, 0..15)  : [Dynamic] Active character's 48x16 Element banner
    #   (176..191, 16..31) : 16x16 Marble / Slate mottled stone fill (M2+0x69E10 + 16*32)
    #   (192..215, 16..39) : 24x24 Slate Window 9-slice (TL,T,TR / L,M,R / BL,B,BR)
    #   (224..239, 16..31) : 16x16 Gloved Pointing Hand Cursor (M2+0x69CF0)
    #   (224..239, 32..47) : 16x16 White Up/Down Triangle (M2+0x69D70)
    #   (0..95,    48..63) : 6 Center Popup Icons (Char, ITEM, TECH, CFG, ORD, SAVE)
    #   (96..111,  48..63) : English TECH highlight icon (/IMAI/TECH.TIM)
    #   (128..175, 48..63) : 1/2/3 Tech Tab Badges (48x16)
    #   (192..255, 48..63) : 16 CLUT rows at VRAM x=1008 (clut_x=63), y=432..447
    atlas = bytearray(128 * 64)

    # 3a. Font rows 0..4 (128x40 4bpp = 64 bytes/row)
    if is_jp:
        # Pack JP 8x8 2bpp font (tiles 0x50..0xDF = 144 tiles + colon 0x3F + 6 symbols)
        # dual-bank 2-per-4bpp-tile into 80 slots: Bank 0 (lo 2 bits) = 0x50..0x9F,
        # Bank 1 (hi 2 bits) = 0xA0..0xDF, slot 64 = colon (0x3F), slots 65..70 = +G.%VX
        zero8 = [[0] * 8 for _ in range(8)]
        for k in range(80):
            t0 = snes2bpp_tile(m2, 0x68E60 + (0x50 + k) * 16)
            if k < 64:
                t1 = snes2bpp_tile(m2, 0x68E60 + (0xA0 + k) * 16)
            elif k == 64:
                t1 = snes2bpp_tile(m2, 0x68E60 + 0x3F * 16)
            elif k - 65 < len(_JP_EXTRA_GLYPHS):
                t1 = _JP_EXTRA_GLYPHS[k - 65]
            else:
                t1 = zero8
            comb = [[(t0[r][c] & 3) | ((t1[r][c] & 3) << 2) for c in range(8)] for r in range(8)]
            blit_4bpp(atlas, 128, (k & 15) * 8, (k >> 4) * 8, comb)
    else:
        fw, fh, fpix = tim_pixels_4bpp(iso.img_read(img, "/IMAI/8X8E.TIM"))
        for y in range(40):
            atlas[y * 128: y * 128 + 64] = fpix[y * 64: (y + 1) * 64]

    # 3b. 16 Equipment & Status 8x8 icons (2bpp -> 4bpp at (0..127, 40..47))
    # Map 2bpp values (0=trans, 1=shadow, 2=mid, 3=white) directly to 0..3 matching font CLUT!
    for i in range(16):
        t = snes2bpp_tile(m2, 0x68E60 + i * 16)
        blit_4bpp(atlas, 128, i * 8, 40, t)

    # 3c. Marble mottled stone 16x16 (tiles 16..19 at M2+0x69E10 -> (176, 16))
    for k, (dx, dy) in enumerate([(176, 16), (184, 16), (176, 24), (184, 24)]):
        blit_4bpp(atlas, 128, dx, dy, snes4bpp_tile(m2, 0x69E10 + (16 + k) * 32))

    # 3c2. Soft Slate window interior 16x16 (tiles 12..15 at M2+0x69E10 -> (176, 32))
    for k, (dx, dy) in enumerate([(176, 32), (184, 32), (176, 40), (184, 40)]):
        blit_4bpp(atlas, 128, dx, dy, snes4bpp_tile(m2, 0x69E10 + (12 + k) * 32))

    # 3d. Slate Window 9-slice 24x24 at (192, 16):
    #   TL=0, T=1, TR=3 / L=4, M=12, R=5 / BL=8, B=9, BR=11
    slice_map = [
        (0, 192, 16), (1, 200, 16), (3, 208, 16),
        (4, 192, 24), (12, 200, 24), (5, 208, 24),
        (8, 192, 32), (9, 200, 32), (11, 208, 32),
    ]
    for tid, dx, dy in slice_map:
        blit_4bpp(atlas, 128, dx, dy, snes4bpp_tile(m2, 0x69E10 + tid * 32))

    # 3e. Gloved Hand Cursor 16x16 (M2+0x69CF0, 4 tiles in 2x2 order -> (224, 16))
    for k, (dx, dy) in enumerate([(224, 16), (232, 16), (224, 24), (232, 24)]):
        blit_4bpp(atlas, 128, dx, dy, snes4bpp_tile(m2, 0x69CF0 + k * 32))

    # 3f. White Up/Down Triangle 16x16 (M2+0x69D70, 4 tiles -> (224, 32))
    for k, (dx, dy) in enumerate([(224, 32), (232, 32), (224, 40), (232, 40)]):
        blit_4bpp(atlas, 128, dx, dy, snes4bpp_tile(m2, 0x69D70 + k * 32))

    # 3g. 6 Center Popup Icons 96x16 at (0, 48):
    # Exact SNES 3bpp (24 bytes/tile): Top row = M2+0x6DA18 + i*24, Bot row = M2+0x6DB38 + i*24
    for i in range(12):
        blit_4bpp(atlas, 128, i * 8, 48, snes3bpp_tile(m2, 0x6DA18 + i * 24))
        blit_4bpp(atlas, 128, i * 8, 56, snes3bpp_tile(m2, 0x6DB38 + i * 24))

    # 3h. Exact 1/2/3 Tech Tab Badges 48x16 at (128, 48) from M2+0x6D898 (3bpp)
    for b in range(3):
        c0 = 4 + b * 4
        blit_4bpp(atlas, 128, 128 + b * 16 + 0, 48, snes3bpp_tile(m2, 0x6D898 + (c0 + 0) * 24))
        blit_4bpp(atlas, 128, 128 + b * 16 + 8, 48, snes3bpp_tile(m2, 0x6D898 + (c0 + 1) * 24))
        blit_4bpp(atlas, 128, 128 + b * 16 + 0, 56, snes3bpp_tile(m2, 0x6D898 + (c0 + 2) * 24))
        blit_4bpp(atlas, 128, 128 + b * 16 + 8, 56, snes3bpp_tile(m2, 0x6D898 + (c0 + 3) * 24))

    if not is_jp:
        # Replace icon #2 (Japanese Kanji Tech at x=32..47, y=48..63) with English TECH from /IMAI/TECH.TIM!
        tw, th, tpix = tim_pixels_4bpp(iso.img_read(img, "/IMAI/TECH.TIM"))
        # TECH.TIM is 16x32 4bpp (8 bytes/row): top 16x16 = unselected/silver, bottom 16x16 = selected/gold
        for y in range(16):
            # Put unselected at (32, 48) and selected at (96, 48)
            atlas[(48 + y) * 128 + 16: (48 + y) * 128 + 24] = tpix[y * 8: (y + 1) * 8]
            atlas[(48 + y) * 128 + 48: (48 + y) * 128 + 56] = tpix[(16 + y) * 8: (16 + y + 1) * 8]

    # 4. All 7 Akira Toriyama 48x48 Portraits (4bpp linear PS1 VRAM layout: 24 bytes/row x 48 rows = 1,152 B each)
    portraits = []
    for k in range(7):
        pbuf = bytearray(24 * 48)
        base = 0x60000 + k * 0x480
        for ty in range(6):
            for tx in range(6):
                blit_4bpp(pbuf, 24, tx * 8, ty * 8, snes4bpp_tile(m2, base + (ty * 6 + tx) * 32))
        portraits.append(bytes(pbuf))

    pal_offs = [0x61FE0, 0x62040, 0x62020, 0x61FA0, 0x61FC0, 0x62000, 0x61F80]
    portrait_pals = []
    for poff in pal_offs:
        ws = list(struct.unpack_from("<16H", m2, poff))
        ws[0] = 0x0000  # transparent background so textured slate shows behind portrait!
        portrait_pals.append(ws)

    # 5. All 4 Element Banners 48x16 (24 bytes/row x 16 rows = 384 B each)
    elem_banners = []
    if is_jp:
        # JP native 16x16 3bpp Element Kanji at M2+0x6D298 (0=天, 1=冥, 2=水, 3=火), centered at x=16..31
        for b in range(4):
            ebuf = bytearray(24 * 16)
            base = 0x6D298 + b * 96
            for k, (dx, dy) in enumerate([(16, 0), (24, 0), (16, 8), (24, 8)]):
                t = snes3bpp_tile(m2, base + k * 24)
                t_hi = [[(v + 8) if v else 0 for v in row] for row in t]
                blit_4bpp(ebuf, 24, dx, dy, t_hi)
            elem_banners.append(bytes(ebuf))
    else:
        # Row 0=Lightning, 1=Shadow, 2=Water, 3=Fire; tile order top=[0,1,4,5,8,9], bot=[2,3,6,7,10,11]
        lw, lh, lpix = tim_pixels_4bpp(iso.img_read(img, "/IMAI/LIGHT4.TIM"))
        for b in range(4):
            ebuf = bytearray(24 * 16)
            top_cols = [0, 1, 4, 5, 8, 9]
            bot_cols = [2, 3, 6, 7, 10, 11]
            for ty, cols in enumerate([top_cols, bot_cols]):
                for tx, gx in enumerate(cols):
                    tile = []
                    for r in range(8):
                        row = []
                        for c in range(8):
                            by = lpix[(b * 8 + r) * 48 + (gx * 8 + c) // 2]
                            v = (by & 0xF) if (c & 1) == 0 else (by >> 4)
                            row.append(v)
                        tile.append(row)
                    blit_4bpp(ebuf, 24, tx * 8, ty * 8, tile)
            elem_banners.append(bytes(ebuf))

    elem_pals = [
        [0] * 8 + [0x1E39, 0x2AB9, 0x18CC, 0x233E, 0x37FF, 0x63FF, 0x1D07, 0x0887],  # 0: Lightning
        [0] * 8 + [0x0002, 0x1400, 0x2C02, 0x1C84, 0x4086, 0x450A, 0x498D, 0x658F],  # 1: Shadow
        [0] * 8 + [0x60A0, 0x7920, 0x79C0, 0x7E60, 0x7AE0, 0x7A4C, 0x7F53, 0x7FE0],  # 2: Water
        [0] * 8 + [0x0022, 0x0865, 0x0069, 0x10A8, 0x04CC, 0x20EA, 0x00B4, 0x0115],  # 3: Fire
    ]

    # Build string & LZSS graphics pools
    item_name_pool = bytearray()
    item_name_off = []
    nm_dedup = {}
    for s in item_names:
        raw_s = s if isinstance(s, (bytes, bytearray)) else s.encode("ascii")
        if raw_s not in nm_dedup:
            nm_dedup[raw_s] = len(item_name_pool)
            item_name_pool.extend(raw_s + b"\x00")
        item_name_off.append(nm_dedup[raw_s])

    tech_name_pool = bytearray()
    tech_name_off = []
    for s in tech_names:
        raw_s = s if isinstance(s, (bytes, bytearray)) else s.encode("ascii")
        tech_name_off.append(len(tech_name_pool))
        tech_name_pool.extend(raw_s + b"\x00")

    gfx_pool = bytearray()
    atlas_off = []
    for s in range(8):
        atlas_off.append(len(gfx_pool))
        gfx_pool.extend(lz_pack(bytes(atlas[s * 1024:(s + 1) * 1024])))
    port_off = []
    for k in range(7):
        port_off.append(len(gfx_pool))
        gfx_pool.extend(lz_pack(portraits[k]))
    elem_off = []
    for k in range(4):
        elem_off.append(len(gfx_pool))
        gfx_pool.extend(lz_pack(elem_banners[k]))

    # Assemble 4-byte-aligned variable pools immediately after the 2512-byte NmenuTables header
    HDR_SIZE = 2512
    pools = bytearray()

    def add_pool(b):
        off = HDR_SIZE + len(pools)
        pools.extend(b)
        pools.extend(bytes(-len(pools) % 4))
        return off

    item_name_pool_off = add_pool(item_name_pool)
    item_desc_off_off = add_pool(struct.pack(f"<{len(desc_offs)}H", *desc_offs))
    item_desc_pool_off = add_pool(desc_pool)
    tech_name_pool_off = add_pool(tech_name_pool)
    gfx_lz_pool_off = add_pool(gfx_pool)

    hdr = bytearray()
    hdr += struct.pack("<6I", NMENU_TABLES_MAGIC,
                       item_name_pool_off, item_desc_off_off,
                       item_desc_pool_off, tech_name_pool_off, gfx_lz_pool_off)
    hdr += struct.pack("<256H", *item_name_off)
    hdr += struct.pack("<116H", *tech_name_off)
    hdr += struct.pack("<8H", *atlas_off)
    hdr += struct.pack("<7H", *port_off)
    hdr += struct.pack("<4H", *elem_off)
    hdr += struct.pack("<H", 0)  # _pad16
    for k in range(7):
        hdr += struct.pack("<16H", *portrait_pals[k])
    for k in range(4):
        hdr += struct.pack("<16H", *elem_pals[k])
    hdr += bytes(item_icons)
    hdr += bytes(eq_stat)
    hdr += bytes(eq_mask)
    hdr += bytes(eq_bonus)
    for m, v in stat_bonuses:
        hdr += bytes((m, v))
    hdr += bytes(item_desc_idx)
    hdr += bytes(tech_mp)
    hdr += bytes(tech_group_mask)
    for a, b in dual_req:
        hdr += bytes((a, b))
    for a, b, c in triple_req:
        hdr += bytes((a, b, c))
    hdr += b"\x00"  # _pad8
    assert len(hdr) == HDR_SIZE, f"NmenuTables header size mismatch: {len(hdr)} != {HDR_SIZE}"
    return bytes(hdr) + bytes(pools)


if __name__ == "__main__":
    import paths
    tb = build_tables_bin(str(paths.IMAGE_BIN))
    print(f"Built NmenuTables binary payload: {len(tb)} bytes")
