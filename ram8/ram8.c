/* 8 MB RAM Mega-Cache & Whole-Dungeon/Age Prefetcher for Chrono Trigger PS1.
 *
 * Linked at 0x80200000..0x80203FFF (16 KB). Only loaded & executed when
 * 8 MB RAM (0x80200000..0x807FFFFF) is auto-detected at boot.
 *
 * Memory map (6,144 KB total above 2 MB):
 *   0x80200000 .. 0x80203FFF (  16 KB): ram8 code + data + BSS (256 slot headers)
 *   0x80204000 .. 0x802B8FFF ( 724 KB): Uncompressed KOK.BIN (blobs 0..1, 721 KB)
 *   0x802B9000 .. 0x803CFFFF (1116 KB): Uncompressed KAZ.BIN (blobs 0..1, 1112 KB)
 *   0x803D0000 .. 0x804E4FFF (1108 KB): Uncompressed BTL.BIN (blobs 0..1, 1105 KB)
 *   0x804E5000 .. 0x805207FF ( 238 KB): Permanent CROBGM.DZ (all 108 songs, direct)
 *   0x80520800 .. 0x80558FFF ( 226 KB): Permanent PLYRCHR.DZ (all 7 chars, direct)
 *   0x80559000 .. 0x807FF7FF (2714 KB = 1357 sectors): Unified SUBMAP/MONSTER/ROM/SDZ ring cache
 */
#include "game.h"

#define IDX_BTL 4
#define IDX_KOK 6
#define IDX_KAZ 9

#define MAP_S 22u
#define MAP_M 23u

#define RES_MAGIC 0x52455333u
typedef struct {
    u32 magic;
    u16 off[NFILES];
    u16 pad;
    u16 crobgm_off[109];
    u16 plyr_off[8];
    u16 rom_off[65];
    u16 map_lba[496];
    u8 map_sub_ns[496];
    u8 map_mon_ns[496];
    u8 data[1];
} ResPack;
#define RES_PACK ((const ResPack *)0x801FAB00u)

/* Uncompressed overlay buffers */
#define OVL_KOK_BASE 0x80204000u
#define OVL_KOK_MAX  0x000B5000u
#define OVL_KAZ_BASE 0x802B9000u
#define OVL_KAZ_MAX  0x00117000u
#define OVL_BTL_BASE 0x803D0000u
#define OVL_BTL_MAX  0x00115000u

/* Direct-mapped permanent CROBGM & PLYRCHR pools */
#define R8_BGM_BASE  0x804E5000u
#define R8_BGM_SECS  119u
#define R8_PLYR_BASE 0x80520800u
#define R8_PLYR_SECS 113u

/* Unified 1,357-sector (2,714 KB) ring pool for SUBMAP/MONSTER/ROM/SDZ */
#define R8_POOL_BASE 0x80559000u
#define R8_POOL_SECS 1357u
#define R8_SLOTS     256

typedef struct {
    u32 off;
    u32 sig;
    u16 s0;
    u8  valid;
    u8  kind;
    u8  ns;
    u8  pad[3];
} R8Slot;

typedef struct {
    u32 off[3];
    u32 len[3];
    u32 sig[3];
    u8  have[3];
    u8  pad;
} OvlRec;

extern u32 __bss_start[], __bss_end[];

static u32 arc_lba[4];
static OvlRec ovl[3];           /* 0=KOK, 1=KAZ, 2=BTL */
static R8Slot slots[R8_SLOTS];
static u16 pool_head;
static u8 bgm_have[108];
static u8 plyr_have[7];
static u32 bgm_sig[108];
static u32 plyr_sig[7];

/* Incremental streaming save state (copies sectors out before in-place inflate overwrites them). */
static u8 *sv_dst;
static const u8 *sv_src;
static u32 sv_off, sv_h;
static u16 sv_s0;
static u8 sv_active, sv_kind, sv_ns, sv_done;

/* Fast 8-word (32-byte) unrolled memcpy for 4-byte aligned buffers. */
static void __attribute__((noinline)) memcpy32(void *dst, const void *src, u32 nbytes)
{
    u32 *d = (u32 *)dst;
    const u32 *s = (const u32 *)src;
    u32 nw = nbytes >> 2;
    while (nw >= 8) {
        u32 w0 = s[0], w1 = s[1], w2 = s[2], w3 = s[3];
        u32 w4 = s[4], w5 = s[5], w6 = s[6], w7 = s[7];
        d[0] = w0; d[1] = w1; d[2] = w2; d[3] = w3;
        d[4] = w4; d[5] = w5; d[6] = w6; d[7] = w7;
        d += 8; s += 8; nw -= 8;
    }
    while (nw--)
        *d++ = *s++;
    {
        u8 *db = (u8 *)d;
        const u8 *sb = (const u8 *)s;
        u32 rem = nbytes & 3u;
        while (rem--)
            *db++ = *sb++;
    }
}

