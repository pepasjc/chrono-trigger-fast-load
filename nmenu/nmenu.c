/* Resident Native PS1 Pause Menu (NMENU) for Chrono Trigger (SLUS-01363).
 * Visually faithful to the original Chrono Trigger SNES/PS1 menu using
 * original disc graphics (portraits, element banners, 8x8 font, marble/slate
 * tiles, equipment icons, gloved hand cursor, and center popup bar).
 *
 * Lives at 0x801E0000..0x801EC000 (verified untouched by KOK, KAZ, and EXE).
 * Stashes 16 KB of VRAM ({960, 384, 64, 128}) to 0x801F5800 during menu and
 * restores it verbatim on close -> 0 VRAM corruption, 0 CD reads, 0 black frames.
 *
 * Return values:
 *   0 = close menu and resume live KOK/KAZ immediately
 *   1 = fall back to original TOSE MENU.BIN (Memory Card Save / Original UI)
 * When Order changed the party leader in a town, closing also requests a
 * same-map reload at the leader's tile (what the original menu's close does),
 * so the field reloads the new leader's sprite. On the world map it returns
 *   2 = leader changed: run KAZ's original pause path without MENU.BIN (start.S),
 *       whose re-setup loads the new leader's world-map graphics.
 */
#include <stdint.h>

typedef uint8_t  u8;
typedef uint16_t u16;
typedef uint32_t u32;

/* Runtime-appended Chrono Trigger tables & LZ-packed menu assets (built from
 * the user's own disc by tools/nmenu_data.py and concatenated directly after
 * nmenu_code.bin at __nmenu_tables). Zero game assets live in nmenu_code.bin. */
typedef struct {
    u32 magic;               /* 0x4E4D5442 "NMTB" */
    u32 item_name_pool_off;
    u32 item_desc_off_off;
    u32 item_desc_pool_off;
    u32 tech_name_pool_off;
    u32 gfx_lz_pool_off;
    u16 item_name_off[256];
    u16 tech_name_off[116];
    u16 atlas_lz_off[8];
    u16 port_lz_off[7];
    u16 elem_lz_off[4];
    u16 _pad16;
    u16 portrait_pal[7][16];
    u16 elem_pal[4][16];
    u8  item_icons[256];
    u8  eq_stat[189];
    u8  eq_mask[189];
    u8  eq_bonus[189];
    u8  stat_bonus[22][2];
    u8  item_desc_idx[256];
    u8  tech_mp[56];
    u8  tech_group_mask[37];
    u8  dual_req[45][2];
    u8  triple_req[15][3];
    u8  _pad8;
} NmenuTables;

_Static_assert(sizeof(NmenuTables) == 2512, "NmenuTables layout mismatch");

extern const NmenuTables __nmenu_tables;

#define NT              (&__nmenu_tables)
#define NT_BASE         ((const u8 *)NT)
#define ITEM_NAME_OFF   (NT->item_name_off)
#define ITEM_NAME_POOL  ((const char *)(NT_BASE + NT->item_name_pool_off))
#define ITEM_ICONS      (NT->item_icons)
#define EQ_STAT         (NT->eq_stat)
#define EQ_MASK         (NT->eq_mask)
#define EQ_BONUS        (NT->eq_bonus)
#define STAT_BONUS      (NT->stat_bonus)
#define ITEM_DESC_IDX   (NT->item_desc_idx)
#define ITEM_DESC_OFF   ((const u16 *)(NT_BASE + NT->item_desc_off_off))
#define ITEM_DESC_POOL  ((const char *)(NT_BASE + NT->item_desc_pool_off))
#define TECH_NAME_OFF   (NT->tech_name_off)
#define TECH_NAME_POOL  ((const char *)(NT_BASE + NT->tech_name_pool_off))
#define TECH_MP         (NT->tech_mp)
#define TECH_GROUP_MASK (NT->tech_group_mask)
#define DUAL_REQ        (NT->dual_req)
#define TRIPLE_REQ      (NT->triple_req)
#define ATLAS_LZ_OFF    (NT->atlas_lz_off)
#define PORT_LZ_OFF     (NT->port_lz_off)
#define ELEM_LZ_OFF     (NT->elem_lz_off)
#define GFX_LZ_POOL     (NT_BASE + NT->gfx_lz_pool_off)
#define PORTRAIT_PAL    (NT->portrait_pal)
#define ELEM_PAL        (NT->elem_pal)

typedef struct {
    short x, y, w, h;
} RECT;

#define PAD_SELECT   0x0001u
#define PAD_START    0x0008u
#define PAD_UP       0x0010u
#define PAD_RIGHT    0x0020u
#define PAD_DOWN     0x0040u
#define PAD_LEFT     0x0080u
#define PAD_L2       0x0100u
#define PAD_R2       0x0200u
#define PAD_L1       0x0400u
#define PAD_R1       0x0800u
#define PAD_TRIANGLE 0x1000u
#define PAD_CIRCLE   0x2000u
#define PAD_CROSS    0x4000u
#define PAD_SQUARE   0x8000u

#include "nmenu_lang.h"

/* PS1 Hardware GPU */
#define GPU_GP0 (*(volatile u32 *)0x1F801810u)
#define GPU_GP1 (*(volatile u32 *)0x1F801814u)

/* 8 KB VRAM stash uses 100% VRAM-to-VRAM MoveImage into 4 verified-free 64x16
 * VRAM tiles (vpool[16..19]): ZERO Main RAM used above 0x801EF7FF, strictly
 * disjoint from Chrono Trigger's entire SPU/BGM engine (0x801EC000..0x801FA9FF)! */
#define ITEM_NAME(i)   (ITEM_NAME_POOL + ITEM_NAME_OFF[(i)])
#define TECH_NAME(i)   (TECH_NAME_POOL + TECH_NAME_OFF[(i)])

/* Chrono Trigger SNES WRAM in PS1 RAM */
#define WRAM2(off) ((volatile u8 *)(0x8001E000u + (off)))
#define WRAM0(off) ((volatile u8 *)(0x8002E000u + (off)))

#define INV_ID     WRAM2(0x2400)
#define INV_QTY    WRAM2(0x2500)
#define CHAR_BASE  WRAM2(0x2600)
#define TECH_LV    WRAM2(0x2830)
#define DUAL_BITS  WRAM2(0x283E)
#define TRIPLE_BITS WRAM2(0x284D)
#define PARTY_SLOT WRAM2(0x2980)
#define CFG_MUSIC  WRAM2(0x298F) /* 2-bit music echo mode (0=SNES,1=WARM,2=DRY,3=PSX), saved on MC */
#define CFG_FLAGS  WRAM2(0x2990)
#define CFG_MSG    WRAM2(0x2991)

typedef struct {
    short orig_l, orig_r;
    u8    applied;
    u8    has_depth;
    u8    pad[2];
    void (*sync_fn)(void);
} MusicState;
#define MUSIC_ST ((volatile MusicState *)0x800341B0u)
#define CHAR_NAMES WRAM2(0x2C23)
#define GOLD_PTR   WRAM2(0x2C53)
#define PLAY_TIME  WRAM0(0x0400) /* [frames, sec, min_lo, min_hi, hr_lo, hr_hi] */

/* Authentic Chrono Trigger resident SPU sound effects (direct SLUS 0x8003E80C) */
static void play_sfx(u8 cmd, u8 id)
{
    *(volatile u8 *)0x8002FE00u = cmd;
    *(volatile u8 *)0x8002FE01u = id;
    *(volatile u8 *)0x8002FE02u = 0x80u;
    slus_sound_cmd();
}

#define SFX_CLICK() play_sfx(0x18u, 0x00u)
#define SFX_BUZZ()  play_sfx(0x18u, 0x01u)
#define SFX_EQUIP() play_sfx(0x18u, 0x55u)
#define SFX_HEAL()  play_sfx(0x19u, 0x8Au)

/* Exact Chrono Trigger Save Point & World Map Save/Shelter eligibility check */
static int can_save_or_shelter(int is_worldmap)
{
    if (!is_worldmap && !((*(volatile u8 *)0x800101CFu) & 0x80u))
        return 0;
    if ((*(volatile u8 *)0x8002E294u | *(volatile u8 *)0x8002E299u | *(volatile u8 *)0x8002E29Eu) & 0x40u)
        return 0;
    return 1;
}

/* VRAM Texture Atlas at (960, 384), 64x64 halfwords = 256x64 4bpp = 8 KB.
 * Texpage (960, 256) 4bpp -> v = y - 256 = 128..191:
 *   v=128..191 : UI_ATLAS_4BPP (256x64), with 1/2/3 badges at (128..175, 48..63)
 *   x=1008 (clut_x = 63), y=432..447 : 16 CLUT rows packed inside the same 8 KB slot!
 */
#define ATLAS_VX 960
#define ATLAS_VY 384
#define CLUT_VX  1008
#define CLUT_VY  432

/* Screen modes matching authentic Chrono Trigger pause menu */
enum {
    SCR_MAIN = 0,   /* Center 6-icon popup over party/status screen */
    SCR_EQUIP,      /* Character select -> gear slot -> item pick */
    SCR_ITEM,       /* Use/Move inventory list -> party target */
    SCR_TECH,       /* Party list + Single Techs -> heal target */
    SCR_CFG,        /* Authentic Chrono Trigger Config screen */
    SCR_ORDER       /* Swap party slots 0/1/2 on left boxes */
};

/* Character -> Element banner index in ELEM_4BPP (0=Light,1=Shadow,2=Water,3=Fire, -1=None)
 * Matches retail MENU.BIN: Crono=Light, Marle=Water, Lucca=Fire, Robo=None, Frog=Water, Ayla=None, Magus=Shadow. */
static const int CHAR_ELEM[7] = { 0, 2, 3, -1, 2, -1, 1 };

void *memcpy(void *dst, const void *src, unsigned n)
{
    u8 *d = (u8 *)dst;
    const u8 *s = (const u8 *)src;
    while (n--) *d++ = *s++;
    return dst;
}

static inline u16 read_pad(void)
{
    u16 w = (u16)(~LIBPAD);
    return (u16)((w >> 8) | (w << 8));
}

/* ---- PS1 GPU Helpers ---- */
static inline void gpu_wait(void)
{
    while (!(GPU_GP1 & 0x04000000u))
        ;
}

static inline void gp0(u32 w)
{
    GPU_GP0 = w;
}

static inline u32 clut_attr(int pal)
{
    return (((u32)(CLUT_VY + pal) << 6) | (CLUT_VX >> 4)) << 16;
}

static void draw_rect(int x, int y, int w, int h, u32 bgr)
{
    gpu_wait();
    gp0(0x60000000u | (bgr & 0xFFFFFFu));
    gp0(((u32)(y & 0xFFFF) << 16) | (u32)(x & 0xFFFF));
    gp0(((u32)(h & 0xFFFF) << 16) | (u32)(w & 0xFFFF));
}

/* Textured rectangle (raw, no shade) */
static void draw_spr(int x, int y, int w, int h, int u, int v, int pal)
{
    gpu_wait();
    gp0(0x65808080u); /* SPRT raw texture */
    gp0(((u32)(y & 0xFFFF) << 16) | (u32)(x & 0xFFFF));
    gp0(clut_attr(pal) | ((u32)(v & 0xFF) << 8) | (u32)(u & 0xFF));
    gp0(((u32)(h & 0xFFFF) << 16) | (u32)(w & 0xFFFF));
}

/* Gouraud-shaded textured quad (used for authentic CT vertical window shading & flips) */
static void draw_gt4(int x, int y, int w, int h, int u0, int v0, int u1, int v1,
                     int pal, u32 c_top, u32 c_bot)
{
    u32 tpage = 0x001Fu << 16; /* Texpage (960, 256) 4bpp */
    int x1 = x + w, y1 = y + h;
    gpu_wait();
    gp0(0x3C000000u | (c_top & 0xFFFFFFu));
    gp0(((u32)(y  & 0xFFFF) << 16) | (u32)(x  & 0xFFFF));
    gp0(clut_attr(pal) | ((u32)(v0 & 0xFF) << 8) | (u32)(u0 & 0xFF));
    gp0(c_top & 0xFFFFFFu);
    gp0(((u32)(y  & 0xFFFF) << 16) | (u32)(x1 & 0xFFFF));
    gp0(tpage | ((u32)(v0 & 0xFF) << 8) | (u32)(u1 & 0xFF));
    gp0(c_bot & 0xFFFFFFu);
    gp0(((u32)(y1 & 0xFFFF) << 16) | (u32)(x  & 0xFFFF));
    gp0(((u32)(v1 & 0xFF) << 8) | (u32)(u0 & 0xFF));
    gp0(c_bot & 0xFFFFFFu);
    gp0(((u32)(y1 & 0xFFFF) << 16) | (u32)(x1 & 0xFFFF));
    gp0(((u32)(v1 & 0xFF) << 8) | (u32)(u1 & 0xFF));
}

