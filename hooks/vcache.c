/* Verified-safe VRAM + 220 KB KOK-RAM ring cache + idle m+1 room prefetcher. */
#include "game.h"

typedef struct {
    short x, y, w, h;
} RECT;

extern int orig_LoadImage(const RECT *r, u32 *p);
extern int orig_StoreImage(const RECT *r, u32 *p);
extern int orig_ClearImage(const RECT *r, u32 R, u32 G, u32 B);
#ifdef REGION_JP
#define DrawSync ((int (*)(int))0x80053f8c)
#else
#define DrawSync ((int (*)(int))0x800530d0)
#endif

/* Packed in 16-pixel units (4 bytes each).
 * 0..15: 104.75 collision-free VRAM sectors (0 overlap across all 496 maps,
 *        DIALOG_TEXT_CANVAS 384,256,64,64, DIALOG_BORDER 512,128,32,64,
 *        KOK MONSTER stash 960,256, FONT8 960,400..511, WRIT0, AGE, VRAMBIN,
 *        or World Map/Town VRAM);
 *        tail <= 10 sectors live in 0x801CB000..0x801CFFFF (0-ref/0-diff in KOK & KAZ) -> 114.75s total!
 * 16..19: 4 pure-zero in-game VRAM sectors for NMENU VRAM-to-VRAM stash. */
static const u8 vpool16[][4] = {
    {28, 17, 16, 13}, /* 52.00s: 448,272,256,208 */
    {20, 21,  4, 11}, /* 11.00s: 320,336, 64,176 */
    {40,  0,  2, 17}, /*  8.50s: 640,  0, 32,272 */
    {44,  0,  2, 16}, /*  8.00s: 704,  0, 32,256 */
    {36,  0,  2, 12}, /*  6.00s: 576,  0, 32,192 */
    {26, 20,  2, 10}, /*  5.00s: 416,320, 32,160 */
    {28, 31, 16,  1}, /*  4.00s: 448,496,256, 16 */
    {24, 24,  2,  4}, /*  2.00s: 384,384, 32, 64 */
    {18, 28,  2,  4}, /*  2.00s: 288,448, 32, 64 */
    {28, 16,  4,  1}, /*  1.00s: 448,256, 64, 16 */
    {36, 16,  4,  1}, /*  1.00s: 576,256, 64, 16 */
    {24, 20,  2,  2}, /*  1.00s: 384,320, 32, 32 */
    {25, 28,  1,  4}, /*  1.00s: 400,448, 16, 64 */
    {36, 30,  4,  1}, /*  1.00s: 576,480, 64, 16 */
    {41, 30,  3,  1}, /*  0.75s: 656,480, 48, 16 */
    {42, 16,  2,  1}, /*  0.50s: 672,256, 32, 16 -> sum = 104.75s (+ 10s @ 0x801CB000 = 114.75s) */
    {28, 30,  4,  1}, /* NMENU stash 0: 448,480, 64, 16 */
    {32, 30,  4,  1}, /* NMENU stash 1: 512,480, 64, 16 */
    { 6, 30,  4,  1}, /* NMENU stash 2:  96,480, 64, 16 */
    {10, 30,  4,  1}, /* NMENU stash 3: 160,480, 64, 16 */
};
#define NKOK_RECTS    16
#define NPERM_RECTS   20
#define VKOK_TAIL_RAM ((u32 *)0x801CB000u)
#define VKOK_TAIL_MAX (10u << 11)

static void __attribute__((noinline, section(".text.deadmvp"))) vrect(int idx, RECT *r)
{
    const u8 *p = vpool16[idx];
    r->x = (short)(p[0] << 4);
    r->y = (short)(p[1] << 4);
    r->w = (short)(p[2] << 4);
    r->h = (short)(p[3] << 4);
}

#define DPOOL_LOW    30u
#define DPOOL_SECS   38u
#define DCACHE_SLOTS 16