static u32 __attribute__((noinline)) sig_fast(const u8 *buf, u32 nbytes)
{
    const u32 *w = (const u32 *)buf;
    u32 nw = nbytes >> 2;
    u32 h = 0x811C9DC5u, i;
    for (i = 0; i < nw; i += 8) {
        h ^= w[i];
        h *= 16777619u;
    }
    if (nw) {
        h ^= w[nw - 1];
        h *= 16777619u;
    }
    return h;
}

static int ovl_slot(int idx, int k, u32 *addr, u32 *cap)
{
    if (idx == IDX_KOK) {
        if (k == 0) { *addr = OVL_KOK_BASE;            *cap = 0x84000u; return 0; }
        if (k == 1) { *addr = OVL_KOK_BASE + 0x84000u; *cap = 0x31000u; return 0; }
    } else if (idx == IDX_KAZ) {
        if (k == 0) { *addr = OVL_KAZ_BASE;            *cap = 0x70000u; return 1; }
        if (k == 1) { *addr = OVL_KAZ_BASE + 0x70000u; *cap = 0xA7000u; return 1; }
    } else if (idx == IDX_BTL) {
        if (k == 0) { *addr = OVL_BTL_BASE;            *cap = 0xB4000u; return 2; }
        if (k == 1) { *addr = OVL_BTL_BASE + 0xB4000u; *cap = 0x61000u; return 2; }
    }
    return -1;
}

void ram8_init(const u32 *al)
{
    u32 *p;
    for (p = __bss_start; p < __bss_end; p++)
        *p = 0;
    arc_lba[0] = al[0];
    arc_lba[1] = al[1];
    arc_lba[2] = al[2];
    arc_lba[3] = al[3];
}

int ram8_ovl_ready(int idx, u32 nblob)
{
    u32 addr, cap, k;
    int id = ovl_slot(idx, 0, &addr, &cap);
    if (id < 0 || nblob == 0 || nblob > 2)
        return 0;
    for (k = 0; k < nblob; k++)
        if (!ovl[id].have[k])
            return 0;
    return 1;
}

void ram8_ovl_save(int idx, int k, const u8 *src, u32 len)
{
    u32 addr, cap;
    int id = ovl_slot(idx, k, &addr, &cap);
    if (id < 0 || !len || len > cap)
        return;
    memcpy32((void *)addr, src, len);
    ovl[id].off[k] = addr;
    ovl[id].len[k] = len;
    ovl[id].sig[k] = sig_fast(src, len);
    ovl[id].have[k] = 1;
}

int ram8_ovl_load(int idx, int k, u8 *dst, u32 len)
{
    u32 addr, cap;
    int id = ovl_slot(idx, k, &addr, &cap);
    const u8 *src;
    if (id < 0 || !ovl[id].have[k] || ovl[id].len[k] != len)
        return 0;
    src = (const u8 *)addr;
    if (sig_fast(src, len) != ovl[id].sig[k]) {
        ovl[id].have[k] = 0;
        return 0;
    }
    memcpy32(dst, src, len);
    return 1;
}

static int r8_find(int kind, u32 off)
{
    int i;
    for (i = 0; i < R8_SLOTS; i++)
        if (slots[i].valid && slots[i].kind == (u8)kind && slots[i].off == off)
            return i;
    return -1;
}

static int r8_has(int kind, u32 off)
{
    if (kind == 4) {
        u32 r = off / 10u;
        return r < 108u && bgm_have[r];
    }
    if (kind == 5) {
        u32 r = off / 24u;
        return r < 7u && plyr_have[r];
    }
    return r8_find(kind, off) >= 0;
}