/* Draw authentic 16x16 tiled beige marble wallpaper over 256x224 */
static void draw_marble_bg(void)
{
    int x, y;
    for (y = 0; y < 224; y += 16)
        for (x = 0; x < 256; x += 16)
            draw_spr(x, y, 16, 16, 176, 128 + 16, CLUT_MARBLE);
}

/* Draw authentic Chrono Trigger textured slate window with beveled 9-slice
 * border and authentic vertical gradient shading (matches SNES/PS1 HDMA). */
static void draw_ct_win(int x, int y, int w, int h, int active)
{
    int pal = active ? CLUT_SLATE_HI : CLUT_SLATE_LO;
    int tx, ty;
    int top_b = active ? 0xD0 : 0xB8;
    int bot_b = active ? 0x10 : 0x24;
    int span  = top_b - bot_b;

    /* Tiled soft slate interior (tiles 12..15 at atlas 176,32) with HDMA-style gradient */
    for (ty = 8; ty < h - 8; ty += 16) {
        int rh = (ty + 16 <= h - 8) ? 16 : (h - 8 - ty);
        int b0 = top_b - ((ty * span) / h);
        int b1 = top_b - (((ty + rh) * span) / h);
        u32 c0 = ((u32)b0 << 16) | ((u32)b0 << 8) | (u32)b0;
        u32 c1 = ((u32)b1 << 16) | ((u32)b1 << 8) | (u32)b1;
        for (tx = 8; tx < w - 8; tx += 16) {
            int rw = (tx + 16 <= w - 8) ? 16 : (w - 8 - tx);
            draw_gt4(x + tx, y + ty, rw, rh,
                     176, 128 + 32, 176 + rw, 128 + 32 + rh,
                     pal, c0, c1);
        }
    }

    /* Top & Bottom beveled edges */
    {
        u32 ct = ((u32)top_b << 16) | ((u32)top_b << 8) | (u32)top_b;
        int bt_b = bot_b + 0x24;
        u32 cb = ((u32)bt_b << 16) | ((u32)bt_b << 8) | (u32)bt_b;
        for (tx = 8; tx < w - 8; tx += 8) {
            draw_gt4(x + tx, y, 8, 8, 200, 128 + 16, 208, 128 + 24, pal, ct, ct);
            draw_gt4(x + tx, y + h - 8, 8, 8, 200, 128 + 32, 208, 128 + 40, pal, cb, cb);
        }
        /* Left & Right beveled edges */
        for (ty = 8; ty < h - 8; ty += 8) {
            int b0 = top_b - ((ty * (top_b - bt_b)) / h);
            int b1 = top_b - (((ty + 8) * (top_b - bt_b)) / h);
            u32 c0 = ((u32)b0 << 16) | ((u32)b0 << 8) | (u32)b0;
            u32 c1 = ((u32)b1 << 16) | ((u32)b1 << 8) | (u32)b1;
            draw_gt4(x, y + ty, 8, 8, 192, 128 + 24, 200, 128 + 32, pal, c0, c1);
            draw_gt4(x + w - 8, y + ty, 8, 8, 208, 128 + 24, 216, 128 + 32, pal, c0, c1);
        }
        /* 4 Corners */
        draw_gt4(x, y, 8, 8, 192, 128 + 16, 200, 128 + 24, pal, ct, ct);
        draw_gt4(x + w - 8, y, 8, 8, 208, 128 + 16, 216, 128 + 24, pal, ct, ct);
        draw_gt4(x, y + h - 8, 8, 8, 192, 128 + 32, 200, 128 + 40, pal, cb, cb);
        draw_gt4(x + w - 8, y + h - 8, 8, 8, 208, 128 + 32, 216, 128 + 40, pal, cb, cb);
    }
}

#ifndef REGION_JP
/* Draw exact Chrono Trigger 8x8 glyph from /IMAI/8X8E.TIM!
 * Row 0 (0..15):  A..P
 * Row 1 (16..31): Q..Z a..f
 * Row 2 (32..47): g..v
 * Row 3 (48..63): w..z 0..9 ! ?
 * Row 4 (64..79): / : " ' - . , .. ; & + ( ) % ~ *
 */
static int map_ct_glyph(int ch)
{
    if (ch >= 'A' && ch <= 'Z') return ch - 'A';
    if (ch >= 'a' && ch <= 'z') return 26 + (ch - 'a');
    if (ch >= '0' && ch <= '9') return 52 + (ch - '0');
    switch (ch) {
    case '!': return 62;
    case '?': return 63;
    case '/': return 64;
    case ':': return 65;
    case '"': return 66;
    case '\'': return 67;
    case '-': return 68;
    case '.': return 69;
    case ',': return 70;
    case ';': return 72;
    case '&': return 73;
    case '+': return 74;
    case '(': return 75;
    case ')': return 76;
    case '%': return 77;
    case '~': return 78;
    case '*': return 79;
    default:  return -1;
    }
}
#endif

static void draw_glyph(int x, int y, int gidx, int pal)
{
    int u = (gidx & 15) * 8;
    int v = 128 + (gidx >> 4) * 8;
    gpu_wait();
    gp0(0x75808080u); /* 8x8 raw SPRT_8 */
    gp0(((u32)(y & 0xFFFF) << 16) | (u32)(x & 0xFFFF));
    gp0(clut_attr(pal) | ((u32)v << 8) | (u32)u);
}

/* Draw 8x8 equipment/shield/star icon (idx 0..15 at v=128+40) */
static void draw_icon8(int x, int y, int idx, int pal)
{
    int u = (idx & 15) * 8;
    int v = 128 + 40;
    gpu_wait();
    gp0(0x75808080u);
    gp0(((u32)(y & 0xFFFF) << 16) | (u32)(x & 0xFFFF));
    gp0(clut_attr(pal) | ((u32)v << 8) | (u32)u);
}

#ifdef REGION_JP
static void draw_jp_tile(int x, int y, int tid, int pal)
{
    if (tid < 0 || tid >= 160)
        return;
    if (tid >= 80) {
        tid -= 80;
        pal += 4;
    }
    draw_glyph(x, y, tid, pal);
}

static void draw_str(int x, int y, const char *s, int pal)
{
    while (*s) {
        u8 c = (u8)*s++;
        if (c == (u8)'*') {
            draw_icon8(x, y, 15, pal);
        } else if (c >= (u8)'0' && c <= (u8)'9') {
            draw_jp_tile(x, y, 3 + (c - (u8)'0'), pal);
        } else if (c == (u8)':') {
            draw_jp_tile(x, y, 144, pal);
        } else if (c == (u8)'+') {
            draw_jp_tile(x, y, 145, pal);
        } else if (c == 0x11u) {
            draw_jp_tile(x, y, 146, pal);
        } else if (c == (u8)'.') {
            draw_jp_tile(x, y, 147, pal);
        } else if (c == (u8)'%') {
            draw_jp_tile(x, y, 148, pal);
        } else if (c == 0x12u) {
            draw_jp_tile(x, y, 149, pal);
        } else if (c == 0x13u) {
            draw_jp_tile(x, y, 150, pal);
        } else if (c == (u8)'/') {
            draw_jp_tile(x, y, 0xCD - 0x50, pal);
        } else if (c == (u8)'-') {
            draw_jp_tile(x, y, 0xC5 - 0x50, pal);
        } else if (c == (u8)' ' || c == 0xFFu) {
            /* space */
        } else if (c >= 0x40u && c <= 0x68u) {
            draw_jp_tile(x, y - 8, 1, pal);
            draw_jp_tile(x, y, (int)(c + 0x20u) - 0x50, pal);
        } else if (c >= 0x69u && c <= 0x72u) {
            draw_jp_tile(x, y - 8, 2, pal);
            draw_jp_tile(x, y, (int)(c - 0x09u) - 0x50, pal);
        } else if (c >= 0x73u && c <= 0xFEu) {
            draw_jp_tile(x, y, (int)(c - 0x20u) - 0x50, pal);
        }
        x += 8;
    }
}
#else
static void draw_str(int x, int y, const char *s, int pal)
{
    while (*s) {
        if (*s == '*') {
            draw_icon8(x, y, 15, pal); /* authentic CT 5-point magic star */
        } else {
            int g = map_ct_glyph((u8)*s);
            if (g >= 0)
                draw_glyph(x, y, g, pal);
        }
        x += 8;
        s++;
    }
}
#endif

static void fmt_num(char *buf, int v)
{
    char tmp[12];
    int n = 0, neg = 0, i = 0;
    if (v < 0) { neg = 1; v = -v; }
    if (v == 0) tmp[n++] = '0';
    while (v > 0) { tmp[n++] = (char)('0' + (v % 10)); v /= 10; }
    if (neg) buf[i++] = '-';
    while (n > 0) buf[i++] = tmp[--n];
    buf[i] = 0;
}

static void draw_num_r(int rx, int y, int v, int pal)
{
    char b[12];
    int len = 0;
    fmt_num(b, v);
    while (b[len]) len++;
    draw_str(rx - len * 8, y, b, pal);
}

static void draw_hand(int x, int y)
{
    draw_spr(x, y, 16, 16, 224, 128 + 16, CLUT_HAND);
}

static void lz_unpack(u8 *dst, const u8 *src, int raw_len)
{
    int o = 0;
    while (o < raw_len) {
        u8 fl = *src++;
        int b;
        for (b = 0; b < 8 && o < raw_len; b++) {
            if (fl & (1u << b)) {
                u8 b0 = *src++;
                u8 b1 = *src++;
                int dist = (((int)(b0 & 0xF0u)) << 4) | b1;
                int len = (b0 & 0x0Fu) + 3;
                while (len-- > 0 && o < raw_len) {
                    dst[o] = dst[o - dist];
                    o++;
                }
            } else {
                dst[o++] = *src++;
            }
        }
    }
}

