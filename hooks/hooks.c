/* Load-time hooks for Chrono Trigger (SLUS-01363).
 *
 * Linked at 0x80099F30, inside the PsyQ debug-font buffers (FntOpen is never
 * called, so these 17 KB stay unused all game). The grown exe carries this
 * code; boot_clear() zeroes the BSS the original clear no longer covers.
 */
#include "game.h"

#define IDX_ROM 2
#define IDX_BTL 4
#define IDX_KOK 6
#define IDX_PLYRCHR 8
#define IDX_KAZ 9
#define IDX_MENU 11
#ifdef REGION_JP
#define IDX_SUBMAP 28
#define IDX_MONSTER 29
#define IDX_CROBGM 32
#define NSDZ 15
#define GP_BASE 0x80064790u
#define KOK_MODE_OFF 0x148u
#define WATCHDOG_OFF 0x19cu
#define CD_QHEAD_OFF 0x1b0u
#define CD_PTR_OFF 0x1ccu
#define ENTRY_PROBE 0x80035FE8u
#define CD_BUSY ((int (*)(int))0x8003c144)
#define FRAME_SVC ((void (*)(void))0x8003fdac)
#define DISPATCH ((int (*)(void))0x8003da3c)
#define IN_CALLBACK (*(volatile u16 *)0x8005C7E2)
#define VCOUNT (*(volatile int *)0x8005D8A8)
#define g_printf ((int (*)(const char *, ...))0x800504d8)
#define TIMEOUT_STR ((const char *)0x80035ae0)
#define ChangeClearPAD ((void (*)(int))0x80058940)
#define ChangeClearRCnt ((void (*)(int, int))0x80058960)
#define MC_DRAW_ADDR 0x800A5984u
#define SPU_REV_MODE (*(volatile u32 *)0x8005B96Cu)
#define SPU_REV_PARAM ((const u8 *)0x8005BF8Cu)
#define ORIG_SET_REV_ATTR ((void (*)(const void *))0x800488D0u)
#define ORIG_SET_REV_DEPTH ((void (*)(int, int))0x8004A850u)
#define ORIG_CLEAR_REV_AREA ((int (*)(int))0x80048E20u)
#else
#define IDX_SUBMAP 29
#define IDX_MONSTER 30
#define IDX_CROBGM 33
#define NSDZ 14
#define GP_BASE 0x8006258Cu
#define KOK_MODE_OFF 0x144u
#define WATCHDOG_OFF 0x198u
#define CD_QHEAD_OFF 0x1acu
#define CD_PTR_OFF 0x1c8u
#define ENTRY_PROBE 0x80035E98u
#define CD_BUSY ((int (*)(int))0x8003c1a8)
#define FRAME_SVC ((void (*)(void))0x8003fe10)
#define DISPATCH ((int (*)(void))0x8003daa0)
#define IN_CALLBACK (*(volatile u16 *)0x8005A5DE)
#define VCOUNT (*(volatile int *)0x8005B6A4)
#define g_printf ((int (*)(const char *, ...))0x80050c3c)
#define TIMEOUT_STR ((const char *)0x80035aa0)
#define ChangeClearPAD ((void (*)(int))0x800565b4)
#define ChangeClearRCnt ((void (*)(int, int))0x800565d4)
#define MC_DRAW_ADDR 0x800A376Cu
#define SPU_REV_MODE (*(volatile u32 *)0x80059798u)
#define SPU_REV_PARAM ((const u8 *)0x80059DB8u)
#define ORIG_SET_REV_ATTR ((void (*)(const void *))0x80048954u)
#define ORIG_SET_REV_DEPTH ((void (*)(int, int))0x8004A8D4u)
#define ORIG_CLEAR_REV_AREA ((int (*)(int))0x80048EA4u)
#endif
#define MAP_S 22
#define MAP_M 23
#define TAIL_BUF ((u8 *)0x800339B0u)

/* Music echo mode stored in WRAM2(0x298F) (saved & loaded on PS1 Memory Card!):
 * 0 = SNES (96ms clean delay), 1 = DRY (off), 2 = PSX (original).
 * Shared runtime reverb state lives at 0x800341B0 (strictly inside zeroed scratch, far from PSIO). */
typedef struct {
    short orig_l, orig_r;
    u8    applied;
    u8    has_depth;
    u8    pad[2];
    void (*sync_fn)(void);
} MusicState;
#define MUSIC_ST  ((volatile MusicState *)0x800341B0u)
#define CFG_MUSIC ((volatile u8 *)0x8002098Fu)
static inline u8 music_mode_get(void) { u8 m = *CFG_MUSIC & 3u; return m < 3u ? m : 0u; }

/* Embedded small files + archive tables pack loaded once at boot into
 * 0x801FAB00 (<= 7 KB = 4 sectors, strictly above SLUS sound engine 0x801EC000..0x801FA97E
 * and below spad_stack 0x801FC700). */