typedef struct {
    u8  valid, kind, s0, ns;
    u32 off, sig;
} DSlot;
/* Lives at 0x80031800..0x800318FF (verified 100%-zero across all game states,
 * strictly disjoint from InflateSm @ 0x80033200..0x800333BF and lsub @ 0x80031000..0x800317FF). */
#define dslots ((DSlot *)0x80031800u)

/* Battle-surviving VRAM cache slots (48 B @ 0x800318C0..0x800318EF, zeroed by boot_clear):
 *   0 = Dungeon CROBGM (<=2s), 1 = Battle CROBGM (<=2s), 2 = Victory CROBGM (<=2s),
 *   3 = Current Room SUBMAP (<=18s, covers all 496/496 maps!). */
typedef struct {
    u8  valid, ns, pad0, pad1;
    u32 off, sig;
} VBSlot;
#define vbslots        ((VBSlot *)0x800318C0u)
#define dcache_keep_sub (*(u32 *)0x800318F0u)
#define vb_btl_next     (*(u8 *)0x800318F4u)

/* Strict subset of audited vpool[0..19] verified 0-diff across ALL 496 maps + ENTIRE battle.
 * Packed as {x16, y16, w_shift, nsecs}: w = 16 << w_shift, 1-sector h = 64 >> w_shift (no mul/div!). */
static const u8 vb_rects[12][4] = {
    {24, 24, 1, 2}, /* [0] VB_BGM0 (2s): vpool[7]  384,384, 32, 64 */
    {24, 20, 1, 1}, /* [1] VB_BGM1 (1s): vpool[11] 384,320, 32, 32 */
    {25, 28, 0, 1}, /* [2] VB_BGM1 (1s): vpool[12] 400,448, 16, 64 */
    {40,  0, 1, 2}, /* [3] VB_BGM2 (2s): vpool[2]t 640,  0, 32, 64 */
    {26, 20, 1, 5}, /* [4] VB_SUB  (5s): vpool[5]  416,320, 32,160 */
    {28, 31, 4, 4}, /* [5] VB_SUB  (4s): vpool[6]  448,496,256, 16 */
    {36, 30, 2, 1}, /* [6] VB_SUB  (1s): vpool[13] 576,480, 64, 16 */
    {28, 30, 2, 1}, /* [7] VB_SUB  (1s): vpool[16] 448,480, 64, 16 (NMENU stash 0) */
    {32, 30, 2, 1}, /* [8] VB_SUB  (1s): vpool[17] 512,480, 64, 16 (NMENU stash 1) */
    { 6, 30, 2, 1}, /* [9] VB_SUB  (1s): vpool[18]  96,480, 64, 16 (NMENU stash 2) */
    {10, 30, 2, 1}, /*[10] VB_SUB  (1s): vpool[19] 160,480, 64, 16 (NMENU stash 3) */
    {36,  0, 1, 4}, /*[11] VB_SUB  (4s): vpool[4]t 576,  0, 32,128 -> 18s total! */
};
static const u8 vb_r0[5] = { 0, 1, 3, 4, 12 };

static u32 vcache_kok_sig, vcache_kok_len;
static u32 vsave_off, vsave_h, vsave_total;
static const u8 *vsave_base;
static u8 vcache_kok_valid, vsave_active, vsave_idx, dcache_head;

static u32 dsave_off, dsave_h;
static const u8 *dsave_base;
static u8 dsave_active, dsave_kind, dsave_ns, dsave_s0, dsave_done;
static u32 pf_off;
static u8 pf_kind, pf_ns, pf_s0;

void __attribute__((noinline, section(".text.deadw2"))) copy_words(u32 *d, const u32 *s, u32 nw)
{
    while (nw--)
        *d++ = *s++;
}

u32 __attribute__((noinline)) calc_sig(const u8 *buf, u32 nbytes)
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

void __attribute__((section(".text.deadload"))) dcache_invalidate_ram(void)
{
    int i;
    for (i = 0; i < DCACHE_SLOTS; i++)
        dslots[i].valid = 0;
    dcache_head = 0;
    dsave_active = 0;
}