int ram8_arc_load(int kind, u32 off, u8 *dst, u32 ns)
{
    const ResPack *rp = RES_PACK;
    u32 nbytes = ns << 11;
    if (!ns)
        return 0;
    if (kind == 4 && rp->magic == RES_MAGIC) {
        u32 r = off / 10u;
        if (r < 108u && bgm_have[r]) {
            u32 s0 = rp->crobgm_off[r];
            if (s0 + ns <= R8_BGM_SECS) {
                const u8 *src = (const u8 *)(R8_BGM_BASE + (s0 << 11));
                if (sig_fast(src, nbytes) == bgm_sig[r]) {
                    memcpy32(dst, src, nbytes);
                    return 1;
                }
                bgm_have[r] = 0;
            }
        }
        return 0;
    }
    if (kind == 5 && rp->magic == RES_MAGIC) {
        u32 r = off / 24u;
        if (r < 7u && plyr_have[r]) {
            u32 s0 = rp->plyr_off[r];
            if (s0 + ns <= R8_PLYR_SECS) {
                const u8 *src = (const u8 *)(R8_PLYR_BASE + (s0 << 11));
                if (sig_fast(src, nbytes) == plyr_sig[r]) {
                    memcpy32(dst, src, nbytes);
                    return 1;
                }
                plyr_have[r] = 0;
            }
        }
        return 0;
    }
    {
        int i = r8_find(kind, off);
        if (i >= 0 && slots[i].ns == (u8)ns) {
            const u8 *src = (const u8 *)(R8_POOL_BASE + ((u32)slots[i].s0 << 11));
            if (sig_fast(src, nbytes) == slots[i].sig) {
                memcpy32(dst, src, nbytes);
                return 1;
            }
            slots[i].valid = 0;
        }
    }
    return 0;
}

void ram8_arc_save_begin(int kind, u32 off, const u8 *src, u32 ns)
{
    const ResPack *rp = RES_PACK;
    u32 s0, s1;
    int i;
    sv_active = 0;
    if (kind <= 0 || !ns || ns > 64u)
        return;
    if (kind == 4 && rp->magic == RES_MAGIC) {
        u32 r = off / 10u;
        if (r >= 108u || bgm_have[r])
            return;
        s0 = rp->crobgm_off[r];
        if (s0 + ns > R8_BGM_SECS)
            return;
        sv_dst = (u8 *)(R8_BGM_BASE + (s0 << 11));
        sv_s0 = (u16)r;
    } else if (kind == 5 && rp->magic == RES_MAGIC) {
        u32 r = off / 24u;
        if (r >= 7u || plyr_have[r])
            return;
        s0 = rp->plyr_off[r];
        if (s0 + ns > R8_PLYR_SECS)
            return;
        sv_dst = (u8 *)(R8_PLYR_BASE + (s0 << 11));
        sv_s0 = (u16)r;
    } else {
        if (r8_find(kind, off) >= 0)
            return;
        s0 = pool_head;
        if (s0 + ns > R8_POOL_SECS)
            s0 = 0;
        s1 = s0 + ns;
        for (i = 0; i < R8_SLOTS; i++)
            if (slots[i].valid && (u32)slots[i].s0 < s1 && (u32)slots[i].s0 + (u32)slots[i].ns > s0)
                slots[i].valid = 0;
        sv_dst = (u8 *)(R8_POOL_BASE + (s0 << 11));
        sv_s0 = (u16)s0;
    }
    sv_src = src;
    sv_off = off;
    sv_kind = (u8)kind;
    sv_ns = (u8)ns;
    sv_done = 0;
    sv_h = 0x811C9DC5u;
    sv_active = 1;
}

void ram8_arc_save_upto(const u8 *ready_ptr)
{
    u32 avail;
    if (!sv_active)
        return;
    avail = (ready_ptr >= sv_src + ((u32)sv_ns << 11))
                ? (u32)sv_ns
                : (u32)(ready_ptr - sv_src) >> 11;
    while (sv_done < avail) {
        const u8 *p = sv_src + ((u32)sv_done << 11);
        const u32 *w = (const u32 *)p;
        u32 i;
        memcpy32(sv_dst + ((u32)sv_done << 11), p, 2048u);
        for (i = 0; i < 512; i += 8) {
            sv_h ^= w[i];
            sv_h *= 16777619u;
        }
        sv_done++;
    }
    if (sv_done >= sv_ns) {
        sv_h ^= *(const u32 *)(sv_dst + ((u32)sv_ns << 11) - 4u);
        sv_h *= 16777619u;
        if (sv_kind == 4) {
            bgm_sig[sv_s0] = sv_h;
            bgm_have[sv_s0] = 1;
        } else if (sv_kind == 5) {
            plyr_sig[sv_s0] = sv_h;
            plyr_have[sv_s0] = 1;
        } else {
            int i, free_i = 0;
            u32 s1 = (u32)sv_s0 + (u32)sv_ns;
            for (i = 0; i < R8_SLOTS; i++)
                if (!slots[i].valid) { free_i = i; break; }
            slots[free_i].valid = 1;
            slots[free_i].kind  = sv_kind;
            slots[free_i].ns    = sv_ns;
            slots[free_i].s0    = sv_s0;
            slots[free_i].off   = sv_off;
            slots[free_i].sig   = sv_h;
            pool_head = (u16)((s1 < R8_POOL_SECS) ? s1 : 0u);
        }
        sv_active = 0;
    }
}