#define RES_NONE 0xFFFF
#define RES_MAGIC 0x52455333u
typedef struct {
    u32 magic;
    u16 off[RES_OFF_SLOTS];
    u16 pad;
    u16 crobgm_off[109];
    u16 plyr_off[8];
    u16 rom_off[65];
    u16 map_lba[496];
    u8 map_sub_ns[496];
    u8 map_mon_ns[496];
    u8 data[1];
} ResPack;
#define RES_PACK ((ResPack *)0x801FAB00u)
u32 res_lba __attribute__((section(".data"))) = 0;
u32 res_nsect __attribute__((section(".data"))) = 0;
u32 nmenu_cfg[4] __attribute__((section(".data"))) = {0, 0, 0, 0}; /* lba, nsect, raw, sig */
u32 arc_lba[4] __attribute__((section(".data"))) = {0, 0, 0, 0};
u32 ram8_cfg[2] __attribute__((section(".data"))) = {0, 0};       /* lba, nsect */
extern int lz_orig(const void *src, void *dst);
extern u32 calc_sig(const u8 *buf, u32 nbytes);
extern void copy_words(u32 *d, const u32 *s, u32 nw);
extern void bios_flush_cache(void);
#define NOLIM ((const u8 *)0xFFFFFFF0)

/* 8 MB RAM Mega-Cache module entry points (0x80200000 jump table, active only when r8_ok). */
#define R8_MAGIC         0x384D4152u
#define r8_init          ((void (*)(const u32 *))0x80200004u)
#define r8_ovl_ready     ((int  (*)(int, u32))0x8020000Cu)
#define r8_ovl_save      ((void (*)(int, int, const u8 *, u32))0x80200014u)
#define r8_ovl_load      ((int  (*)(int, int, u8 *, u32))0x8020001Cu)
#define r8_arc_load      ((int  (*)(int, u32, u8 *, u32))0x80200024u)
#define r8_arc_save_beg  ((void (*)(int, u32, const u8 *, u32))0x8020002Cu)
#define r8_arc_save_upto ((void (*)(const u8 *))0x80200034u)
#define r8_pf_pick       ((int  (*)(int, u32, u32 *))0x8020003Cu)
#define r8_pf_commit     ((void (*)(int, u32, const u8 *, u32))0x80200044u)
#define R8_PF_STAGE      ((u8 *)0x801BC000u)

/* Streamed overlays: a whole-file load of one of these reads a DEFLATE copy
 * (dz) into the top of the original file's footprint instead, and the
 * game's own LZ16 calls on that footprint decode the matching blob from it
 * while the rest is still arriving. Lba is filled in after the layout. */
#define NDZ 4
#define MAXBLOB 3
typedef struct {
    u16 idx, nsect;             /* table index, dz sectors */
    u32 lba;
    u32 orig;                   /* original file bytes (its footprint) */
    u32 nblob;
    u32 orig_off[MAXBLOB], comp_off[MAXBLOB], raw[MAXBLOB];
} DzEnt;
extern DzEnt dz_cfg[NDZ];

typedef struct {
    u8 idx, ns;
    u16 lba;
} SdzEnt;
extern SdzEnt sdz_cfg[NSDZ];

#ifdef LOG_LOAD
#define LOGN 32
#define load_log ((u32 *)0x800341E0u)
u32 load_log_pos;

static void __attribute__((noinline)) log4(u32 a, u32 b, u32 c, int flags)
{
    u32 *e = &load_log[(load_log_pos % LOGN) * 4];
    e[0] = a;
    e[1] = b;
    e[2] = c;
    e[3] = (flags << 24) | (VSync(-1) & 0xFFFFFF);
    load_log_pos++;
}
#else
#define log4(a, b, c, f) ((void)0)
#endif
#define log_load log4


static void __attribute__((noinline, section(".text.deadmvp"))) copy4(u8 *d, const u8 *s) { d[0]=s[0]; d[1]=s[1]; d[2]=s[2]; d[3]=s[3]; }

/* Replacement for 0x8003b7e8 load(name, dst, nsect, offset, wait).
 * nsect <= 0 loads the whole file (offset ignored, as in the original). */
static struct {
    DzEnt *e;
    u8 *d, *s, *end;            /* footprint, staging start/end */
    u32 nsect;                  /* sectors to read */
    u32 cache_off;
    u32 pf_cur_map;
    u32 pf_r8_off;
    int pf_v;
    u8 reading, pending, single, cache_kind;
    u8 kok_active, kaz_active, pf_active, pf_step, pf_idle;
    u8 ovl_hit, r8_probed, r8_ok, pf_r8_kind, pf_r8_ns;
    u8 from_btl, skip_vsave;
    u8 loc[4];
} st;

#define CD_PTR (*(u8 *volatile *)(GP_BASE + CD_PTR_OFF))  /* next sector goes here */
static void dispatch_now(void);
static void cd_service(int *v);
static void stream_finish(void);
static int stream_kick(void);
static void __attribute__((noinline)) single_decode(void);
const u8 *in_more(const u8 *p);
static int __attribute__((noinline)) stream_inflate(u8 *dst, const u8 *src);

extern void vcache_invalidate_kok(void);
extern void vcache_invalidate(void);
extern void dcache_invalidate_ram(void);
extern void dcache_invalidate_upper(void);
extern int vcache_has_kok(u32 nbytes);
extern void vcache_save_begin(const u8 *src, u32 nbytes);
extern void vcache_save_upto(const u8 *ready_ptr);
extern int vcache_load_kok(u8 *dst, u32 nbytes);
extern void dcache_save_begin(int kind, u32 off, const u8 *src, u32 ns);
extern void dcache_save_upto(const u8 *ready_ptr);
extern int dcache_load(int kind, u32 off, u8 *dst, u32 ns);
extern u8 *dcache_pf_begin(int kind, u32 off, u32 ns);
extern void dcache_pf_finish(void);
extern void vbcache_evacuate(u32 sub_off);
extern void vbcache_save_btl_bgm(u32 off, const u8 *src, u32 ns);
extern int vbcache_load(int kind, u32 off, u8 *dst, u32 ns);
extern void vbcache_clear(int sub_only);
extern void dcache_set_keep(u32 sub_off);