/* Keep 60 KB core (sec 0..29: 0x801BC000..0x801CAFFF, untouched by KOK/KAZ)
 * alive across World Map transitions on stock 2 MB PS1; only drop
 * upper KOK-only slots (sec 30..37: 0x801A7000..0x801AAFFF). */
void __attribute__((section(".text.dead53"))) dcache_invalidate_upper(void)
{
    int i;
    for (i = 0; i < DCACHE_SLOTS; i++)
        if (dslots[i].valid && (u32)dslots[i].s0 + (u32)dslots[i].ns > DPOOL_LOW)
            dslots[i].valid = 0;
    if (dcache_head >= DPOOL_LOW)
        dcache_head = 0;
    dsave_active = 0;
}

void __attribute__((section(".text.deadmvn"))) vcache_invalidate_kok(void)
{
    vcache_kok_valid = 0;
    vsave_active = 0;
}

void __attribute__((noinline, section(".text.dead53"))) vbcache_clear(int sub_only)
{
    int i = sub_only ? 3 : 0;
    for (; i < 4; i++)
        vbslots[i].valid = 0;
}

void __attribute__((section(".text.dead47"))) vcache_invalidate(void)
{
    vcache_invalidate_kok();
    dcache_invalidate_ram();
    vbcache_clear(0);
}

void vcache_save_begin(const u8 *src, u32 nbytes)
{
    if (nbytes > (114u << 11) || (vcache_kok_valid && vcache_kok_len == nbytes)) {
        vsave_active = 0;
        return;
    }
    vbcache_clear(0);
    vsave_base = src;
    vsave_total = nbytes;
    vsave_idx = 0;
    vsave_off = 0;
    vsave_h = 0x811C9DC5u;
    vsave_active = 1;
}

void vcache_save_upto(const u8 *ready_ptr)
{
    u32 avail;
    if (!vsave_active)
        return;
    avail = (ready_ptr >= vsave_base + vsave_total) ? vsave_total : (u32)(ready_ptr - vsave_base);
    while (vsave_idx < NKOK_RECTS && vsave_off < vsave_total) {
        RECT r;
        u32 rowb, cap, left;
        vrect((int)vsave_idx, &r);
        rowb = (u32)r.w * 2;
        cap = rowb * (u32)r.h;
        left = vsave_total - vsave_off;
        if (left < cap) {
            r.h = (short)(left / rowb);
            cap = (u32)r.h * rowb;
        }
        if (vsave_off + cap > avail)
            break;
        if (r.h > 0) {
            const u32 *w = (const u32 *)(vsave_base + vsave_off);
            u32 i, nw = cap >> 2;
            DrawSync(0);
            orig_LoadImage(&r, (u32 *)w);
            DrawSync(0);
            for (i = 0; i < nw; i += 8) {
                vsave_h ^= w[i];
                vsave_h *= 16777619u;
            }
            vsave_off += cap;
        }
        vsave_idx++;
    }
    if (vsave_idx >= NKOK_RECTS && vsave_off < vsave_total && avail >= vsave_total) {
        u32 rem = vsave_total - vsave_off;
        if (rem <= VKOK_TAIL_MAX) {
            const u32 *w = (const u32 *)(vsave_base + vsave_off);
            u32 i, nw = rem >> 2;
            copy_words(VKOK_TAIL_RAM, w, nw);
            for (i = 0; i < nw; i += 8) {
                vsave_h ^= w[i];
                vsave_h *= 16777619u;
            }
            vsave_off += rem;
        }
    }
    if (vsave_off >= vsave_total) {
        vsave_h ^= *(const u32 *)(vsave_base + vsave_total - 4);
        vsave_h *= 16777619u;
        vcache_kok_sig = vsave_h;
        vcache_kok_len = vsave_total;
        vcache_kok_valid = 1;
        vsave_active = 0;
    }
}