/* Upload static UI atlas + 14 CLUT palettes to stashed 8 KB VRAM slot */
static void upload_static_assets(void)
{
#ifdef REGION_JP
    #define B0_ROW(c1,c2,c3) { 0,c1,c2,c3, 0,c1,c2,c3, 0,c1,c2,c3, 0,c1,c2,c3 }
    #define B1_ROW(c1,c2,c3) { 0,0,0,0, c1,c1,c1,c1, c2,c2,c2,c2, c3,c3,c3,c3 }
    static const u16 base_cluts[16][16] = {
        /* 0..3: Bank 0 (lo 2 bits) WHITE, YEL, DIM, GREEN */
        B0_ROW(0x1483, 0x4A51, 0x7FFF),
        B0_ROW(0x0421, 0x02B5, 0x03FF),
        B0_ROW(0x0841, 0x2528, 0x3DEF),
        B0_ROW(0x0421, 0x1A64, 0x2FE8),
        /* 4..7: Bank 1 (hi 2 bits) WHITE, YEL, DIM, GREEN */
        B1_ROW(0x1483, 0x4A51, 0x7FFF),
        B1_ROW(0x0421, 0x02B5, 0x03FF),
        B1_ROW(0x0841, 0x2528, 0x3DEF),
        B1_ROW(0x0421, 0x1A64, 0x2FE8),
        /* 8: MARBLE */
        { 0x0000, 0x5B3A, 0x5719, 0x52D7, 0x4A74, 0x4632, 0x3DF0, 0x316C, 0,0,0,0, 0,0,0,0 },
        /* 9: SLATE_HI */
        { 0x0000, 0x73FF, 0x39CD, 0x316B, 0x2507, 0x20E6, 0x1CC5, 0x0843, 0,0,0,0, 0,0,0,0 },
        /* 10: SLATE_LO */
        { 0x0000, 0x39EF, 0x1CE6, 0x18A5, 0x1083, 0x1063, 0x0C62, 0x0421, 0,0,0,0, 0,0,0,0 },
        /* 11: POP_OFF */
        { 0x0000, 0x1463, 0x20C6, 0x2929, 0x39AD, 0x4610, 0x5A95, 0x6B39, 0,0,0,0, 0,0,0,0 },
        /* 12: POP_ON */
        { 0x0000, 0x2108, 0x192E, 0x4E4B, 0x0D13, 0x367C, 0x4F5F, 0x67FF, 0,0,0,0, 0,0,0,0 },
        /* 13: HAND */
        { 0,0,0,0, 0,0,0,0, 0,0,0,0, 0, 0x7FFF, 0x318D, 0x14A5 },
        /* 14: PORTRAIT (dynamic) */
        { 0 },
        /* 15: ELEM (dynamic) */
        { 0 }
    };
    #undef B0_ROW
    #undef B1_ROW
    const int ncluts = 16;
#else
    static const u16 base_cluts[14][16] = {
        /* 0: FONT_WHITE (exact MENU.BIN VRAM y=224[0..3]) */
        { 0x0000, 0x1483, 0x4A51, 0x7FFF, 0,0,0,0, 0,0,0,0, 0,0,0,0 },
        /* 1: FONT_YEL (authentic CT usable-item bright yellow!) */
        { 0x0000, 0x0421, 0x02B5, 0x03FF, 0,0,0,0, 0,0,0,0, 0,0,0,0 },
        /* 2: FONT_DIM (exact MENU.BIN VRAM y=228[0..3]) */
        { 0x0000, 0x0841, 0x2528, 0x3DEF, 0,0,0,0, 0,0,0,0, 0,0,0,0 },
        /* 3: FONT_GREEN (equip stat UP) */
        { 0x0000, 0x0421, 0x1A64, 0x2FE8, 0,0,0,0, 0,0,0,0, 0,0,0,0 },
        /* 4: FONT_RED (equip stat DOWN) */
        { 0x0000, 0x0421, 0x10B0, 0x255F, 0,0,0,0, 0,0,0,0, 0,0,0,0 },
        /* 5: MARBLE (exact MENU.BIN VRAM y=231[8..15]) */
        { 0x0000, 0x5B3A, 0x5719, 0x52D7, 0x4A74, 0x4632, 0x3DF0, 0x316C, 0,0,0,0, 0,0,0,0 },
        /* 6: SLATE_HI (exact MENU.BIN VRAM y=224[8..15] cool steel-blue!) */
        { 0x0000, 0x73FF, 0x39CD, 0x316B, 0x2507, 0x20E6, 0x1CC5, 0x0843, 0,0,0,0, 0,0,0,0 },
        /* 7: SLATE_LO (exact MENU.BIN VRAM y=228[8..15] dim steel-slate!) */
        { 0x0000, 0x39EF, 0x1CE6, 0x18A5, 0x1083, 0x1063, 0x0C62, 0x0421, 0,0,0,0, 0,0,0,0 },
        /* 8: POP_OFF (exact MENU.BIN VRAM y=232[0..7] unselected silver!) */
        { 0x0000, 0x1463, 0x20C6, 0x2929, 0x39AD, 0x4610, 0x5A95, 0x6B39, 0,0,0,0, 0,0,0,0 },
        /* 9: POP_ON (exact MENU.BIN VRAM y=232[8..15] selected warm gold/skin!) */
        { 0x0000, 0x2108, 0x192E, 0x4E4B, 0x0D13, 0x367C, 0x4F5F, 0x67FF, 0,0,0,0, 0,0,0,0 },
        /* 10: HAND + white triangles (exact MENU.BIN VRAM y=239[13..15]!) */
        { 0,0,0,0, 0,0,0,0, 0,0,0,0, 0, 0x7FFF, 0x318D, 0x14A5 },
        /* 11: PORTRAIT (overwritten dynamically per character) */
        { 0 },
        /* 12: ELEM (overwritten dynamically per character) */
        { 0 },
        /* 13: TECH_ICON (exact MENU.BIN VRAM y=232[0..15]: 0..7=silver off, 8..15=gold on!) */
        { 0x0000, 0x1463, 0x20C6, 0x2929, 0x39AD, 0x4610, 0x5A95, 0x6B39,
          0x0000, 0x2108, 0x192E, 0x4E4B, 0x0D13, 0x367C, 0x4F5F, 0x67FF }
    };
    const int ncluts = 14;
#endif
    u32 tmp[288];
    RECT r;
    int s;

    for (s = 0; s < 8; s++) {
        lz_unpack((u8 *)tmp, GFX_LZ_POOL + ATLAS_LZ_OFF[s], 1024);
        r.x = ATLAS_VX; r.y = (short)(ATLAS_VY + s * 8); r.w = 64; r.h = 8;
        orig_LoadImage(&r, tmp);
        DrawSync(0);
    }

    r.x = CLUT_VX; r.y = CLUT_VY; r.w = 16; r.h = (short)ncluts;
    orig_LoadImage(&r, (u32 *)base_cluts);
    DrawSync(0);
}

/* Dynamically upload active character's 48x48 portrait & 48x16 Element banner */
static void upload_char_gfx(int cid)
{
    u32 tmp[288];
    RECT r;
    int el = CHAR_ELEM[cid];

    DrawSync(0);
    /* Portrait at VRAM (960 + 32, 384), 12x48 hw = 48x48 4bpp */
    lz_unpack((u8 *)tmp, GFX_LZ_POOL + PORT_LZ_OFF[cid], 1152);
    r.x = ATLAS_VX + 32; r.y = ATLAS_VY; r.w = 12; r.h = 48;
    orig_LoadImage(&r, tmp);
    DrawSync(0);
    r.x = CLUT_VX; r.y = CLUT_VY + CLUT_PORTRAIT; r.w = 16; r.h = 1;
    orig_LoadImage(&r, (u32 *)PORTRAIT_PAL[cid]);
    DrawSync(0);

    /* Element banner at VRAM (960 + 44, 384), 12x16 hw = 48x16 4bpp */
    if (el >= 0) {
        lz_unpack((u8 *)tmp, GFX_LZ_POOL + ELEM_LZ_OFF[el], 384);
        r.x = ATLAS_VX + 44; r.y = ATLAS_VY; r.w = 12; r.h = 16;
        orig_LoadImage(&r, tmp);
        DrawSync(0);
        r.x = CLUT_VX; r.y = CLUT_VY + CLUT_ELEM; r.w = 16; r.h = 1;
        orig_LoadImage(&r, (u32 *)ELEM_PAL[el]);
        DrawSync(0);
    }
    GPU_GP1 = 0x04000000u; /* back to direct CPU GP0 mode */
}

/* ---- Chrono Trigger WRAM Helpers ---- */
static inline volatile u8 *cptr(int cid) { return CHAR_BASE + cid * 0x50; }
static inline u16 rd16(volatile u8 *p) { return (u16)(p[0] | ((u16)p[1] << 8)); }
static inline void wr16(volatile u8 *p, u16 v) { p[0] = (u8)v; p[1] = (u8)(v >> 8); }
static inline u32 rd24(volatile u8 *p) { return (u32)p[0] | ((u32)p[1] << 8) | ((u32)p[2] << 16); }

static void get_char_name(int cid, char *out)
{
    volatile u8 *p = CHAR_NAMES + cid * 6;
    int i, n = 0;
    for (i = 0; i < 6; i++) {
        u8 b = p[i];
        if (b == 0 || b == 0xFF) break;
#ifdef REGION_JP
        out[n++] = (char)b;
#else
        if (b >= 0x80 && b <= 0x99) out[n++] = (char)('A' + (b - 0x80));
        else if (b >= 0x9A && b <= 0xB3) out[n++] = (char)('a' + (b - 0x9A));
        else if (b >= 0xB4 && b <= 0xBD) out[n++] = (char)('0' + (b - 0xB4));
        else out[n++] = ' ';
#endif
    }
    out[n] = 0;
}

static int party_count(void)
{
    int n = 0, i;
    for (i = 0; i < 3; i++)
        if (PARTY_SLOT[i] < 7)
            n++;
    return n;
}

static void inv_add(u8 id, int delta)
{
    int i;
    if (id == 0) return;
    for (i = 0; i < 256; i++) {
        if (INV_ID[i] == id) {
            int q = (int)INV_QTY[i] + delta;
            if (q <= 0) { INV_ID[i] = 0; INV_QTY[i] = 0; }
            else { INV_QTY[i] = (u8)(q > 99 ? 99 : q); }
            return;
        }
    }
    if (delta > 0) {
        for (i = 0; i < 256; i++) {
            if (INV_ID[i] == 0) {
                INV_ID[i] = id;
                INV_QTY[i] = (u8)(delta > 99 ? 99 : delta);
                return;
            }
        }
    }
}

/* 1 if one more `id` fits in the inventory, counting the slot `freeing`
 * (the item about to be equipped) releases when its last copy leaves. */
static int inv_room(u8 id, u8 freeing)
{
    int i;
    for (i = 0; i < 256; i++)
        if (INV_ID[i] == id)
            return INV_QTY[i] < 99;
    for (i = 0; i < 256; i++)
        if (INV_ID[i] == 0 || (freeing && INV_ID[i] == freeing && INV_QTY[i] == 1))
            return 1;
    return 0;
}

typedef struct {
    int pwr, stam, spd, mag, hit, ev, mdef;
    int atk, def, maxhp;
} CalcStats;

static void apply_bonus(CalcStats *s, u8 bn)
{
    u8 mask, val;
    if (bn == 0 || bn >= 22) return;
    mask = STAT_BONUS[bn][0];
    val  = STAT_BONUS[bn][1];
    if (mask & 0x80) s->pwr  += val;
    if (mask & 0x40) s->spd  += val;
    if (mask & 0x20) s->stam += val;
    if (mask & 0x10) s->hit  += val;
    if (mask & 0x08) s->ev   += val;
    if (mask & 0x04) s->mag  += val;
    if (mask & 0x02) s->mdef += val;
}

static void calc_char_stats(int cid, u8 wpn, u8 hlm, u8 arm, u8 acc, CalcStats *s, int commit)
{
    volatile u8 *c = cptr(cid);
    int watk, adef, hdef, base_mhp, lv;

    s->pwr  = c[0x0B];
    s->stam = c[0x0C];
    s->spd  = c[0x0D];
    s->mag  = c[0x0E];
    s->hit  = c[0x0F];
    s->ev   = c[0x10];
    s->mdef = c[0x11];
    lv      = c[0x12];
    base_mhp = rd16(c + 0x05);

    if (wpn < 0x5B) apply_bonus(s, EQ_BONUS[wpn]);
    if (hlm >= 0x7C && hlm < 0x95) apply_bonus(s, EQ_BONUS[hlm]);
    if (arm >= 0x5B && arm < 0x7C) apply_bonus(s, EQ_BONUS[arm]);
    if (acc >= 0x95 && acc < 0xBD) apply_bonus(s, EQ_BONUS[acc]);

    if (s->pwr  > 99) s->pwr  = 99;
    if (s->stam > 99) s->stam = 99;
    if (s->spd  > 16) s->spd  = 16;
    if (s->mag  > 99) s->mag  = 99;
    if (s->hit  > 99) s->hit  = 99;
    if (s->ev   > 99) s->ev   = 99;
    if (s->mdef > 99) s->mdef = 99;

    watk = (wpn < 0x5B) ? EQ_STAT[wpn] : 0;
    adef = (arm >= 0x5B && arm < 0x7C) ? EQ_STAT[arm] : 0;
    hdef = (hlm >= 0x7C && hlm < 0x95) ? EQ_STAT[hlm] : 0;

    if (cid == 1 || cid == 2)
        s->atk = ((s->hit + watk) * 2) / 3;
    else if (cid == 5)
        s->atk = (s->pwr * 7 + (lv * lv * 4) / 43) / 4;
    else
        s->atk = (s->pwr * 12 + watk * 5) / 9;
    if (s->atk > 255) s->atk = 255;
    if (s->atk < 0) s->atk = 0;

    s->def = s->stam + adef + hdef;
    if (s->def > 255) s->def = 255;

    s->maxhp = base_mhp;
    if (acc >= 0x95 && acc < 0xBD) {
        if (EQ_STAT[acc] == 2) s->maxhp = (base_mhp * 5) / 4;
        else if (EQ_STAT[acc] == 5) s->maxhp = (base_mhp * 3) / 2;
    }
    if (s->maxhp > 999) s->maxhp = 999;

    if (commit) {
        c[0x27] = hlm; c[0x28] = arm; c[0x29] = wpn; c[0x2A] = acc;
        c[0x36] = (u8)s->pwr;  c[0x37] = (u8)s->stam; c[0x38] = (u8)s->spd;
        c[0x39] = (u8)s->mag;  c[0x3A] = (u8)s->hit;  c[0x3B] = (u8)s->ev;
        c[0x3C] = (u8)s->mdef; c[0x3D] = (u8)s->atk;  c[0x3E] = (u8)s->def;
        wr16(c + 0x3F, (u16)s->maxhp);
        if (rd16(c + 0x03) > s->maxhp)
            wr16(c + 0x03, (u16)s->maxhp);
    }
}