static void * __attribute__((noinline)) stream_load(int k, u8 *dst)
{
    DzEnt *e = &dz_cfg[k];

    if (!dst)
        dst = g_malloc(e->orig);
    if (!dst)
        return 0;
    st.e = e;
    st.d = dst;
    st.nsect = e->nsect;
    st.s = dst + e->orig - (e->nsect << 11);
    st.end = st.s + (e->nsect << 11);
    st.single = 0;
    st.cache_kind = 0;
    st.ovl_hit = 0;
    if (st.r8_ok && r8_ovl_ready(e->idx, e->nblob)) {
        st.ovl_hit = 1;
        st.reading = 0;
        st.pending = 0;
        log_load(e->idx, e->nsect, 0, 0xB0);
        return dst;
    }
    if (!st.r8_ok && e->idx == IDX_KOK && vcache_load_kok(st.s, e->nsect << 11)) {
        st.reading = 0;
        st.pending = 0;
        log_load(e->idx, e->nsect, 0, 0xA0);
        return dst;
    }
    st.reading = 1;
    st.pending = 1;
    log_load(e->idx, e->nsect, 0, 0x20);
    CdIntToPos(e->lba, st.loc);
    stream_kick();
#ifdef STREAM_TEST
    stream_finish();
#endif
    return dst;
}

static void __attribute__((noinline)) single_decode(void)
{
    if (!st.single)
        return;
    if (st.cache_kind) {
        if (st.r8_ok)
            r8_arc_save_beg(st.cache_kind, st.cache_off, st.s, st.nsect);
        else if (st.kok_active)
            dcache_save_begin(st.cache_kind, st.cache_off, st.s, st.nsect);
    }
    in_more(st.s + 4);
    {
        u32 c0_off = *(const u16 *)(st.s);
        u32 c1_len = *(const u16 *)(st.s + 2);
        stream_inflate(st.d, st.s + c0_off);
        stream_finish();
        if (st.cache_kind) {
            if (st.r8_ok)
                r8_arc_save_upto(st.end);
            else if (st.kok_active)
                dcache_save_upto(st.end);
            else if (st.from_btl && st.cache_kind == 4)
                vbcache_save_btl_bgm(st.cache_off, st.s, st.nsect);
            st.cache_kind = 0;
        }
        copy_words((u32 *)TAIL_BUF, (const u32 *)(st.end - c1_len), c1_len >> 2);
        stream_inflate(st.end - 2048, TAIL_BUF);
    }
    st.single = 0;
}

static void * __attribute__((noinline)) single_stream_load(int idx, u8 *dst, u32 lba, u32 ns, u32 rsz, int wait, int orig_off)
{
    int ckind = 0, hit = 0;
    if (!dst) {
        dst = g_malloc(rsz);
        if (!dst)
            return 0;
    }
    if (st.r8_ok || st.kok_active) {
        if (idx == IDX_SUBMAP)
            ckind = 1;
        else if (idx == IDX_MONSTER)
            ckind = 2;
        else if (idx == IDX_ROM)
            ckind = 3;
        else if (idx == IDX_CROBGM)
            ckind = 4;
        else if (st.r8_ok)
            ckind = (idx == IDX_PLYRCHR) ? 5 : 6;
    } else if (st.from_btl && idx == IDX_CROBGM) {
        ckind = 4;
    }
    st.e = 0;
    st.d = dst;
    st.nsect = ns;
    st.s = dst + rsz - (ns << 11);
    st.end = dst + rsz;
    st.single = 1;
    if (ckind) {
        if (st.r8_ok)
            hit = r8_arc_load(ckind, (u32)orig_off, st.s, ns);
        else if (st.kok_active && dcache_load(ckind, (u32)orig_off, st.s, ns))
            hit = 1;
        else if (vbcache_load(ckind, (u32)orig_off, st.s, ns)) {
            hit = 1;
            if (st.kok_active) {
                dcache_save_begin(ckind, (u32)orig_off, st.s, ns);
                dcache_save_upto(st.end);
            }
        }
    }
    if (hit) {
        st.reading = 0;
        st.pending = 0;
        st.cache_kind = 0;
        log_load(idx, ns, orig_off, 0xA0 | (wait ? 2 : 0));
        if (wait)
            single_decode();
        return dst;
    }
    st.reading = 1;
    st.pending = 1;
    st.cache_kind = ckind;
    st.cache_off = (u32)orig_off;
    log_load(idx, ns, orig_off, 0x20 | (wait ? 2 : 0));
    CdIntToPos(lba, st.loc);
    stream_kick();
    if (wait)
        single_decode();
    return dst;
}