int vcache_load_kok(u8 *dst, u32 nbytes)
{
    u8 *base = dst;
    u32 left = nbytes;
    int i;

    if (!vcache_kok_valid || vcache_kok_len != nbytes)
        return 0;
    DrawSync(0);
    for (i = 0; i < NKOK_RECTS && left > 0; i++) {
        RECT r;
        u32 rowb, cap;
        vrect(i, &r);
        rowb = (u32)r.w * 2;
        cap = rowb * (u32)r.h;
        if (left < cap) {
            r.h = (short)(left / rowb);
            cap = (u32)r.h * rowb;
        }
        if (r.h > 0) {
            orig_StoreImage(&r, (u32 *)dst);
            DrawSync(0);
            dst += cap;
            left -= cap;
        }
    }
    DrawSync(0);
    if (left > 0 && left <= VKOK_TAIL_MAX) {
        copy_words((u32 *)dst, VKOK_TAIL_RAM, left >> 2);
        left = 0;
    }
    if (left != 0 || calc_sig(base, nbytes) != vcache_kok_sig) {
        vcache_kok_valid = 0;
        return 0;
    }
    return 1;
}

/* 38-sector (76 KB) KOK RAM pool, strictly above KOK's 496-map max heap (0x801A5F70):
 *   sec  0..29 (30s = 60 KB contiguous DMA block): 0x801BC000..0x801CAFFF (survives KOK<->KAZ!)
 *   sec 30..37 ( 8s = 16 KB):                      0x801A7000..0x801AAFFF (KOK-only)
 *   (0x801CB000..0x801CFFFF = 10s = 20 KB reserved for VKOK_TAIL_RAM!) */
static u32 * __attribute__((noinline, section(".text.fntdead"))) dpool_ptr(u32 sec)
{
    if (sec < DPOOL_LOW)
        return (u32 *)(0x801BC000u + (sec << 11));
    return (u32 *)(0x801A7000u + ((sec - DPOOL_LOW) << 11));
}

static void __attribute__((noinline)) dpool_xfer(u32 s0, u8 *buf, u32 ns, int save)
{
    u32 k;
    for (k = 0; k < ns; k++) {
        u32 *pw = dpool_ptr(s0 + k);
        u32 *bw = (u32 *)buf;
        copy_words(save ? pw : bw, save ? bw : pw, 512);
        buf += 2048;
    }
}

static void dcache_commit(u32 kind, u32 off, u32 s0, u32 ns, u32 sig)
{
    int i, free_i = 0;
    for (i = 0; i < DCACHE_SLOTS; i++)
        if (!dslots[i].valid) { free_i = i; break; }
    dslots[free_i].valid = 1;
    dslots[free_i].kind  = (u8)kind;
    dslots[free_i].s0    = (u8)s0;
    dslots[free_i].ns    = (u8)ns;
    dslots[free_i].off   = off;
    dslots[free_i].sig   = sig;
    dcache_head = (s0 + ns < DPOOL_SECS) ? (s0 + ns) : 0u;
}

static int dcache_alloc(u32 kind, u32 off, u32 ns, int is_pf)
{
    u32 s0 = dcache_head, s1;
    int i;
    if (is_pf) {
        if (s0 + ns > DPOOL_LOW) s0 = 0;
    } else if (s0 + ns > DPOOL_SECS) {
        s0 = 0;
    }
    s1 = s0 + ns;
    if (is_pf) {
        for (i = 0; i < DCACHE_SLOTS; i++) {
            DSlot *e = &dslots[i];
            if (!e->valid) continue;
            if ((e->kind == (u8)kind && e->off == off) ||
                ((e->kind == 3u || e->kind == 4u || (e->kind == 1u && e->off == dcache_keep_sub)) &&
                 (u32)e->s0 < s1 && (u32)e->s0 + (u32)e->ns > s0))
                return -1;
        }
    }
    for (i = 0; i < DCACHE_SLOTS; i++) {
        DSlot *e = &dslots[i];
        if (e->valid && ((e->kind == (u8)kind && e->off == off) ||
            ((u32)e->s0 < s1 && (u32)e->s0 + (u32)e->ns > s0)))
            e->valid = 0;
    }
    return (int)s0;
}