static const char *item_cat(u8 id)
{
    if (id >= 0x01 && id < 0x5B) return S_WPN;
    if (id >= 0x5B && id < 0x7C) return S_ARM;
    if (id >= 0x7C && id < 0x95) return S_HLM;
    if (id >= 0x95 && id < 0xBD) return S_ACC;
    return S_ITM;
}

static const char *item_desc(u8 id)
{
    return ITEM_DESC_POOL + ITEM_DESC_OFF[ITEM_DESC_IDX[id]];
}

static int item_sort_key(u8 id)
{
    if (id == 0) return 0xFFFF;
    if (id >= 0xBD && id < 0xD2) return 0x0000 + id; /* Consumables */
    if (id >= 0x01 && id < 0x5B) return 0x0100 + id; /* Weapons */
    if (id >= 0x5B && id < 0x7C) return 0x0200 + id; /* Armors */
    if (id >= 0x7C && id < 0x95) return 0x0300 + id; /* Helmets */
    if (id >= 0x95 && id < 0xBD) return 0x0400 + id; /* Accessories */
    return 0x0500 + id;                              /* Key Items */
}

static void inv_organize(void)
{
    u8 ids[256], qtys[256];
    int n = 0, i, j;
    for (i = 0; i < 256; i++) {
        if (INV_ID[i] != 0 && INV_QTY[i] != 0) {
            ids[n] = INV_ID[i];
            qtys[n] = INV_QTY[i];
            n++;
        }
    }
    /* Insertion sort by category then item ID */
    for (i = 1; i < n; i++) {
        u8 ti = ids[i], tq = qtys[i];
        int tk = item_sort_key(ti);
        j = i - 1;
        while (j >= 0 && item_sort_key(ids[j]) > tk) {
            ids[j + 1] = ids[j];
            qtys[j + 1] = qtys[j];
            j--;
        }
        ids[j + 1] = ti;
        qtys[j + 1] = tq;
    }
    for (i = 0; i < 256; i++) {
        INV_ID[i] = (i < n) ? ids[i] : 0;
        INV_QTY[i] = (i < n) ? qtys[i] : 0;
    }
}

static void __attribute__((noinline)) set_msg(char *dst, const char *m)
{
    while ((*dst++ = *m++) != 0)
        ;
}

static int item_use_mode(u8 id)
{
    switch (id) {
    case 0xBD: case 0xBE: case 0xBF:
    case 0xC0: case 0xC1: case 0xC2:
    case 0xC3: case 0xC4: case 0xC7:
    case 0xCD: case 0xCE: case 0xCF:
        return 1;
    case 0xC5: case 0xC8: case 0xCA:
        return 2;
    default:
        return 0;
    }
}

static int apply_item(u8 id, int target_slot, int can_sp, char *msg)
{
    int pcnt = party_count(), i, any = 0;
    const char *m = S_NOEFF;

    if (id == 0xC8 && !can_sp) {
        m = S_SAVEP;
        set_msg(msg, m);
        return 0;
    }
    if (item_use_mode(id) == 2) {
        for (i = 0; i < pcnt; i++) {
            volatile u8 *c = cptr(PARTY_SLOT[i]);
            u16 hp = rd16(c + 0x03), mhp = rd16(c + 0x3F);
            u16 mp = rd16(c + 0x07), mmp = rd16(c + 0x09);
            if (id == 0xCA) {
                if (hp > 0 && hp < mhp) {
                    hp = (hp + 200 > mhp) ? mhp : (u16)(hp + 200);
                    wr16(c + 0x03, hp); any = 1;
                }
            } else {
                if (hp > 0 && (hp < mhp || mp < mmp)) {
                    wr16(c + 0x03, mhp); wr16(c + 0x07, mmp); any = 1;
                }
            }
        }
        if (any) { inv_add(id, -1); m = (id == 0xCA) ? S_P200 : S_PREST; }
        set_msg(msg, m);
        return any;
    }

    {
        int cid = PARTY_SLOT[target_slot];
        volatile u8 *c = cptr(cid);
        u16 hp = rd16(c + 0x03), mhp = rd16(c + 0x3F);
        u16 mp = rd16(c + 0x07), mmp = rd16(c + 0x09);
        int hhp = 0, hmp = 0;
        CalcStats cs;

        if (id == 0xBD) hhp = 50;
        else if (id == 0xBE) hhp = 200;
        else if (id == 0xBF) hhp = 500;
        else if (id == 0xC0) hmp = 10;
        else if (id == 0xC1) hmp = 30;
        else if (id == 0xC2) hmp = 60;
        else if (id == 0xC4) hmp = 999;
        else if (id == 0xC3) { hhp = 999; hmp = 999; }
        else if (id == 0xC7) {
            if (hp == 0) { wr16(c + 0x03, 50 > mhp ? mhp : 50); any = 1; }
        } else if (id == 0xCD) { if (c[0x0B] < 99) { c[0x0B]++; any = 1; } }
        else if (id == 0xCE) { if (c[0x0E] < 99) { c[0x0E]++; any = 1; } }
        else if (id == 0xCF) { if (c[0x0D] < 16) { c[0x0D]++; any = 1; } }

        if (hhp && hp > 0 && hp < mhp) {
            wr16(c + 0x03, (hp + hhp > mhp) ? mhp : (u16)(hp + hhp));
            any = 1;
        }
        if (hmp && hp > 0 && mp < mmp) {
            wr16(c + 0x07, (mp + hmp > mmp) ? mmp : (u16)(mp + hmp));
            any = 1;
        }
        if (any && (id == 0xCD || id == 0xCE || id == 0xCF))
            calc_char_stats(cid, c[0x29], c[0x27], c[0x28], c[0x2A], &cs, 1);
        if (any) { inv_add(id, -1); m = S_USED; }
        set_msg(msg, m);
        return any;
    }
}

static int tech_heal_mode(int tid)
{
    switch (tid) {
    case 5:  return 3; /* Life */
    case 8:  return 1; /* Aura */
    case 11: return 1; /* Cure */
    case 14: return 1; /* Cure 2 */
    case 15: return 3; /* Life 2 */
    case 25: return 1; /* Cure Beam */
    case 28: return 2; /* Heal Beam */
    case 32: return 1; /* Slurp */
    case 35: return 2; /* Heal */
    case 38: return 1; /* Cure 2 */
    case 40: return 1; /* Kiss */
    default: return 0;
    }
}

static int apply_tech(int caster_cid, int tid, int target_slot, char *msg)
{
    volatile u8 *cc = cptr(caster_cid);
    u16 cmp = rd16(cc + 0x07);
    u8 cost = TECH_MP[tid];
    int mag = cc[0x39], lv = cc[0x12], mode = tech_heal_mode(tid);
    int amt, i, any = 0;
    const char *m = S_NOEFF;

    if (rd16(cc + 0x03) == 0 || cmp < cost) {
        m = rd16(cc + 0x03) == 0 ? S_CANT : S_NOMP;
        set_msg(msg, m);
        return 0;
    }
    if (tid == 14 || tid == 38) amt = 999;
    else if (tid == 11 || tid == 25) amt = 120 + mag * 8 + lv * 2;
    else if (tid == 28 || tid == 35) amt = 100 + mag * 7 + lv * 2;
    else amt = 45 + mag * 5 + lv;

    if (mode == 2) {
        int pcnt = party_count();
        for (i = 0; i < pcnt; i++) {
            volatile u8 *tc = cptr(PARTY_SLOT[i]);
            u16 hp = rd16(tc + 0x03), mhp = rd16(tc + 0x3F);
            if (hp > 0 && hp < mhp) {
                wr16(tc + 0x03, (hp + amt > mhp) ? mhp : (u16)(hp + amt));
                any = 1;
            }
        }
    } else {
        volatile u8 *tc = cptr(PARTY_SLOT[target_slot]);
        u16 hp = rd16(tc + 0x03), mhp = rd16(tc + 0x3F);
        if (mode == 3) {
            if (hp == 0) {
                wr16(tc + 0x03, (tid == 15) ? mhp : (u16)(mhp / 2 > 0 ? mhp / 2 : 1));
                any = 1;
            }
        } else if (hp > 0 && hp < mhp) {
            wr16(tc + 0x03, (hp + amt > mhp) ? mhp : (u16)(hp + amt));
            any = 1;
        }
    }
    if (any) { wr16(cc + 0x07, (u16)(cmp - cost)); m = S_REST; }
    set_msg(msg, m);
    return any;
}

static u8 party_mask(void)
{
    u8 m = 0;
    int i;
    for (i = 0; i < 3; i++)
        if (PARTY_SLOT[i] < 7)
            m |= (u8)(0x80u >> PARTY_SLOT[i]);
    return m;
}

static int party_has_acc(u8 acc_id)
{
    int i, pcnt = party_count();
    for (i = 0; i < pcnt; i++)
        if (cptr(PARTY_SLOT[i])[0x2A] == acc_id)
            return 1;
    return 0;
}

/* Build list of learned Dual Tech IDs (56..100) for current party */
static int build_dual_list(u8 *out)
{
    u8 pm = party_mask();
    int p, j, n = 0;
    for (p = 0; p < 15; p++) {
        u8 gm = TECH_GROUP_MASK[7 + p];
        if ((pm & gm) != gm) continue;
        for (j = 0; j < 3; j++) {
            if (DUAL_BITS[p] & (0x80u >> j))
                out[n++] = (u8)(56 + p * 3 + j);
        }
    }
    return n;
}

/* Build list of learned Triple Tech IDs (101..115) for current party */
static int build_triple_list(u8 *out)
{
    u8 pm = party_mask();
    int t, n = 0;
    for (t = 0; t < 15; t++) {
        u8 gm = TECH_GROUP_MASK[22 + t];
        if ((pm & gm) != gm) continue;
        if (!(TRIPLE_BITS[t] & 0x80u)) continue;
        if (t >= 10 && !party_has_acc((u8)(0xAE + (t - 10)))) continue;
        out[n++] = (u8)(101 + t);
    }
    return n;
}

static int dual_heal_mode(int tid)
{
    switch (tid) {
    case 56: /* Aura Whirl */
    case 74: /* Aura Beam */
    case 76: /* Cure Touch */
    case 79: /* Double Cure */
    case 91: /* Cure Wave */
    case 95: /* Slurp Kiss */
        return 2; /* Party heal */
    default:
        return 0;
    }
}

/* Single techs (0..55) a Dual Tech needs. The disc's entry for Double Cure
 * (79) lists Marle's Cure 2 twice; the second caster is Frog's Cure 2 (38). */
static void dual_req(int tid, int *t1, int *t2)
{
    int d = tid - 56;
    *t1 = DUAL_REQ[d][0] - 1;
    *t2 = DUAL_REQ[d][1] - 1;
    if (tid == 79 && (*t1 >> 3) == (*t2 >> 3))
        *t2 = 38;
}

static int apply_dual_tech(int tid, char *msg)
{
    int t1, t2;
    dual_req(tid, &t1, &t2);
    int c1 = t1 >> 3, c2 = t2 >> 3;
    volatile u8 *p1 = cptr(c1), *p2 = cptr(c2);
    u16 mp1 = rd16(p1 + 0x07), mp2 = rd16(p2 + 0x07);
    u8 cost1 = TECH_MP[t1], cost2 = TECH_MP[t2];
    int ko = rd16(p1 + 0x03) == 0 || rd16(p2 + 0x03) == 0;
    int pcnt = party_count(), i, any = 0, amt;
    const char *m = S_NOEFF;

    if (ko || mp1 < cost1 || mp2 < cost2) {
        m = ko ? S_CANT : S_NOMP;
        set_msg(msg, m);
        return 0;
    }
    if (tid == 79 || tid == 91) amt = 999; /* Double Cure / Cure Wave */
    else amt = 150 + ((int)p1[0x39] + (int)p2[0x39]) * 6 + ((int)p1[0x12] + (int)p2[0x12]);

    for (i = 0; i < pcnt; i++) {
        volatile u8 *tc = cptr(PARTY_SLOT[i]);
        u16 hp = rd16(tc + 0x03), mhp = rd16(tc + 0x3F);
        if (hp > 0 && hp < mhp) {
            wr16(tc + 0x03, (hp + amt > mhp) ? mhp : (u16)(hp + amt));
            any = 1;
        }
    }
    if (any) {
        wr16(p1 + 0x07, (u16)(mp1 - cost1));
        wr16(p2 + 0x07, (u16)(mp2 - cost2));
        m = S_PREST;
    }
    set_msg(msg, m);
    return any;
}