/* Queue the pending read once the drive has nothing else queued: progress
 * is then CD_PTR inside [st.s, st.end), with no other read in between.
 * Waiting for that here would freeze the game (it keeps animating, e.g. a
 * fade, while the original queues the load behind the busy drive), so the
 * read starts later from whoever looks first: the vsync wait, the decoder
 * or the next load. Returns 1 while still pending. */
static void __attribute__((noinline)) cd_issue(void *dst, u32 nsect, u8 *loc)
{
    while (cdq_pause(0) == -1)
        VSync(0);
    while (cdq_read(dst, nsect, loc) == -1)
        VSync(0);
}

static int stream_kick(void)
{
    if (!st.pending)
        return 0;
    if (CD_BUSY(0x40))
        return 1;
    st.pending = 0;             /* before VSync below can re-enter */
    CD_PTR = st.s;
    cd_issue(st.s, st.nsect, st.loc);
    return 0;
}

/* inflate's input callback: block until bytes past p have arrived. */
static void cache_save_upto(const u8 *a)
{
    if (st.r8_ok)
        r8_arc_save_upto(a);
    else {
        vcache_save_upto(a);
        dcache_save_upto(a);
    }
}

const u8 *in_more(const u8 *p)
{
    int v = VSync(-1);
    for (;;) {
        u8 *a;
        if (stream_kick()) {
            cd_service(&v);
            continue;
        }
        if (!st.reading || !CD_BUSY(0x40)) {
            cache_save_upto(st.end);
            return NOLIM;
        }
        a = CD_PTR;
        if (a >= st.end) {
            cache_save_upto(st.end);
            return NOLIM;
        }
        if (a >= st.s) {
            cache_save_upto(a);
            if (a - 16 > p)
                return a - 16;
        }
        cd_service(&v);
    }
}

static void stream_finish(void)
{
    int v = VSync(-1);
    while (st.reading && (stream_kick() || CD_BUSY(0x40)))
        cd_service(&v);
    st.reading = 0;
}

/* PS2 POPS (POPStarter/OPL) runtime detector (pepa-tools c/psx_host.h):
 * COP0 PRid ($15) == 0x00000200 on PS2 POPS, 0x00000002 on PS1/MiSTer/emulators. */
static inline int on_pops(void)
{
#ifdef PSX_HOST_FORCE_POPS
    return 1;
#else
    u32 p;
    __asm__ volatile("mfc0 %0, $15" : "=r"(p));
    return p == 0x200u;
#endif
}

/* Fast word-zero helper for trimmed trailing BSS zeroes. */
static void __attribute__((section(".text.deadvw"))) zero_fast(u8 *d, u32 n)
{
    while (n && ((u32)d & 3)) { *d++ = 0; n--; }
    while (n >= 4) { *(u32 *)d = 0; d += 4; n -= 4; }
    while (n--) *d++ = 0;
}

/* Streamed blobs: direct lookup tables + ltab/dtab in PS1 zero-wait-state
 * scratchpad (0x1F800000..0x1F800370, saved/restored across inflate via 0x80033400). */
extern const u32 inflate_ldtabs[59];
static int __attribute__((noinline)) stream_inflate(u8 *dst, const u8 *src)
{
    u32 *spad = (u32 *)0x1F800000u;
    u32 *save = (u32 *)0x80033400u;
    int i, n;
    Tabs tb;

    tb.lfast = (u16 *)0x1F800000u;
    tb.dfast = (u16 *)0x1F800200u;
    tb.lsym = (u16 *)0x80033770u;
    tb.lsub = (u16 *)0x80031000u;
    tb.lfb = 8;
    tb.dfb = 6;

    for (i = 0; i < 220; i++)
        save[i] = spad[i];
    for (i = 0; i < 59; i++)
        spad[160 + i] = inflate_ldtabs[i];
    n = inflate(dst, src, st.reading ? st.s : NOLIM, &tb);
    for (i = 0; i < 220; i++)
        spad[i] = save[i];
    bios_flush_cache();
    return n;
}

/* Replacement for the LZ16 decompressor 0x80047044(src, dst). */
int hook_lz(const u8 *src, u8 *dst)
{
    DzEnt *e = st.e;
    int k;

    if (e)
        for (k = 0; k < (int)e->nblob; k++)
            if (src == st.d + e->orig_off[k]) {
                int n;
                if (st.ovl_hit && r8_ovl_load(e->idx, k, dst, e->raw[k])) {
                    if (k == 0)
                        bios_flush_cache();
                    log4((u32)src, (u32)dst, k, 0xB1);
                    return e->raw[k];
                }
                if (st.ovl_hit) {
                    /* The cached copy failed its signature. stream_load skipped the
                     * disc read on the cache hit, so read the overlay now. */
                    st.ovl_hit = 0;
                    st.reading = 1;
                    st.pending = 1;
                    CdIntToPos(e->lba, st.loc);
                    stream_kick();
                }
                if (!st.r8_ok && !st.skip_vsave && e->idx == IDX_KOK && k == 0 && st.reading && *(volatile u32 *)(GP_BASE + KOK_MODE_OFF) != 1u)
                    vcache_save_begin(st.s, e->nsect << 11);
                if (!st.r8_ok && e->idx == IDX_KOK && k == 1 && st.reading)
                    vcache_save_upto(CD_BUSY(0x40) ? CD_PTR : st.end);
                log4((u32)src, (u32)dst, k, 0x41);
                n = stream_inflate(dst, st.s + e->comp_off[k]);
                if (n >= 0 && (u32)n < e->raw[k])
                    zero_fast(dst + n, e->raw[k] - (u32)n);
                if (st.r8_ok)
                    r8_ovl_save(e->idx, k, dst, e->raw[k]);
                log4((u32)src, (u32)dst, k, 0x42);
                if (k == (int)e->nblob - 1) {
                    stream_finish();
                    if (!st.r8_ok && e->idx == IDX_KOK)
                        vcache_save_upto(st.end);
                }
                return e->raw[k];
            }
    log4((u32)src, (u32)dst, (u32)__builtin_return_address(0), 0x40);
    return lz_orig(src, dst);
}