u8 * __attribute__((section(".text.dead52"))) dcache_pf_begin(int kind, u32 off, u32 ns)
{
    int s0 = (ns && ns <= DPOOL_LOW) ? dcache_alloc((u32)kind, off, ns, 1) : -1;
    if (s0 < 0) return 0;
    pf_kind = (u32)kind; pf_off = off; pf_ns = ns; pf_s0 = (u32)s0;
    return (u8 *)dpool_ptr((u32)s0);
}

void __attribute__((section(".text.dead47"))) dcache_pf_finish(void)
{
    dcache_commit(pf_kind, pf_off, pf_s0, pf_ns,
                  calc_sig((const u8 *)dpool_ptr(pf_s0), pf_ns << 11));
}

void __attribute__((section(".text.deadload"))) dcache_save_begin(int kind, u32 off, const u8 *src, u32 ns)
{
    int s0;
    dsave_active = 0;
    if (kind <= 0 || !ns || ns > DPOOL_SECS) return;
    s0 = dcache_alloc((u32)kind, off, ns, 0);
    if (s0 < 0) return;
    dsave_kind = (u32)kind; dsave_off = off; dsave_base = src;
    dsave_ns = ns; dsave_s0 = (u32)s0; dsave_done = 0;
    dsave_h = 0x811C9DC5u; dsave_active = 1;
}

void dcache_save_upto(const u8 *ready_ptr)
{
    u32 avail_sec;
    if (!dsave_active)
        return;
    avail_sec = (ready_ptr >= dsave_base + (dsave_ns << 11))
                    ? dsave_ns
                    : (u32)(ready_ptr - dsave_base) >> 11;
    while (dsave_done < avail_sec) {
        const u8 *p = dsave_base + (dsave_done << 11);
        const u32 *w = (const u32 *)p;
        u32 i;
        dpool_xfer(dsave_s0 + dsave_done, (u8 *)p, 1, 1);
        for (i = 0; i < 512; i += 8) {
            dsave_h ^= w[i];
            dsave_h *= 16777619u;
        }
        dsave_done++;
    }
    if (dsave_done >= dsave_ns) {
        dsave_h ^= *(const u32 *)(dsave_base + (dsave_ns << 11) - 4);
        dsave_h *= 16777619u;
        dcache_commit(dsave_kind, dsave_off, dsave_s0, dsave_ns, dsave_h);
        dsave_active = 0;
    }
}

int dcache_load(int kind, u32 off, u8 *dst, u32 ns)
{
    int i;
    if (kind <= 0 || !ns || ns > DPOOL_SECS)
        return 0;
    for (i = 0; i < DCACHE_SLOTS; i++) {
        DSlot *e = &dslots[i];
        if (!e->valid || e->kind != (u8)kind || e->off != off || e->ns != (u8)ns)
            continue;
        dpool_xfer(e->s0, dst, ns, 0);
        if (calc_sig(dst, ns << 11) == e->sig)
            return 1;
        e->valid = 0;
        return 0;
    }
    return 0;
}

/* ---- Battle-surviving VRAM cache (2 MB mode) ---- */
static void __attribute__((noinline, section(".text.deadconv")))
vb_xfer(int slot, u8 *buf, u32 s0, u32 ns, int save)
{
    int i = vb_r0[slot], end = vb_r0[slot + 1];
    u32 sec = 0;
    DrawSync(0);
    for (; i < end && sec < ns; i++) {
        const u8 *vr = vb_rects[i];
        RECT r = { (short)(vr[0] << 4), (short)(vr[1] << 4),
                   (short)(16 << vr[2]), (short)(64 >> vr[2]) };
        u32 k;
        for (k = 0; k < vr[3] && sec < ns; k++, sec++) {
            u32 *p = buf ? (u32 *)(buf + (sec << 11)) : dpool_ptr(s0 + sec);
            if (save) orig_LoadImage(&r, p);
            else      orig_StoreImage(&r, p);
            DrawSync(0);
            r.y += r.h;
        }
    }
}