void ram8_pf_commit(int kind, u32 off, const u8 *stage, u32 ns)
{
    ram8_arc_save_begin(kind, off, stage, ns);
    ram8_arc_save_upto(stage + (ns << 11));
}

/* Helper to emit one prefetch candidate: out[4] = { lba, ns, kind, off }. */
static int try_map(const ResPack *rp, u32 pm, u32 *out)
{
    u32 ns;
    if (pm >= 496u || !arc_lba[3])
        return 0;
    ns = rp->map_sub_ns[pm];
    if (ns && ns <= 40u && !r8_has(1, pm * MAP_S)) {
        out[0] = arc_lba[3] + rp->map_lba[pm];
        out[1] = ns;
        out[2] = 1;
        out[3] = pm * MAP_S;
        return 1;
    }
    ns = rp->map_mon_ns[pm];
    if (ns && ns <= 40u && !r8_has(2, pm * MAP_M)) {
        out[0] = arc_lba[3] + rp->map_lba[pm] + rp->map_sub_ns[pm];
        out[1] = ns;
        out[2] = 2;
        out[3] = pm * MAP_M;
        return 1;
    }
    return 0;
}

static int try_plyr(const ResPack *rp, u32 *out)
{
    u32 r;
    if (!arc_lba[1])
        return 0;
    for (r = 0; r < 7u; r++) {
        if (!plyr_have[r]) {
            u32 ns = rp->plyr_off[r + 1] - rp->plyr_off[r];
            if (ns && ns <= 40u) {
                out[0] = arc_lba[1] + rp->plyr_off[r];
                out[1] = ns;
                out[2] = 5;
                out[3] = r * 24u;
                return 1;
            }
        }
    }
    return 0;
}

/* mode=1: KOK (dungeon/town, cur_map = current map ID)
 * mode=2: KAZ (world map, cur_map = *(u16*)0x8002E100 world map ID)
 * Returns 1 and fills out[4] = { lba, ns, kind, off }, or 0 when all prefetched. */
int ram8_pf_pick(int mode, u32 cur_map, u32 *out)
{
    const ResPack *rp = RES_PACK;
    if (rp->magic != RES_MAGIC)
        return 0;
    if (mode == 1) {
        static const signed char deltas[] = {
             1, -1,  2,  3,  4,  5,  6,  7,  8, -2, -3, -4,
             9, 10, 11, 12, 13, 14, 15, 16
        };
        int i;
        for (i = 0; i < (int)sizeof(deltas); i++) {
            int pm = (int)cur_map + (int)deltas[i];
            if (pm >= 0 && pm < 496 && try_map(rp, (u32)pm, out))
                return 1;
        }
        return try_plyr(rp, out);
    }
    if (mode == 2) {
        /* World Map: first prefetch all 7 party characters, then key locations of the current Era! */
        u32 base = 0, cnt = 0, i;
        if (try_plyr(rp, out))
            return 1;
        if (cur_map == 0x01F0u) { base = 0x000u; cnt = 16u; }      /* 1000 A.D. */
        else if (cur_map == 0x01F1u) {                             /* 600 A.D.: Cathedral FIRST, then Truce/Guardia */
            for (i = 0x81u; i <= 0x89u; i++)
                if (try_map(rp, i, out)) return 1;
            base = 0x070u; cnt = 16u;
        }
        else if (cur_map == 0x01F2u) { base = 0x0D0u; cnt = 16u; } /* 2300 A.D. */
        else if (cur_map == 0x01F3u) { base = 0x110u; cnt = 16u; } /* 65M B.C. */
        else if (cur_map == 0x01F4u) { base = 0x140u; cnt = 18u; } /* 12000 B.C. */
        else if (cur_map == 0x01F5u) { base = 0x160u; cnt = 16u; } /* Dark Ages */
        else if (cur_map == 0x01F6u) { base = 0x1D0u; cnt = 4u;  } /* End of Time */
        for (i = 0; i < cnt; i++)
            if (try_map(rp, base + i, out))
                return 1;
    }
    return 0;
}