static void __attribute__((noinline)) cd_quiesce(void)
{
    if (st.pf_active) {
        int v = VSync(-1);
        while (CD_BUSY(0x40))
            cd_service(&v);
        if (st.r8_ok)
            r8_pf_commit(st.pf_r8_kind, st.pf_r8_off, R8_PF_STAGE, st.pf_r8_ns);
        else
            dcache_pf_finish();
        st.pf_active = 0;
    }
    if (st.single)
        single_decode();
    else
        stream_finish();
    st.e = 0;
    st.ovl_hit = 0;
    cd_stop_stream();
}

static void __attribute__((noinline)) ram8_boot(void)
{
    const volatile u32 *c = (const volatile u32 *)ENTRY_PROBE;
    volatile u32 *lo = (volatile u32 *)0x80033300u, *hi;
    u32 l, keep;
    int i, k, ok = 1;

    st.r8_probed = 1;
    if (!ram8_cfg[0] || !ram8_cfg[1])
        return;
    *(volatile u32 *)0x1F801060u = 0x00000B88u;
    (void)*(volatile u32 *)0xBFC00000u;
    /* Read-only mirror check first (immune to real R3000A 4-word write buffer). */
    for (i = 0; i < 32 && c[i] == c[i + (0x200000u >> 2)]; i++)
        ;
    if (i == 32)
        return;
    l = *lo;
    for (k = 1; k < 4 && ok; k++) {
        hi = lo + k * (0x200000u >> 2);
        keep = *hi;
        *hi = l ^ 0x5AA5C33Cu;
        (void)*(volatile u32 *)0xBFC00000u;
        if (*hi != (l ^ 0x5AA5C33Cu) || *lo != l)
            ok = 0;
        *lo = l;
        *hi = keep;
        (void)*(volatile u32 *)0xBFC00000u;
    }
    if (ok) {
        u8 loc[4];
        u32 *src = (u32 *)R8_PF_STAGE;
        u32 *dst = (u32 *)0x80200000u;
        CdIntToPos(ram8_cfg[0], loc);
        cd_issue(src, ram8_cfg[1], loc);
        cd_wait_idle();
        copy_words(dst, src, ram8_cfg[1] << 9);
        bios_flush_cache();
        if (*(volatile u32 *)0x80200000u == R8_MAGIC) {
            r8_init(arc_lba);
            st.r8_ok = 1;
        }
    }
}

static void __attribute__((noinline)) nmenu_ensure(void)
{
    u8 loc[4];
    u8 *base = (u8 *)0x801E4000u;
    u32 *c = nmenu_cfg;
    if (!c[0])
        return;
    if (*(volatile u32 *)base == 0x4E4D454Eu && calc_sig(base, c[2]) == c[3])
        return;
    {
        u8 *stage = (u8 *)(0x801F0000u - (c[1] << 11));
        CdIntToPos(c[0], loc);
        cd_issue(stage, c[1], loc);
        cd_wait_idle();
        stream_inflate(base, stage);
    }
}

int hook_nmenu(int is_worldmap)
{
    if (!nmenu_cfg[0])
        return 1;
    cd_quiesce();
    if (!st.r8_ok)
        vbcache_clear(1);
    nmenu_ensure();
    if (*(volatile u32 *)0x801E4000u != 0x4E4D454Eu)
        return 1;
    return ((int (*)(int))0x801E4004u)(is_worldmap);
}

static int __attribute__((noinline, section(".text.deadw1"))) div_exact(int off, u32 ns, u32 lim)
{
    u32 u = (u32)off, q;
    if (off < 0)
        return -1;
    q = u / ns;
    return (q < lim && q * ns == u) ? (int)q : -1;
}