/* ---- Authentic Chrono Trigger Left Party Column + Right Status Panel ---- */
static void draw_left_column(int active_slot)
{
    int i, pcnt = party_count();
    char nm[8];

    for (i = 0; i < 3; i++) {
        int y = 16 + i * 48;
        int act = (i == active_slot);
        int fp = act ? CLUT_FONT_WHITE : CLUT_FONT_DIM;
        draw_ct_win(16, y, 96, 48, act);
        if (i >= pcnt) continue;
        {
            int cid = PARTY_SLOT[i];
            volatile u8 *c = cptr(cid);
            u16 hp = rd16(c + 0x03), mhp = rd16(c + 0x3F);
            u16 mp = rd16(c + 0x07), mmp = rd16(c + 0x09);
            get_char_name(cid, nm);
            draw_str(24, y + 8, nm, fp);
            draw_str(72, y + 8, S_LV, fp);
            draw_num_r(104, y + 8, c[0x12], fp);

            draw_str(24, y + 16, S_HP, fp);
            draw_num_r(72, y + 16, hp, fp);
            draw_str(72, y + 16, "/", fp);
            draw_num_r(104, y + 16, mhp, fp);

            draw_str(24, y + 24, S_MP, fp);
            draw_num_r(72, y + 24, mp, fp);
            draw_str(72, y + 24, "/", fp);
            draw_num_r(104, y + 24, mmp, fp);

            /* [Weapon icon] ATK  [Shield icon] DEF */
            draw_icon8(32, y + 32, cid, fp);
            draw_num_r(64, y + 32, c[0x3D], fp);
            draw_icon8(72, y + 32, 14, fp);
            draw_num_r(104, y + 32, c[0x3E], fp);
        }
    }

    /* Bottom-left TIME / GOLD box */
    draw_ct_win(16, 160, 96, 48, 0);
    {
        u32 gold = rd24(GOLD_PTR);
        char tbuf[8];
        tbuf[0] = (char)('0' + (PLAY_TIME[5] % 10));
        tbuf[1] = (char)('0' + (PLAY_TIME[4] % 10));
        tbuf[2] = ':';
        tbuf[3] = (char)('0' + (PLAY_TIME[3] % 10));
        tbuf[4] = (char)('0' + (PLAY_TIME[2] % 10));
        tbuf[5] = 0;

        draw_str(24, 176, S_TIME, CLUT_FONT_WHITE);
        draw_str(64, 176, tbuf, CLUT_FONT_WHITE);
        draw_num_r(96, 192, (int)gold, CLUT_FONT_WHITE);
        draw_str(96, 192, S_G, CLUT_FONT_WHITE);
    }
}

static void draw_stat_r(int rx, int y, int v, int maxv, int pal)
{
    if (v >= maxv) draw_str(rx - 16, y, "**", pal);
    else draw_num_r(rx, y, v, pal);
}

static void draw_right_status(int cid, int eq_mode, int eq_slot, const CalcStats *preview)
{
    volatile u8 *c = cptr(cid);
    char nm[8];
    int el = CHAR_ELEM[cid];
    u8 eq[4] = { c[0x29], c[0x27], c[0x28], c[0x2A] };
    int i;

    draw_ct_win(112, 16, 128, 192, 1);

    /* 48x48 Akira Toriyama Portrait at (120, 24) */
    draw_spr(120, 24, 48, 48, 128, 128, CLUT_PORTRAIT);

    /* 48x16 Element Banner at (176, 24) */
    if (el >= 0)
        draw_spr(176, 24, 48, 16, 176, 128, CLUT_ELEM);

    /* Name & LEVEL */
    get_char_name(cid, nm);
    draw_str(176, 48, nm, CLUT_FONT_WHITE);
    draw_str(176, 64, S_LEVEL, CLUT_FONT_WHITE);
    draw_num_r(232, 64, c[0x12], CLUT_FONT_WHITE);

    /* 4 Equipment lines with authentic CT icons */
    for (i = 0; i < 4; i++) {
        int ry = 80 + i * 12;
        u8 id = eq[i];
        int fp = (eq_mode && i == eq_slot) ? CLUT_FONT_YEL : CLUT_FONT_WHITE;
        int ic = (id && ITEM_ICONS[id] != 0xFF) ? ITEM_ICONS[id] : (i == 0 ? cid : 6 + i);
        draw_icon8(132, ry, ic, fp);
        draw_str(140, ry, id ? ITEM_NAME(id) : "---", fp);
    }

    /* Authentic Chrono Trigger Stats Grid */
    {
        int pwr  = preview ? preview->pwr  : c[0x36];
        int hit  = preview ? preview->hit  : c[0x3A];
        int spd  = preview ? preview->spd  : c[0x38];
        int mag  = preview ? preview->mag  : c[0x39];
        int ev   = preview ? preview->ev   : c[0x3B];
        int stam = preview ? preview->stam : c[0x37];
        int mdef = preview ? preview->mdef : c[0x3C];

        int cpwr = (pwr > c[0x36]) ? CLUT_FONT_GREEN : (pwr < c[0x36]) ? CLUT_FONT_RED : CLUT_FONT_WHITE;
        int chit = (hit > c[0x3A]) ? CLUT_FONT_GREEN : (hit < c[0x3A]) ? CLUT_FONT_RED : CLUT_FONT_WHITE;
        int cspd = (spd > c[0x38]) ? CLUT_FONT_GREEN : (spd < c[0x38]) ? CLUT_FONT_RED : CLUT_FONT_WHITE;
        int cmag = (mag > c[0x39]) ? CLUT_FONT_GREEN : (mag < c[0x39]) ? CLUT_FONT_RED : CLUT_FONT_WHITE;
        int cev  = (ev  > c[0x3B]) ? CLUT_FONT_GREEN : (ev  < c[0x3B]) ? CLUT_FONT_RED : CLUT_FONT_WHITE;
        int cstm = (stam > c[0x37]) ? CLUT_FONT_GREEN : (stam < c[0x37]) ? CLUT_FONT_RED : CLUT_FONT_WHITE;
        int cmdf = (mdef > c[0x3C]) ? CLUT_FONT_GREEN : (mdef < c[0x3C]) ? CLUT_FONT_RED : CLUT_FONT_WHITE;

        draw_str(120, 132, S_PWR, CLUT_FONT_WHITE); draw_stat_r(168, 132, pwr,  99, cpwr);
        draw_str(176, 132, S_HIT, CLUT_FONT_WHITE); draw_stat_r(232, 132, hit,  99, chit);
        draw_str(120, 144, S_SPD, CLUT_FONT_WHITE); draw_stat_r(168, 144, spd,  16, cspd);
        draw_str(176, 144, S_MGC, CLUT_FONT_WHITE); draw_stat_r(232, 144, mag,  99, cmag);
        draw_str(120, 156, S_EV,  CLUT_FONT_WHITE); draw_stat_r(168, 156, ev,   99, cev);
        draw_str(176, 156, S_STAM,CLUT_FONT_WHITE); draw_stat_r(232, 156, stam, 99, cstm);
        draw_str(120, 168, S_MDEF,CLUT_FONT_WHITE); draw_stat_r(232, 168, mdef, 99, cmdf);

        if (preview) {
            int catk = (preview->atk > c[0x3D]) ? CLUT_FONT_GREEN : (preview->atk < c[0x3D]) ? CLUT_FONT_RED : CLUT_FONT_WHITE;
            int cdef = (preview->def > c[0x3E]) ? CLUT_FONT_GREEN : (preview->def < c[0x3E]) ? CLUT_FONT_RED : CLUT_FONT_WHITE;
            draw_str(120, 184, S_ATK, CLUT_FONT_YEL); draw_num_r(168, 184, preview->atk, catk);
            draw_str(176, 184, S_DEF, CLUT_FONT_YEL); draw_num_r(232, 184, preview->def, cdef);
        } else {
            draw_str(120, 184, S_EXP,  CLUT_FONT_WHITE); draw_num_r(232, 184, (int)rd24(c + 0x13), CLUT_FONT_WHITE);
#ifdef REGION_JP
            draw_str(120, 195, S_NEXT, CLUT_FONT_WHITE); draw_num_r(232, 195, (int)rd16(c + 0x2B), CLUT_FONT_WHITE);
#else
            draw_str(120, 192, S_NEXT, CLUT_FONT_WHITE); draw_num_r(232, 192, (int)rd16(c + 0x2B), CLUT_FONT_WHITE);
#endif
        }
    }
}

/* Draw authentic Chrono Trigger dark-navy floating 6-icon popup bar */
static void draw_center_popup(int sel_icon, int can_save)
{
    int i;
    /* Exact 4-layer CT popup frame from ref_main_256: dark -> white -> steel-blue -> dark -> deep indigo */
    draw_rect(64, 96, 128, 48, 0x101018u);
    draw_rect(65, 96, 126, 47, 0xF8F8F8u);
    draw_rect(66, 97, 124, 45, 0xA87868u);
    draw_rect(67, 98, 122, 43, 0x101018u);
    draw_rect(68, 99, 120, 41, 0x481018u);

    /* 6 iconic 16x16 menu buttons centered at x = 80 + i*16, y = 113 */
    for (i = 0; i < 6; i++) {
        int ix = 80 + i * 16;
        int lit = (i == sel_icon) && (i != 5 || can_save);
#ifndef REGION_JP
        if (i == 2) {
            /* English TECH icon from /IMAI/TECH.TIM */
            draw_spr(ix, 113, 16, 16, lit ? 96 : 32, 128 + 48, CLUT_TECH_ICON);
        } else
#endif
        {
            draw_spr(ix, 113, 16, 16, i * 16, 128 + 48, lit ? CLUT_POP_ON : CLUT_POP_OFF);
        }
    }

    /* White Up & Down triangles above & below selected icon */
    {
        int tx = 80 + sel_icon * 16;
        /* Down-pointing triangle above (v-flipped) */
        draw_gt4(tx, 98, 16, 16, 224, 128 + 48, 240, 128 + 32, CLUT_HAND, 0x808080u, 0x808080u);
        /* Up-pointing triangle below */
        draw_spr(tx, 128, 16, 16, 224, 128 + 32, CLUT_HAND);
    }
}