static void __attribute__((noinline))
vb_put(int slot, u32 off, u8 *buf, u32 s0, u32 ns, u32 sig)
{
    VBSlot *v = &vbslots[slot];
    if (v->valid && v->off == off && v->ns == (u8)ns && v->sig == sig)
        return;
    vb_xfer(slot, buf, s0, ns, 1);
    v->valid = 1;
    v->ns = (u8)ns;
    v->off = off;
    v->sig = sig;
}

void __attribute__((noinline, section(".text.dead57"))) vbcache_evacuate(u32 sub_off)
{
    int i;
    vb_btl_next = 0;
    for (i = 0; i < DCACHE_SLOTS; i++) {
        DSlot *e = &dslots[i];
        if (!e->valid) continue;
        if (e->kind == 1u && e->off == sub_off && e->ns <= 18u)
            vb_put(3, e->off, 0, e->s0, e->ns, e->sig);
        else if (e->kind == 4u && e->ns <= 2u)
            vb_put(0, e->off, 0, e->s0, e->ns, e->sig);
    }
}

void __attribute__((noinline, section(".text.deadconv"))) vbcache_save_btl_bgm(u32 off, const u8 *src, u32 ns)
{
    if (ns && ns <= 2u) {
        int slot = 1 + (int)(vb_btl_next++ & 1u);
        vb_put(slot, off, (u8 *)src, 0, ns, calc_sig(src, ns << 11));
    }
}

int __attribute__((noinline)) vbcache_load(int kind, u32 off, u8 *dst, u32 ns)
{
    int s = (kind == 1) ? 3 : 0;
    int hi = (kind == 1) ? 4 : (kind == 4 ? 3 : 0);
    for (; s < hi; s++) {
        VBSlot *v = &vbslots[s];
        if (!v->valid || v->off != off || v->ns != (u8)ns)
            continue;
        vb_xfer(s, dst, 0, ns, 0);
        if (calc_sig(dst, ns << 11) == v->sig) {
            if (s == 1 || s == 2)
                vb_btl_next++;
            return 1;
        }
        v->valid = 0;
    }
    return 0;
}

void __attribute__((section(".text.deadmvn"))) dcache_set_keep(u32 sub_off)
{
    dcache_keep_sub = sub_off;
}

static void clear_sub(RECT r, int idx)
{
    int rx1 = r.x + r.w, ry1 = r.y + r.h;
    for (; idx < NPERM_RECTS; idx++) {
        RECT v;
        int vx1, vy1, my0, my1;
        short mh;
        vrect(idx, &v);
        vx1 = v.x + v.w; vy1 = v.y + v.h;
        if (r.x >= vx1 || rx1 <= v.x || r.y >= vy1 || ry1 <= v.y)
            continue;
        if (r.y < v.y) {
            RECT t = { r.x, r.y, r.w, (short)(v.y - r.y) };
            clear_sub(t, idx + 1);
        }
        if (ry1 > vy1) {
            RECT b = { r.x, (short)vy1, r.w, (short)(ry1 - vy1) };
            clear_sub(b, idx + 1);
        }
        my0 = r.y > v.y ? r.y : v.y;
        my1 = ry1 < vy1 ? ry1 : vy1;
        mh = (short)(my1 - my0);
        if (r.x < v.x) {
            RECT l = { r.x, (short)my0, (short)(v.x - r.x), mh };
            clear_sub(l, idx + 1);
        }
        if (rx1 > vx1) {
            RECT rt = { (short)vx1, (short)my0, (short)(rx1 - vx1), mh };
            clear_sub(rt, idx + 1);
        }
        return;
    }
    orig_ClearImage(&r, 0, 0, 0);
}

int hook_ClearImage(const RECT *r, u32 R, u32 G, u32 B)
{
    if (r->w <= 0 || r->h <= 0 || (R | G | B) || !vcache_kok_valid)
        return orig_ClearImage(r, R, G, B);
    clear_sub(*r, 0);
    return 0;
}