void *hook_load(const char *name, u8 *dst, int nsect, int offset, int wait)
{
    char buf[64];
    u8 loc[4];
    int i, k, whole;

    g_strcpy(buf, name);
    name_normalize(buf);
    for (i = 0; i < NFILES; i++)
        if (g_strcmp(FILES[i].name, buf) == 0)
            break;
    if (i == NFILES)
        return 0;

    ResPack *rp = RES_PACK;
    whole = nsect <= 0;
    cd_quiesce();
    if (res_lba && rp->magic != RES_MAGIC) {
        CdIntToPos(res_lba, loc);
        cd_issue((void *)rp, res_nsect, loc);
        cd_wait_idle();
        nmenu_ensure();
    }
    if (!st.r8_probed)
        ram8_boot();
    if (whole && rp->magic == RES_MAGIC && rp->off[i] != RES_NONE) {
        log4(i, (u32)dst, (u32)__builtin_frame_address(0), 0x80 | (dst == 0) | (wait ? 2 : 0));
        if (!dst)
            dst = g_malloc(FILES[i].nsect << 11);
        if (dst)
            stream_inflate(dst, rp->data + rp->off[i] * 4);
        return dst;
    }
    if (i == IDX_KOK) {
        st.kaz_active = 0;
        st.skip_vsave = st.from_btl;
        st.from_btl = 0;
        if (!st.kok_active) {
            st.kok_active = 1;
            st.pf_step = 4;
        }
    } else if (i == IDX_KAZ) {
        st.kok_active = 0;
        st.kaz_active = 1;
        st.from_btl = 0;
        st.pf_step = 4;
        if (!st.r8_ok)
            dcache_invalidate_upper();
    } else if (i == IDX_BTL) {
        st.kok_active = 0;
        st.kaz_active = 0;
        st.from_btl = 1;
        st.pf_step = 4;
        if (!st.r8_ok) {
            vcache_invalidate_kok();
            vbcache_evacuate(st.pf_cur_map * MAP_S);
            dcache_invalidate_ram();
        }
    } else if (i == IDX_MENU) {
        st.kok_active = 0;
        st.kaz_active = 0;
        st.pf_step = 4;
        if (!st.r8_ok)
            dcache_invalidate_ram();
    } else if (i != IDX_ROM && i != IDX_SUBMAP && i != IDX_MONSTER && i != IDX_CROBGM && i != IDX_PLYRCHR) {
        st.kok_active = 0;
        st.kaz_active = 0;
        st.pf_step = 4;
        if (!st.r8_ok)
            vcache_invalidate();
    }
    st.pf_idle = 0;
    if (!st.r8_ok && st.kok_active && i != IDX_CROBGM && i != IDX_SUBMAP && i != IDX_MONSTER && i != IDX_ROM &&
        dst && (u32)dst >= 0x80180000u && (u32)dst < 0x801E4000u)
        vcache_invalidate();
    if (!on_pops()) {
        if (whole)
            for (k = 0; k < NDZ; k++)
                if (dz_cfg[k].idx == i && dz_cfg[k].lba)
                    return stream_load(k, dst);
        if (whole || (offset == 0 && nsect == FILES[i].nsect))
            for (k = 0; k < NSDZ; k++)
                if (sdz_cfg[k].idx == i && sdz_cfg[k].lba)
                    return single_stream_load(i, dst, sdz_cfg[k].lba, sdz_cfg[k].ns,
                                              FILES[i].nsect << 11, wait, i);
    }

    if (!whole && rp->magic == RES_MAGIC) {
        u32 alba = 0, ans = 0;
        int r;
        if (i == IDX_CROBGM && arc_lba[0] && nsect == 10 && (r = div_exact(offset, 10, 108)) >= 0) {
            alba = arc_lba[0] + rp->crobgm_off[r];
            ans = rp->crobgm_off[r + 1] - rp->crobgm_off[r];
            wait = 1;
        } else if (i == IDX_PLYRCHR && arc_lba[1] && nsect == 24 && (r = div_exact(offset, 24, 7)) >= 0) {
            alba = arc_lba[1] + rp->plyr_off[r];
            ans = rp->plyr_off[r + 1] - rp->plyr_off[r];
        } else if (i == IDX_ROM && arc_lba[2] && nsect == 32 && (r = div_exact(offset, 32, 64)) >= 0) {
            alba = arc_lba[2] + rp->rom_off[r];
            ans = rp->rom_off[r + 1] - rp->rom_off[r];
        } else if (i == IDX_SUBMAP && arc_lba[3] && nsect == MAP_S && (r = div_exact(offset, MAP_S, 496)) >= 0) {
            st.pf_cur_map = (u32)r;
            st.pf_step = 0;
            if (!st.r8_ok)
                dcache_set_keep((u32)offset);
            alba = arc_lba[3] + rp->map_lba[r];
            ans = rp->map_sub_ns[r];
        } else if (i == IDX_MONSTER && arc_lba[3] && nsect == MAP_M && (r = div_exact(offset, MAP_M, 496)) >= 0) {
            alba = arc_lba[3] + rp->map_lba[r] + rp->map_sub_ns[r];
            ans = rp->map_mon_ns[r];
        }
        if (ans)
            return single_stream_load(i, dst, alba, ans, (u32)nsect << 11, wait, offset);
    }

    if (whole) {
        nsect = FILES[i].nsect;
        copy4(loc, FILES[i].msf);
    } else {
        CdIntToPos(CdPosToInt(FILES[i].msf) + offset, loc);
    }
    log_load(i, nsect, whole ? 0 : offset, (dst == 0) | (wait ? 2 : 0));
    if (!dst) {
        dst = g_malloc(nsect << 11);
        if (!dst)
            return 0;
    }
    cd_issue(dst, nsect, loc);

    if (wait)
        cd_wait_idle();
    return dst;
}

/* --- Sub-frame CD scheduling ----------------------------------------------
 * The game's CD queue dispatcher (0x8003daa0) only runs from the VSync
 * callback, so every queued command (pause, setmode, setloc, read) waits for
 * the next vblank after the drive finished the previous one. While the main
 * thread waits for the CD anyway (0x8003bb74), run the dispatcher from there
 * too, with interrupts masked exactly as in the VSync callback. It calls
 * blocking libcd functions, so it must never run inside the CD interrupt. */