/* ---- Main Resident Menu Entry ---- */
int nmenu_main(int is_worldmap)
{
    static const RECT st_src[4] = {
        { ATLAS_VX, ATLAS_VY,      64, 16 },
        { ATLAS_VX, ATLAS_VY + 16, 64, 16 },
        { ATLAS_VX, ATLAS_VY + 32, 64, 16 },
        { ATLAS_VX, ATLAS_VY + 48, 64, 16 },
    };
    static const RECT st_dst[4] = {
        { 448, 480, 64, 16 },
        { 512, 480, 64, 16 },
        {  96, 480, 64, 16 },
        { 160, 480, 64, 16 },
    };
    int fb = 0;
    int scr = SCR_MAIN;
    int pop_sel = 0;   /* 0=Equip, 1=Item, 2=Tech, 3=Cfg, 4=Order, 5=Save/Orig */
    int char_idx = 0;  /* 0..pcnt-1 */
    int loaded_cid = -1;
    int sub = 0;       /* sub-state inside EQUIP/ITEM/TECH */
    int cur = 0, scroll = 0;
    int eq_slot = 0, eq_cur = 0, eq_scroll = 0;
    int item_mode = 0; /* 0=Use/Move, 1=Organize */
    int move_pick = -1;
    int tech_tab = 0;  /* 0=Single, 1=Dual, 2=Triple */
    int target_slot = 0;
    int ord_pick = -1;
    int can_sp = can_save_or_shelter(is_worldmap);
    int ret = 0;
    u8 leader0 = PARTY_SLOT[0];
    int toast_t = 0;
    char toast[32];
    u16 prev_pad, cur_pad, trig, rep_pad = 0;
    int rep_cnt = 0;
    int tri_armed = 0;

    /* 0. Recompute derived stats (c[0x36..0x40]: ATK/DEF/MAXHP) from base stats + gear.
     *    BTL.BIN reuses c[0x3D..0x40] as battle scratch, so stock MENU.BIN always
     *    recalculates these on pause menu open. */
    {
        int cid;
        CalcStats cs;
        for (cid = 0; cid < 7; cid++) {
            volatile u8 *c = cptr(cid);
            if (c[0x12] > 0)
                calc_char_stats(cid, c[0x29], c[0x27], c[0x28], c[0x2A], &cs, 1);
        }
    }

    /* 1. Sync GPU and stash 8 KB VRAM atlas slot via VRAM-to-VRAM MoveImage */
    DrawSync(0);
    VSync(0);
    {
        int k;
        for (k = 0; k < 4; k++) {
            orig_MoveImage(&st_src[k], st_dst[k].x, st_dst[k].y);
            DrawSync(0);
        }
    }
    upload_static_assets();

    /* Load active party leader's portrait + element banner */
    if (PARTY_SLOT[0] < 7) {
        loaded_cid = PARTY_SLOT[0];
        upload_char_gfx(loaded_cid);
    }
    GPU_GP1 = 0x04000000u; /* DMA off -> CPU GP0 writes */
    GPU_GP1 = 0x03000000u; /* Display ON */

    SFX_CLICK();
    prev_pad = read_pad();
    toast[0] = 0;

    for (;;) {
        int fb_y = fb ? 256 : 0;
        int pcnt = party_count();
        if (char_idx >= pcnt) char_idx = 0;
        if (target_slot >= pcnt) target_slot = 0;

        /* Refresh portrait/element VRAM if selected character changed */
        if (pcnt > 0 && PARTY_SLOT[char_idx] != loaded_cid) {
            loaded_cid = PARTY_SLOT[char_idx];
            upload_char_gfx(loaded_cid);
        }

        /* Poll controller with auto-repeat on D-pad */
        cur_pad = read_pad();
        if (!tri_armed) {
            if (!(cur_pad & PAD_TRIANGLE))
                tri_armed = 1;
            cur_pad &= (u16)(~PAD_TRIANGLE);
        }
        trig = (u16)(cur_pad & ~prev_pad);
        if (cur_pad & (PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT)) {
            if (cur_pad == rep_pad) {
                if (++rep_cnt >= 14 && ((rep_cnt - 14) % 4) == 0)
                    trig |= (u16)(cur_pad & (PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT));
            } else {
                rep_pad = cur_pad;
                rep_cnt = 0;
            }
        } else {
            rep_pad = 0;
            rep_cnt = 0;
        }
        prev_pad = cur_pad;

        /* Global shortcuts */
        if (trig & PAD_SELECT) {
            SFX_CLICK();
            ret = 1; /* Fall back to original MENU.BIN */
            break;
        }
        if (trig & PAD_TRIANGLE) {
            SFX_CLICK();
            ret = 0;
            break;
        }

        /* Active inventory list */
        u8 inv_list[256];
        int inv_n = 0;
        if (scr == SCR_ITEM) {
            int i;
            for (i = 0; i < 256; i++)
                if (INV_ID[i] != 0 && INV_QTY[i] != 0)
                    inv_list[inv_n++] = (u8)i;
            if (cur >= inv_n) cur = inv_n > 0 ? inv_n - 1 : 0;
        }

        /* Compatible equip candidates */
        u8 eq_list[128];
        int eq_n = 0;
        if (scr == SCR_EQUIP && sub == 2) {
            int cid = PARTY_SLOT[char_idx];
            u8 bit = (u8)(0x80u >> cid);
            int lo = (eq_slot == 0) ? 0x01 : (eq_slot == 1) ? 0x7C : (eq_slot == 2) ? 0x5B : 0x95;
            int hi = (eq_slot == 0) ? 0x5B : (eq_slot == 1) ? 0x95 : (eq_slot == 2) ? 0x7C : 0xBD;
            int i;
            for (i = 0; i < 256 && eq_n < 126; i++) {
                u8 id = INV_ID[i];
                if (id >= lo && id < hi && INV_QTY[i] > 0 && (EQ_MASK[id] & bit))
                    eq_list[eq_n++] = id;
            }
            if (eq_cur >= eq_n) eq_cur = eq_n > 0 ? eq_n - 1 : 0;
        }

        /* Active combo tech list */
        u8 combo_list[16];
        int combo_n = 0;
        if (scr == SCR_TECH && tech_tab > 0) {
            combo_n = (tech_tab == 1) ? build_dual_list(combo_list) : build_triple_list(combo_list);
            if (cur >= combo_n) cur = combo_n > 0 ? combo_n - 1 : 0;
            if (scroll > cur) scroll = cur;
            if (cur >= scroll + 8) scroll = cur - 7;
        }

        /* ---- Input Dispatch per Screen ---- */
        if (scr == SCR_MAIN) {
            if (trig & BTN_CANCEL) {
                SFX_CLICK();
                ret = 0;
                break;
            }
            if (trig & PAD_LEFT)  { pop_sel = (pop_sel + 5) % 6; SFX_CLICK(); }
            if (trig & PAD_RIGHT) { pop_sel = (pop_sel + 1) % 6; SFX_CLICK(); }
            if (trig & (PAD_UP | PAD_L1))   { if (pcnt > 1) { char_idx = (char_idx + pcnt - 1) % pcnt; SFX_CLICK(); } }
            if (trig & (PAD_DOWN | PAD_R1)) { if (pcnt > 1) { char_idx = (char_idx + 1) % pcnt; SFX_CLICK(); } }
            if (trig & BTN_OK) {
                if (pop_sel == 0) { scr = SCR_EQUIP; sub = 0; eq_slot = 0; SFX_CLICK(); }
                else if (pop_sel == 1) { scr = SCR_ITEM; sub = 0; item_mode = 0; move_pick = -1; cur = 0; scroll = 0; SFX_CLICK(); }
                else if (pop_sel == 2) { scr = SCR_TECH; tech_tab = 0; sub = 0; cur = 0; scroll = 0; SFX_CLICK(); }
                else if (pop_sel == 3) { scr = SCR_CFG; cur = 0; SFX_CLICK(); }
                else if (pop_sel == 4) {
                    if (pcnt > 1) { scr = SCR_ORDER; ord_pick = -1; cur = char_idx; SFX_CLICK(); }
                    else SFX_BUZZ();
                } else if (pop_sel == 5) {
                    if (can_sp) { SFX_CLICK(); ret = 1; break; } /* Save -> Original MENU.BIN */
                    else SFX_BUZZ();
                }
            }
        } else if (scr == SCR_EQUIP) {
            if (sub == 0) { /* Pick character on left */
                if (trig & BTN_CANCEL) { scr = SCR_MAIN; SFX_CLICK(); }
                else if (trig & PAD_UP)   { if (pcnt > 1) { char_idx = (char_idx + pcnt - 1) % pcnt; SFX_CLICK(); } }
                else if (trig & PAD_DOWN) { if (pcnt > 1) { char_idx = (char_idx + 1) % pcnt; SFX_CLICK(); } }
                else if (trig & BTN_OK) { sub = 1; eq_slot = 0; SFX_CLICK(); }
            } else if (sub == 1) { /* Pick gear slot on right */
                if (trig & BTN_CANCEL) { sub = 0; SFX_CLICK(); }
                else if (trig & PAD_UP)   { eq_slot = (eq_slot + 3) & 3; SFX_CLICK(); }
                else if (trig & PAD_DOWN) { eq_slot = (eq_slot + 1) & 3; SFX_CLICK(); }
                else if (trig & PAD_L1)   { if (pcnt > 1) { char_idx = (char_idx + pcnt - 1) % pcnt; SFX_CLICK(); } }
                else if (trig & PAD_R1)   { if (pcnt > 1) { char_idx = (char_idx + 1) % pcnt; SFX_CLICK(); } }
                else if (trig & BTN_OK) { sub = 2; eq_cur = 0; eq_scroll = 0; SFX_CLICK(); }
            } else { /* Pick replacement item */
                if (trig & BTN_CANCEL) { sub = 1; SFX_CLICK(); }
                else if (eq_n > 0) {
                    if (trig & PAD_UP)   { eq_cur = (eq_cur + eq_n - 1) % eq_n; SFX_CLICK(); }
                    if (trig & PAD_DOWN) { eq_cur = (eq_cur + 1) % eq_n; SFX_CLICK(); }
                    if (eq_cur < eq_scroll) eq_scroll = eq_cur;
                    if (eq_cur >= eq_scroll + 4) eq_scroll = eq_cur - 3;
                    if (trig & BTN_OK) {
                        int cid = PARTY_SLOT[char_idx];
                        volatile u8 *c = cptr(cid);
                        u8 new_id = eq_list[eq_cur];
                        u8 wpn = c[0x29], hlm = c[0x27], arm = c[0x28], acc = c[0x2A];
                        u8 old_id = (eq_slot == 0) ? wpn : (eq_slot == 1) ? hlm : (eq_slot == 2) ? arm : acc;
                        CalcStats cs;
                        if (new_id != old_id && old_id && !inv_room(old_id, new_id)) {
                            const char *m = S_FULL;
                            set_msg(toast, m); toast_t = 90;
                            SFX_BUZZ();
                        } else if (new_id != old_id) {
                            if (old_id) inv_add(old_id, 1);
                            if (new_id) inv_add(new_id, -1);
                            if (eq_slot == 0) wpn = new_id;
                            else if (eq_slot == 1) hlm = new_id;
                            else if (eq_slot == 2) arm = new_id;
                            else acc = new_id;
                            calc_char_stats(cid, wpn, hlm, arm, acc, &cs, 1);
                            SFX_EQUIP();
                        } else {
                            SFX_CLICK();
                        }
                        sub = 1;
                    }
                } else if (trig & BTN_OK) {
                    SFX_BUZZ();
                }
            }
        } else if (scr == SCR_ITEM) {
            if (sub == 0) {
                if (trig & BTN_CANCEL) {
                    if (move_pick >= 0) { move_pick = -1; SFX_CLICK(); }
                    else { scr = SCR_MAIN; SFX_CLICK(); }
                } else if (trig & (PAD_LEFT | PAD_RIGHT | PAD_L1 | PAD_R1)) {
                    item_mode ^= 1;
                    move_pick = -1;
                    SFX_CLICK();
                } else if (item_mode == 1) {
                    if (trig & BTN_OK) {
                        const char *m = S_ORG;
                        inv_organize();
                        cur = 0; scroll = 0; item_mode = 0;
                        set_msg(toast, m); toast_t = 90;
                        SFX_CLICK();
                    }
                } else if (inv_n > 0) {
                    if (trig & PAD_UP)   { cur = (cur + inv_n - 1) % inv_n; SFX_CLICK(); }
                    if (trig & PAD_DOWN) { cur = (cur + 1) % inv_n; SFX_CLICK(); }
                    if (cur < scroll) scroll = cur;
                    if (cur >= scroll + 10) scroll = cur - 9;
                    if (trig & PAD_SQUARE) {
                        if (move_pick < 0) { move_pick = cur; SFX_CLICK(); }
                        else {
                            u8 s1 = inv_list[move_pick], s2 = inv_list[cur];
                            u8 ti = INV_ID[s1], tq = INV_QTY[s1];
                            INV_ID[s1] = INV_ID[s2]; INV_QTY[s1] = INV_QTY[s2];
                            INV_ID[s2] = ti; INV_QTY[s2] = tq;
                            move_pick = -1;
                            SFX_CLICK();
                        }
                    } else if (trig & BTN_OK) {
                        if (move_pick >= 0) {
                            u8 s1 = inv_list[move_pick], s2 = inv_list[cur];
                            u8 ti = INV_ID[s1], tq = INV_QTY[s1];
                            INV_ID[s1] = INV_ID[s2]; INV_QTY[s1] = INV_QTY[s2];
                            INV_ID[s2] = ti; INV_QTY[s2] = tq;
                            move_pick = -1;
                            SFX_CLICK();
                        } else {
                            u8 id = INV_ID[inv_list[cur]];
                            int um = item_use_mode(id);
                            if (um == 2) {
                                int ok = apply_item(id, 0, can_sp, toast);
                                toast_t = 90;
                                if (ok) SFX_HEAL(); else SFX_BUZZ();
                            } else if (um == 1) {
                                sub = 1; target_slot = 0; SFX_CLICK();
                            } else {
                                move_pick = cur; SFX_CLICK();
                            }
                        }
                    }
                }
            } else {
                if (trig & BTN_CANCEL) { sub = 0; SFX_CLICK(); }
                else if (trig & PAD_UP)   { if (pcnt > 1) { target_slot = (target_slot + pcnt - 1) % pcnt; SFX_CLICK(); } }
                else if (trig & PAD_DOWN) { if (pcnt > 1) { target_slot = (target_slot + 1) % pcnt; SFX_CLICK(); } }
                else if (trig & BTN_OK && inv_n > 0) {
                    u8 id = INV_ID[inv_list[cur]];
                    int ok = apply_item(id, target_slot, can_sp, toast);
                    toast_t = 90;
                    if (ok) SFX_HEAL(); else SFX_BUZZ();
                    if (INV_QTY[inv_list[cur]] == 0) sub = 0;
                }
            }
        } else if (scr == SCR_TECH) {
            if (sub < 2 && (trig & (PAD_LEFT | PAD_RIGHT | PAD_L1 | PAD_R1))) {
                int dir = (trig & (PAD_LEFT | PAD_L1)) ? 2 : 1;
                tech_tab = (tech_tab + dir) % 3;
                sub = (tech_tab == 0) ? 0 : 1;
                cur = 0; scroll = 0;
                SFX_CLICK();
            } else if (tech_tab == 0) {
                int cid = PARTY_SLOT[char_idx];
                int ntech = TECH_LV[cid];
                if (ntech > 8) ntech = 8;
                if (sub == 0) { /* Pick character on left */
                    if (trig & BTN_CANCEL) { scr = SCR_MAIN; SFX_CLICK(); }
                    else if (trig & PAD_UP)   { if (pcnt > 1) { char_idx = (char_idx + pcnt - 1) % pcnt; SFX_CLICK(); } }
                    else if (trig & PAD_DOWN) { if (pcnt > 1) { char_idx = (char_idx + 1) % pcnt; SFX_CLICK(); } }
                    else if (trig & BTN_OK) {
                        if (ntech > 0) { sub = 1; cur = 0; SFX_CLICK(); }
                        else SFX_BUZZ();
                    }
                } else if (sub == 1) { /* Pick single tech on right */
                    if (trig & BTN_CANCEL) { sub = 0; SFX_CLICK(); }
                    else if (ntech > 0) {
                        if (cur >= ntech) cur = ntech - 1;
                        if (trig & PAD_UP)   { cur = (cur + ntech - 1) % ntech; SFX_CLICK(); }
                        if (trig & PAD_DOWN) { cur = (cur + 1) % ntech; SFX_CLICK(); }
                        if (trig & BTN_OK) {
                            int tid = cid * 8 + cur;
                            int hm = tech_heal_mode(tid);
                            if (hm == 2) {
                                int ok = apply_tech(cid, tid, 0, toast);
                                toast_t = 90;
                                if (ok) SFX_HEAL(); else SFX_BUZZ();
                            } else if (hm == 1 || hm == 3) {
                                sub = 2; target_slot = 0; SFX_CLICK();
                            } else {
                                SFX_BUZZ();
                            }
                        }
                    }
                } else { /* Pick heal target */
                    if (trig & BTN_CANCEL) { sub = 1; SFX_CLICK(); }
                    else if (trig & PAD_UP)   { if (pcnt > 1) { target_slot = (target_slot + pcnt - 1) % pcnt; SFX_CLICK(); } }
                    else if (trig & PAD_DOWN) { if (pcnt > 1) { target_slot = (target_slot + 1) % pcnt; SFX_CLICK(); } }
                    else if (trig & BTN_OK) {
                        int ok = apply_tech(cid, cid * 8 + cur, target_slot, toast);
                        toast_t = 90;
                        if (ok) SFX_HEAL(); else SFX_BUZZ();
                    }
                }
            } else { /* Dual (1) or Triple (2) Tech tab */
                if (trig & BTN_CANCEL) { scr = SCR_MAIN; SFX_CLICK(); }
                else if (combo_n > 0) {
                    if (trig & PAD_UP)   { cur = (cur + combo_n - 1) % combo_n; SFX_CLICK(); }
                    if (trig & PAD_DOWN) { cur = (cur + 1) % combo_n; SFX_CLICK(); }
                    if (cur < scroll) scroll = cur;
                    if (cur >= scroll + 8) scroll = cur - 7;
                    if (trig & BTN_OK) {
                        int tid = combo_list[cur];
                        if (tech_tab == 1 && dual_heal_mode(tid)) {
                            int ok = apply_dual_tech(tid, toast);
                            toast_t = 90;
                            if (ok) SFX_HEAL(); else SFX_BUZZ();
                        } else {
                            SFX_BUZZ();
                        }
                    }
                }
            }
        } else if (scr == SCR_CFG) {
            if (trig & BTN_CANCEL) { scr = SCR_MAIN; SFX_CLICK(); }
            else if (trig & PAD_UP)   { cur = (cur + 5) % 6; SFX_CLICK(); }
            else if (trig & PAD_DOWN) { cur = (cur + 1) % 6; SFX_CLICK(); }
            else if (trig & (PAD_LEFT | PAD_RIGHT | BTN_OK)) {
                int dir = (trig & PAD_LEFT) ? -1 : 1;
                if (cur == 0) *CFG_FLAGS ^= 0x80u;
                else if (cur == 1) {
                    int s = (*CFG_FLAGS & 7) + dir;
                    if (s < 0) s = 7; else if (s > 7) s = 0;
                    *CFG_FLAGS = (u8)((*CFG_FLAGS & ~7u) | (u8)s);
                } else if (cur == 2) {
                    int s = (*CFG_MSG & 7) + dir;
                    if (s < 0) s = 7; else if (s > 7) s = 0;
                    *CFG_MSG = (u8)((*CFG_MSG & ~7u) | (u8)s);
                } else if (cur == 3) {
                    *CFG_FLAGS ^= 0x08u; /* Exact CT Mono/Stereo bit! */
                    play_sfx(0xF3u, (u8)(*CFG_FLAGS & 0x08u));
                } else if (cur == 4) {
                    *CFG_FLAGS ^= 0x20u;
                } else if (cur == 5) {
                    int m = (*CFG_MUSIC & 3) + dir;
                    if (m < 0) m = 2; else if (m > 2) m = 0;
                    *CFG_MUSIC = (u8)m;
                    if (MUSIC_ST->sync_fn) MUSIC_ST->sync_fn();
                }
                SFX_CLICK();
            }
        } else if (scr == SCR_ORDER) {
            if (trig & BTN_CANCEL) {
                if (ord_pick >= 0) ord_pick = -1;
                else scr = SCR_MAIN;
                SFX_CLICK();
            } else if (trig & PAD_UP)   { cur = (cur + pcnt - 1) % pcnt; SFX_CLICK(); }
            else if (trig & PAD_DOWN) { cur = (cur + 1) % pcnt; SFX_CLICK(); }
            else if (trig & BTN_OK && pcnt > 1) {
                if (ord_pick < 0) { ord_pick = cur; SFX_CLICK(); }
                else {
                    u8 tmp = PARTY_SLOT[ord_pick];
                    PARTY_SLOT[ord_pick] = PARTY_SLOT[cur];
                    PARTY_SLOT[cur] = tmp;
                    ord_pick = -1;
                    SFX_CLICK();
                }
            }
        }

        if (toast_t > 0) toast_t--;

        /* ---- Render Authentic Chrono Trigger Menu Frame ---- */
        gpu_wait();
        gp0(0xE100061Fu); /* Texpage (960, 256) 4bpp, dither on */
        gp0(0xE2000000u);
        gp0(0xE3000000u | ((u32)fb_y << 10));
        gp0(0xE4000000u | ((u32)(fb_y + 223) << 10) | 255u);
        gp0(0xE5000000u | (((u32)fb_y & 0x7FFu) << 11));
        gp0(0xE6000000u);

        draw_marble_bg();

        if (scr == SCR_MAIN || scr == SCR_EQUIP || scr == SCR_ORDER) {
            int cid = PARTY_SLOT[char_idx];
            CalcStats new_s;
            const CalcStats *prev_ptr = 0;

            if (scr == SCR_EQUIP && sub == 2 && eq_n > 0) {
                volatile u8 *c = cptr(cid);
                u8 tw = c[0x29], th = c[0x27], ta = c[0x28], tc = c[0x2A];
                u8 cand = eq_list[eq_cur];
                if (eq_slot == 0) tw = cand;
                else if (eq_slot == 1) th = cand;
                else if (eq_slot == 2) ta = cand;
                else tc = cand;
                calc_char_stats(cid, tw, th, ta, tc, &new_s, 0);
                prev_ptr = &new_s;
            }

            draw_left_column(scr == SCR_ORDER ? cur : char_idx);
            draw_right_status(cid, scr == SCR_EQUIP && sub >= 1, eq_slot, prev_ptr);

            if (scr == SCR_MAIN) {
                draw_center_popup(pop_sel, can_sp);
            } else if (scr == SCR_EQUIP) {
                if (sub == 0) {
                    draw_hand(8, 36 + char_idx * 48);
                } else if (sub == 1) {
                    draw_hand(116, 76 + eq_slot * 12);
                } else {
                    /* Bottom equippable items overlay with authentic item description */
                    int i;
                    draw_ct_win(16, 132, 224, 76, 1);
                    if (eq_n == 0) {
                        draw_str(32, 148, S_NONE, CLUT_FONT_DIM);
                    } else {
                        u8 sel_id = eq_list[eq_cur];
                        const char *ed = sel_id ? item_desc(sel_id) : S_UNEQ;
                        for (i = 0; i < 4 && (eq_scroll + i) < eq_n; i++) {
                            int idx = eq_scroll + i;
                            u8 id = eq_list[idx];
                            int ry = 140 + i * 12;
                            int fp = (idx == eq_cur) ? CLUT_FONT_YEL : CLUT_FONT_WHITE;
                            if (id && ITEM_ICONS[id] != 0xFF)
                                draw_icon8(32, ry, ITEM_ICONS[id], fp);
                            draw_str(40, ry, id ? ITEM_NAME(id) : S_REMOVE, fp);
                            if (id > 0 && id < 0x5B) {
                                draw_str(152, ry, S_ATK, CLUT_FONT_WHITE);
                                draw_num_r(216, ry, EQ_STAT[id], fp);
                            } else if (id >= 0x5B && id < 0x95) {
                                draw_str(152, ry, S_DEF, CLUT_FONT_WHITE);
                                draw_num_r(216, ry, EQ_STAT[id], fp);
                            }
                        }
                        if (ed[0])
                            draw_str(24, 192, ed, CLUT_FONT_GREEN);
                        draw_hand(12, 136 + (eq_cur - eq_scroll) * 12);
                    }
                }
            } else if (scr == SCR_ORDER) {
                if (ord_pick >= 0)
                    draw_hand(12, 36 + ord_pick * 48);
                draw_hand(6, 36 + cur * 48);
            }
        } else if (scr == SCR_ITEM) {
            /* Exact match to ref_item_256.png with Use/Move + Organize! */
            int i;
            draw_ct_win(16, 16, 224, 32, 1);
            draw_spr(24, 24, 16, 16, 16, 128 + 48, CLUT_POP_ON); /* ITEM badge */
            draw_str(48, 28, S_USEMOV, (item_mode == 0) ? CLUT_FONT_YEL : CLUT_FONT_WHITE);
            draw_str(144, 28, S_SORT, (item_mode == 1) ? CLUT_FONT_YEL : CLUT_FONT_WHITE);
            if (item_mode == 1)
                draw_hand(126, 24);

            draw_ct_win(16, 48, 224, 32, 1);
            if (toast_t > 0 && toast[0]) {
                draw_str(24, 60, toast, CLUT_FONT_YEL);
            } else if (sub == 1) {
                draw_str(24, 60, S_WHOM, CLUT_FONT_YEL);
            } else if (item_mode == 1) {
                draw_str(24, 60, S_SORTX, CLUT_FONT_WHITE);
            } else if (move_pick >= 0) {
                draw_str(24, 60, S_SWAP, CLUT_FONT_YEL);
            } else if (inv_n > 0) {
                draw_str(24, 60, item_desc(INV_ID[inv_list[cur]]), CLUT_FONT_WHITE);
            }

            if (sub == 0) {
                draw_ct_win(16, 80, 224, 128, 1);
                if (inv_n == 0) {
                    draw_str(32, 96, S_NOITM, CLUT_FONT_DIM);
                } else {
                    for (i = 0; i < 10 && (scroll + i) < inv_n; i++) {
                        int idx = scroll + i;
                        u8 id = INV_ID[inv_list[idx]];
                        u8 qty = INV_QTY[inv_list[idx]];
                        int ry = 88 + i * 11;
                        int usable = (item_use_mode(id) != 0) && (id != 0xC8 || can_sp);
                        int fp = (idx == move_pick) ? CLUT_FONT_GREEN :
                                 usable ? CLUT_FONT_YEL : CLUT_FONT_WHITE;
                        if (ITEM_ICONS[id] != 0xFF)
                            draw_icon8(24, ry, ITEM_ICONS[id], fp);
                        draw_str(32, ry, ITEM_NAME(id), fp);
                        draw_str(116, ry, ":", CLUT_FONT_WHITE);
                        draw_num_r(140, ry, qty, CLUT_FONT_WHITE);
                        draw_str(152, ry, item_cat(id), CLUT_FONT_WHITE);
                    }
                    if (item_mode == 0) {
                        if (move_pick >= scroll && move_pick < scroll + 10)
                            draw_hand(12, 84 + (move_pick - scroll) * 11);
                        draw_hand(8, 84 + (cur - scroll) * 11);
                    }
                }
            } else {
                /* Party target selection */
                draw_ct_win(16, 80, 224, 128, 1);
                for (i = 0; i < pcnt; i++) {
                    int cid = PARTY_SLOT[i];
                    volatile u8 *c = cptr(cid);
                    char nm[8];
                    int ry = 96 + i * 32;
                    get_char_name(cid, nm);
                    draw_str(40, ry, nm, (i == target_slot) ? CLUT_FONT_YEL : CLUT_FONT_WHITE);
                    draw_str(96, ry, S_HP, CLUT_FONT_WHITE);
                    draw_num_r(144, ry, rd16(c + 0x03), CLUT_FONT_WHITE);
                    draw_str(144, ry, "/", CLUT_FONT_WHITE);
                    draw_num_r(176, ry, rd16(c + 0x3F), CLUT_FONT_WHITE);
                    draw_str(96, ry + 10, S_MP, CLUT_FONT_WHITE);
                    draw_num_r(144, ry + 10, rd16(c + 0x07), CLUT_FONT_WHITE);
                    draw_str(144, ry + 10, "/", CLUT_FONT_WHITE);
                    draw_num_r(176, ry + 10, rd16(c + 0x09), CLUT_FONT_WHITE);
                }
                draw_hand(18, 92 + target_slot * 32);
            }
        } else if (scr == SCR_TECH) {
            /* Exact match to ref_cfg_256.png with Single (1), Dual (2), Triple (3) tabs! */
            int i, cid = PARTY_SLOT[char_idx];
            int ntech = TECH_LV[cid];
            if (ntech > 8) ntech = 8;

            draw_ct_win(16, 16, 112, 144, 1);
            for (i = 0; i < pcnt; i++) {
                int pc = PARTY_SLOT[i];
                volatile u8 *c = cptr(pc);
                char nm[8];
                int ry = 26 + i * 44;
                int fp = (tech_tab == 0 && sub == 2 && i == target_slot) ? CLUT_FONT_YEL :
                         (tech_tab > 0 || (sub < 2 && i == char_idx)) ? CLUT_FONT_WHITE : CLUT_FONT_DIM;
                get_char_name(pc, nm);
                draw_str(32, ry, nm, fp);
                draw_str(80, ry, S_LV, fp);
                draw_num_r(116, ry, c[0x12], fp);
                draw_str(32, ry + 9, S_HP, fp);
                draw_num_r(80, ry + 9, rd16(c + 0x03), fp);
                draw_str(80, ry + 9, "/", fp);
                draw_num_r(116, ry + 9, rd16(c + 0x3F), fp);
                draw_str(32, ry + 18, S_MP, fp);
                draw_num_r(80, ry + 18, rd16(c + 0x07), fp);
                draw_str(80, ry + 18, "/", fp);
                draw_num_r(116, ry + 18, rd16(c + 0x09), fp);
            }

            draw_ct_win(128, 16, 112, 32, 1);
            draw_spr(144, 24, 16, 16, 128,     128 + 48, (tech_tab == 0) ? CLUT_POP_ON : CLUT_POP_OFF);
            draw_spr(176, 24, 16, 16, 128 + 16, 128 + 48, (tech_tab == 1) ? CLUT_POP_ON : CLUT_POP_OFF);
            draw_spr(208, 24, 16, 16, 128 + 32, 128 + 48, (tech_tab == 2) ? CLUT_POP_ON : CLUT_POP_OFF);

            draw_ct_win(128, 48, 112, 112, 1);
            if (tech_tab == 0) {
                if (ntech == 0) {
                    draw_str(140, 60, S_NONE0, CLUT_FONT_DIM);
                } else {
                    for (i = 0; i < ntech; i++) {
                        int tid = cid * 8 + i;
                        int hm = tech_heal_mode(tid);
                        int ry = 56 + i * 12;
                        draw_str(140, ry, TECH_NAME(tid), hm ? CLUT_FONT_YEL : CLUT_FONT_WHITE);
                    }
                }
            } else {
                if (combo_n == 0) {
                    draw_str(140, 60, S_NONE0, CLUT_FONT_DIM);
                } else {
                    for (i = 0; i < 8 && (scroll + i) < combo_n; i++) {
                        int tid = combo_list[scroll + i];
                        int hm = (tech_tab == 1) ? dual_heal_mode(tid) : 0;
                        int ry = 56 + i * 12;
                        draw_str(140, ry, TECH_NAME(tid), hm ? CLUT_FONT_YEL : CLUT_FONT_WHITE);
                    }
                }
            }

            draw_ct_win(16, 160, 224, 48, 1);
            if (toast_t > 0 && toast[0]) {
                draw_str(56, 180, toast, CLUT_FONT_YEL);
            } else if (tech_tab == 0) {
                if (sub == 0) {
                    draw_str(44, 180, S_SINGLE, CLUT_FONT_WHITE);
                } else if (sub == 1 && ntech > 0) {
                    int tid = cid * 8 + cur;
                    draw_str(36, 178, S_MPUSED, CLUT_FONT_WHITE);
                    draw_num_r(124, 178, TECH_MP[tid], CLUT_FONT_YEL);
                    if (tech_heal_mode(tid))
                        draw_str(140, 178, S_CAST, CLUT_FONT_GREEN);
                } else if (sub == 2) {
                    draw_str(52, 180, S_ALLY, CLUT_FONT_YEL);
                }
            } else if (tech_tab == 1) {
                if (combo_n == 0) {
                    draw_str(60, 180, S_NODUAL, CLUT_FONT_DIM);
                } else {
                    int tid = combo_list[cur];
                    int t1, t2;
                    char n1[8], n2[8];
                    dual_req(tid, &t1, &t2);
                    get_char_name(t1 >> 3, n1);
                    get_char_name(t2 >> 3, n2);
                    draw_str(28, 172, n1, CLUT_FONT_WHITE);
                    draw_num_r(100, 172, TECH_MP[t1], CLUT_FONT_YEL);
                    draw_str(116, 172, n2, CLUT_FONT_WHITE);
                    draw_num_r(188, 172, TECH_MP[t2], CLUT_FONT_YEL);
                    if (dual_heal_mode(tid))
                        draw_str(180, 188, S_CAST, CLUT_FONT_GREEN);
                    else
                        draw_str(28, 188, S_DUALMP, CLUT_FONT_DIM);
                }
            } else {
                if (combo_n == 0) {
                    draw_str(56, 180, S_NOTRIP, CLUT_FONT_DIM);
                } else {
                    int tid = combo_list[cur];
                    int tr = tid - 101;
                    int t1 = TRIPLE_REQ[tr][0] - 1, t2 = TRIPLE_REQ[tr][1] - 1, t3 = TRIPLE_REQ[tr][2] - 1;
                    char n1[8], n2[8], n3[8];
                    get_char_name(t1 >> 3, n1);
                    get_char_name(t2 >> 3, n2);
                    get_char_name(t3 >> 3, n3);
                    draw_str(24, 172, n1, CLUT_FONT_WHITE);
                    draw_num_r(92, 172, TECH_MP[t1], CLUT_FONT_YEL);
                    draw_str(104, 172, n2, CLUT_FONT_WHITE);
                    draw_num_r(172, 172, TECH_MP[t2], CLUT_FONT_YEL);
                    draw_str(24, 188, n3, CLUT_FONT_WHITE);
                    draw_num_r(92, 188, TECH_MP[t3], CLUT_FONT_YEL);
                    draw_str(112, 188, S_TRIP, CLUT_FONT_DIM);
                }
            }

            if (tech_tab == 0) {
                if (sub == 0) draw_hand(12, 30 + char_idx * 44);
                else if (sub == 1 && ntech > 0) draw_hand(122, 52 + cur * 12);
                else if (sub == 2) draw_hand(12, 30 + target_slot * 44);
            } else if (combo_n > 0) {
                draw_hand(122, 52 + (cur - scroll) * 12);
            }
        } else if (scr == SCR_CFG) {
            static const char * const labels[6] = { S_BMODE, S_BSPD, S_MSPD, S_SND, S_CUR, S_MUSIC };
            static const char * const mnames[4] = { S_MSNES, S_MDRY, S_MPSX, S_MSNES };
            int i;
            draw_ct_win(16, 16, 224, 32, 1);
            draw_str(96, 28, S_CFG, CLUT_FONT_WHITE);
            draw_ct_win(16, 48, 224, 160, 1);
            for (i = 0; i < 6; i++) {
                int ry = 62 + i * 22;
                draw_str(40, ry, labels[i], (i == cur) ? CLUT_FONT_YEL : CLUT_FONT_WHITE);
                if (i == 0) draw_str(160, ry, (*CFG_FLAGS & 0x80) ? S_WAIT : S_ACTIVE, CLUT_FONT_WHITE);
                else if (i == 1) draw_num_r(184, ry, (*CFG_FLAGS & 7) + 1, CLUT_FONT_WHITE);
                else if (i == 2) draw_num_r(184, ry, (*CFG_MSG & 7) + 1, CLUT_FONT_WHITE);
                else if (i == 3) draw_str(160, ry, (*CFG_FLAGS & 0x08) ? S_MONO : S_STEREO, CLUT_FONT_WHITE);
                else if (i == 4) draw_str(160, ry, (*CFG_FLAGS & 0x20) ? S_MEMORY : S_RESET, CLUT_FONT_WHITE);
                else draw_str(160, ry, mnames[*CFG_MUSIC & 3], CLUT_FONT_WHITE);
            }
            draw_hand(20, 58 + cur * 22);
        }

        /* Present frame */
        VSync(0);
        GPU_GP1 = 0x05000000u | ((u32)fb_y << 10);
        fb ^= 1;
    }

    /* Wait for close button release */
    {
        int w = 0;
        while (w < 16 && (read_pad() & (BTN_CANCEL | PAD_TRIANGLE | PAD_SELECT))) {
            VSync(0);
            w++;
        }
    }

    /* Restore stashed 8 KB VRAM atlas slot verbatim via VRAM-to-VRAM MoveImage */
    DrawSync(0);
    {
        int k;
        for (k = 0; k < 4; k++) {
            orig_MoveImage(&st_dst[k], st_src[k].x, st_src[k].y);
            DrawSync(0);
        }
    }

    GPU_GP1 = 0x04000000u;
    gpu_wait();
    gp0(0x01000000u); /* flush GPU texture cache after restoring VRAM */
    gp0(0xE3000000u);
    gp0(0xE4000000u | (223u << 10) | 255u);
    gp0(0xE5000000u);
    GPU_GP1 = 0x05000000u;

    /* Clear stale SNES pad buffers (0x8002E0F0..FB) and $4218 latch (0x80032218).
     * Never touch 0x8002E0FC..FF (movement mask) or 0x8002E11F (control enable)! */
    *(volatile u16 *)0x80032218u = 0;
    {
        int i;
        for (i = 0; i < 6; i++)
            ((volatile u16 *)0x8002E0F0u)[i] = 0;
    }

    /* Leader changed in a town: queue a map change to the current map at the
     * leader's tile (exit request WRAM 0x112..0x117: map, x, y, 0, 0x80). */
    if (ret == 0 && is_worldmap && PARTY_SLOT[0] != leader0)
        ret = 2;
    if (ret == 0 && !is_worldmap && PARTY_SLOT[0] != leader0) {
        *(volatile u16 *)WRAM0(0x112) = *(volatile u16 *)WRAM0(0x100);
        *WRAM0(0x114) = *WRAM0(0x1803);
        *WRAM0(0x115) = *WRAM0(0x1883);
        *WRAM0(0x116) = 0;
        *WRAM0(0x117) = 0x80u;
    }

    return ret;
}
