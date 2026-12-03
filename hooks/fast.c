/* Fast replacements for hot CPU loops in Chrono Trigger (SLUS-01363). */
#include "game.h"

/* Fast MVN (0x8003b404): copy (*pCnt + 1) bytes forward across SNES banks. */
void __attribute__((section(".text.deadload"))) fast_mvn(u32 src_bank, u32 dst_bank, u16 *pSrc, u16 *pDst, u16 *pCnt)
{
    u32 c = *pCnt;
    u32 n;
    u8 *s, *d;

    if (c & 0x8000u)
        return;
    n = c + 1;
    s = (u8 *)(0x80000000u | ((src_bank & 0xFFu) << 16)) + *pSrc;
    d = (u8 *)(0x80000000u | ((dst_bank & 0xFFu) << 16)) + *pDst;
    *pCnt = 0xFFFF;
    *pSrc = (u16)(*pSrc + n);
    *pDst = (u16)(*pDst + n);

    if (d > s && d < s + n) {
        do {
            *d++ = *s++;
        } while (--n);
        return;
    }
    if (!(((u32)d ^ (u32)s) & 3)) {
        while (n && ((u32)d & 3)) {
            *d++ = *s++;
            n--;
        }
        while (n >= 4) {
            *(u32 *)d = *(const u32 *)s;
            d += 4; s += 4; n -= 4;
        }
    }
    while (n--)
        *d++ = *s++;
}

/* Fast MVP (0x8003b49c): copy (*pCnt + 1) bytes backward across SNES banks. */
void __attribute__((section(".text.fntdead"))) fast_mvp(u32 src_bank, u32 dst_bank, u16 *pSrc, u16 *pDst, u16 *pCnt)
{
    u32 c = *pCnt;
    u32 n;
    u8 *s, *d;

    if (c & 0x8000u)
        return;
    n = c + 1;
    s = (u8 *)(0x80000000u | ((src_bank & 0xFFu) << 16)) + *pSrc;
    d = (u8 *)(0x80000000u | ((dst_bank & 0xFFu) << 16)) + *pDst;
    *pCnt = 0xFFFF;
    *pSrc = (u16)(*pSrc - n);
    *pDst = (u16)(*pDst - n);

    do {
        *d-- = *s--;
    } while (--n);
}

/* Fast SNES 4bpp bitplane -> PS1 packed 4bpp tile converter (0x80038580).
 * Uses a 1 KB LUT at 0x80032E00 (verified unused across all game states including battle). */
#define BP_LUT ((u32 *)0x80032E00)

static void __attribute__((section(".text.deadmvn"))) init_bp_lut(void)
{
    u32 *lut = BP_LUT;
    int x, b;
    for (x = 0; x < 256; x++) {
        u32 v = 0;
        for (b = 0; b < 8; b++)
            if (x & (1 << (7 - b)))
                v |= 1u << (b * 4);
        lut[x] = v;
    }
}

#ifdef REGION_JP
#define CONV4BPP_BUF 0x80089B08u
#else
#define CONV4BPP_BUF 0x80087900u
#endif

void fast_conv4bpp(const u8 *src, u32 vram_word_off, u32 nbytes)
{
    u32 *lut = BP_LUT;
    u32 *dst;
    u32 n = nbytes & 0xFFFFu;
    u32 off = 0;

    if (!n)
        return;
    if (lut[1] != 0x10000000u)
        init_bp_lut();
    dst = (u32 *)(CONV4BPP_BUF + ((vram_word_off & 0xFFFFu) << 1));
    while (off < n) {
        const u8 *s = src + off;
        u8 t[32];
        int r;
        for (r = 0; r < 32; r++)
            t[r] = s[r];
        for (r = 0; r < 8; r++) {
            dst[r] = lut[t[r * 2]]
                   | (lut[t[r * 2 + 1]] << 1)
                   | (lut[t[16 + r * 2]] << 2)
                   | (lut[t[16 + r * 2 + 1]] << 3);
        }
        dst += 8;
        off += 32;
    }
}

/* Fast native replacement for Chrono Trigger's SNES LZ decompressor
 * (KOK0 0x8010361c, KAZ0 0x800d8104, MENU0 0x800d1ee4, BTL0 0x800de794). */
static inline u16 rd16(const u8 *p)
{
    return (u16)(p[0] | ((u32)p[1] << 8));
}

static inline void wr16(u8 *p, u16 v)
{
    p[0] = (u8)v;
    p[1] = (u8)(v >> 8);
}

void __attribute__((section(".text.fntdead"))) fast_snes_lz(const u8 *src_base)
{
    u8 *wram = (u8 *)0x80020000u;
    u16 src_off = rd16(wram + 0xE300);
    u16 dst_start = rd16(wram + 0xE303);
    u8 dst_bank = wram[0xE305];
    u8 *dst_base = (u8 *)(0x80000000u | ((u32)dst_bank << 16));
    u16 sp = (u16)(src_off + 2);
    u16 end = (u16)(sp + rd16(src_base + src_off));
    u8 mode = src_base[end] & 0xC0u;
    u16 dp = dst_start;
    int bits_left = 8;

    wram[0xE310] = 0;
    for (;;) {
        u8 fb;
        if (sp == end) {
            u8 cont = src_base[sp] & 0x3Fu;
            if (!cont)
                break;
            bits_left = cont;
            end = (u16)(rd16(src_base + (u16)(sp + 1)) + src_off);
            sp = (u16)(sp + 3);
            if (sp == end)
                continue;
        }
        fb = src_base[sp];
        if (!fb && bits_left == 8 && sp <= 0xFFF6u && dp <= 0xFFF7u) {
            int k;
            const u8 *s = src_base + sp + 1;
            u8 *d = dst_base + dp;
            for (k = 0; k < 8; k++)
                d[k] = s[k];
            sp = (u16)(sp + 9);
            dp = (u16)(dp + 8);
            continue;
        }
        sp++;
        for (;;) {
            if (fb & 1) {
                u16 w = (u16)(src_base[sp] | ((u32)src_base[(u16)(sp + 1)] << 8));
                u32 len = (mode ? (w >> 11) : (w >> 12)) + 3;
                u32 off = w & (mode ? 0x7FFu : 0xFFFu);
                u16 from = (u16)(dp - off);
                sp = (u16)(sp + 2);
                while (len--)
                    dst_base[dp++] = dst_base[from++];
            } else {
                dst_base[dp++] = src_base[sp++];
            }
            fb >>= 1;
            if (--bits_left == 0) {
                bits_left = 8;
                break;
            }
        }
    }
    wr16(wram + 0xE306, (u16)(dp - dst_start));
    wr16(wram + 0xE309, end);
    wr16((u8 *)0x80030181u, dp);
    *(u8 *)0x80030183u = dst_bank;
}