/* Read watchdog: +1 per dispatcher call while no sector arrived, error at
 * 300 (5 s at 60 Hz). Extra calls must not count. */
#define WATCHDOG (*(volatile int *)(GP_BASE + WATCHDOG_OFF))

static inline u32 crit_enter(void)
{
    u32 sr;
    __asm__ volatile("mfc0 %0, $12" : "=r"(sr));
    __asm__ volatile("mtc0 %0, $12; nop; nop" : : "r"(sr & ~1u));
    return sr;
}

static inline void crit_leave(u32 sr)
{
    __asm__ volatile("mtc0 %0, $12; nop" : : "r"(sr));
}

static void dispatch_now(void)
{
    u32 sr = crit_enter();
    int wd = WATCHDOG;
    u16 cb = IN_CALLBACK;
    IN_CALLBACK = 1;
    DISPATCH();
    IN_CALLBACK = cb;
    if (WATCHDOG == wd + 1)
        WATCHDOG = wd;
    crit_leave(sr);
}

/* A queued CD command is waiting (queue ring at gp+0x64, head gp+0x1ac). */
static int cd_pending(void)
{
    short *q = *(short **)(GP_BASE + 0x64);
    if (!q)
        return 0;
    return q[*(volatile u16 *)(GP_BASE + CD_QHEAD_OFF) * 8] != -1;
}

static void __attribute__((noinline)) pf_poll(void)
{
    ResPack *rp = RES_PACK;
    u32 lba = 0, ns = 0;
    u8 *dst = 0;
    u8 loc[4];
    if (st.reading || st.pending || st.single || !arc_lba[3] || rp->magic != RES_MAGIC)
        return;
    if (st.pf_active) {
        if (!CD_BUSY(0x40)) {
            if (st.r8_ok)
                r8_pf_commit(st.pf_r8_kind, st.pf_r8_off, R8_PF_STAGE, st.pf_r8_ns);
            else
                dcache_pf_finish();
            st.pf_active = 0;
        }
        return;
    }
    if (CD_BUSY(0x40))
        return;
    if (VCOUNT != st.pf_v) {
        st.pf_v = VCOUNT;
        if (st.pf_idle < 200)
            st.pf_idle++;
    }
    if (st.pf_idle < 16)
        return;
    if (st.r8_ok) {
        int mode = st.kok_active ? 1 : (st.kaz_active ? 2 : 0);
        u32 out[4];
        if (!mode || !r8_pf_pick(mode, (mode == 1) ? st.pf_cur_map : (u32)(*(volatile u16 *)0x8002E100u), out))
            return;
        lba = out[0]; ns = out[1]; dst = R8_PF_STAGE;
        st.pf_r8_ns = (u8)ns; st.pf_r8_kind = (u8)out[2]; st.pf_r8_off = out[3];
    } else {
        u32 pm;
        int is_mon;
        if (!st.kok_active || st.pf_step >= 2)
            return;
        pm = st.pf_cur_map + 1u;
        is_mon = st.pf_step++;
        if (pm >= 496u)
            return;
        ns = is_mon ? rp->map_mon_ns[pm] : rp->map_sub_ns[pm];
        dst = dcache_pf_begin(is_mon + 1, pm * (is_mon ? MAP_M : MAP_S), ns);
        lba = arc_lba[3] + rp->map_lba[pm] + (is_mon ? rp->map_sub_ns[pm] : 0u);
    }
    if (dst) {
        CdIntToPos(lba, loc);
        if (cdq_pause(0) != -1 && cdq_read(dst, ns, loc) != -1)
            st.pf_active = 1;
    }
}

static void __attribute__((noinline, section(".text.deadrev"))) apply_snes_rev(u32 cur)
{
    volatile u16 *spu = (volatile u16 *)0x1F801DC0u;
    int i;
    u16 dly = (cur == 2u || cur == 9u) ? 0x0168u : 0x0211u;
    for (i = 0; i < 32; i++)
        spu[i] = 0;
    spu[0] = 1;
    spu[1] = 1;
    spu[2] = 0x6000u;                     /* vIIR (clean SNES-like rolloff) */
    spu[3] = 0x7FFFu;                     /* vCOMB1 */
    spu[7] = 0x4600u;                     /* vWALL (~55% feedback, SNES EFB=70) */
    spu[10] = (u16)(0x0020u + dly + dly); /* mLSAME */
    spu[11] = (u16)(0x0010u + dly);       /* mRSAME */
    spu[12] = (u16)(0x0020u + dly);       /* mLCOMB1 */
    spu[13] = 0x0010u;                    /* mRCOMB1 */
    spu[16] = (u16)(0x0020u + dly);       /* dLSAME */
    spu[17] = 0x0010u;                    /* dRSAME */
    spu[26] = 8;
    spu[27] = 6;
    spu[28] = 4;
    spu[29] = 2;
    spu[30] = 0x7000u;                    /* vLIN */
    spu[31] = 0x7000u;                    /* vRIN */
}

/* Replaces libspu _spu_setReverbAttr in-place (1232 B slot @ 0x80048954 US / 0x800488D0 JP). */
void __attribute__((section(".text.deadrev.entry"))) hook_rev_attr(const u32 *p)
{
    u32 mask = p[0];
    u32 cur = SPU_REV_MODE;
    u8 m = music_mode_get();
    if (!mask) {
        MUSIC_ST->applied = m;
        if (cur && m == 0u) {
            apply_snes_rev(cur);
            return;
        }
    }
    {
        const u16 *v = (const u16 *)(p + 1);
        volatile u16 *spu = (volatile u16 *)0x1F801DC0u;
        int i;
        for (i = 0; i < 32; i++) {
            if (!mask || (mask & (1u << i)))
                spu[i] = v[i];
        }
    }
}

static void __attribute__((noinline, section(".text.deadrev"))) music_sync(void);

void __attribute__((section(".text.deadrev"))) hook_rev_depth(int l, int r)
{
    u8 m = music_mode_get();
    MUSIC_ST->orig_l = (short)l;
    MUSIC_ST->orig_r = (short)r;
    MUSIC_ST->has_depth = 1;
    MUSIC_ST->sync_fn = music_sync;
    if (m == 0u) {
        l >>= 1;
        r >>= 1;
    } else if (m == 1u) {
        l = 0;
        r = 0;
    }
    ORIG_SET_REV_DEPTH(l, r);
}

static void __attribute__((noinline, section(".text.deadrev"))) music_sync(void)
{
    u32 cur = SPU_REV_MODE;
    u8 m = music_mode_get();
    MUSIC_ST->applied = m;
    if (cur && cur < 10u) {
        ORIG_SET_REV_DEPTH(0, 0);
        VSync(0);
        ORIG_CLEAR_REV_AREA((int)cur);
        if (m == 0u) {
            apply_snes_rev(cur);
        } else {
            const u16 *src = (const u16 *)(SPU_REV_PARAM + cur * 68u);
            volatile u16 *spu = (volatile u16 *)0x1F801DC0u;
            int i;
            for (i = 0; i < 32; i++)
                spu[i] = src[i];
        }
    }
    hook_rev_depth(MUSIC_ST->orig_l, MUSIC_ST->orig_r);
}

void hook_vwait(int target, int mode)
{
    volatile int cnt = mode << 15;
    if (MUSIC_ST->has_depth && ((*CFG_MUSIC & 3u) != MUSIC_ST->applied))
        music_sync();
    while (VCOUNT < target) {
        if (--cnt == -1) {
            g_printf(TIMEOUT_STR);
            ChangeClearPAD(0);
            ChangeClearRCnt(3, 0);
            return;
        }
        if (IN_CALLBACK)
            continue;
        if (st.pending)
            stream_kick();
        if (cd_pending())
            dispatch_now();
        else
            pf_poll();
    }
}

/* One step of waiting for the CD: run the queue now, and the per-frame
 * service (as the original wait loop does) once per vsync. */
static void cd_service(int *v)
{
    int n;
    dispatch_now();
    for (volatile int k = 0; k < 200; k++)
        ;
    n = VSync(-1);
    if (n != *v) {
        *v = n;
        FRAME_SVC();
    }
}

/* Replacement for 0x8003bb74: while (busy) { VSync(0); frame_service(); } VSync(0);
 * While a streamed overlay is still arriving, return at once: the game's
 * next step is the LZ16 call, which decodes as the data comes in. */
static void __attribute__((noinline)) wait_common(int svc)
{
    if (st.single) {
        single_decode();
        return;
    }
    if (st.reading && st.e)
        return;
    while (CD_BUSY(0x40)) {
        int v = VSync(-1);
        do {
            dispatch_now();
            if (!CD_BUSY(0x40))
                goto done;
            for (volatile int k = 0; k < 200; k++)
                ;
        } while (VSync(-1) == v);
        if (svc)
            FRAME_SVC();
    }
done:
    VSync(0);
}

void __attribute__((section(".text.deadmvp"))) hook_wait(void) { wait_common(1); }
void __attribute__((section(".text.dead52"))) hook_wait2(void) { wait_common(0); }

/* Tail-called from /GAME2/MC_READ.BIN 0x800A2C8C at the end of each Main Menu
 * frame (NEW GAME / SLOT 1 / SLOT 2 / EXTRAS MODE): shows hack version and,
 * when 8 MB RAM was detected & initialized by ram8_boot(), an 8MB badge. */
void __attribute__((section(".text.deadrev"))) hook_title_badge(void)
{
    static const u8 s_ver[] = {
        0x34, 0xF1, 0x3F, 0x3C, 0xFF,       /* FAST  */
        0xF4, 0x35, 0xF1, 0x7D, 0xFF,       /* LOAD  */
#ifdef REGION_JP
        0x74, 0xF9, 0x73, 0                 /* 1.0   */
#else
        0x74, 0xC5, 0x73, 0                 /* 1.0   */
#endif
    };
    static const u8 s_8mb[] = { 0x7B, 0xF7, 0xF2, 0 }; /* 8MB */
    void (*mc_draw)(int, int, const u8 *, int, int, int) =
        (void (*)(int, int, const u8 *, int, int, int))MC_DRAW_ADDR;
    mc_draw(16, 211, s_ver, 0x4C, 0x4C, 0x4C);
    if (st.r8_ok)
        mc_draw(216, 211, s_8mb, 0x50, 0x78, 0x80);
}
