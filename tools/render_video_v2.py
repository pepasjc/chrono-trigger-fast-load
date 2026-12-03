"""Render the 6-minute 1080p60 Chrono Trigger PS1 Fast Load v1.0 Making-Of & 3-Way Showcase Video.

Style & Content:
  - Editorial first-person ("I / my") Making-Of style inspired by Making of the CAPCOM VS Series Tag Team Hacks on PS1
  - 3-Way Frame-Synced Comparisons: Original PS1 (1999) vs. Fast Load 2 MB (Real Hardware) vs. Fast Load 8 MB (Auto-Detected)
  - 48 kHz RMS-matched soundtrack featuring Frog's Theme, Chrono Trigger Main Theme,
    Guardia's Millennial Fair, 600 A.D. Wind Scene, Kingdom of Zeal, The Brink of Time, and live X-Men CotA CDDA
  - Release Date: 12/02/2026 | Public Repo: https://github.com/pepasjc/chrono-trigger-fast-load
  - Post-Credits Teaser: Freshly captured X-Men: Children of the Atom (PS1) with updated 92.7% CPS2 restoration features
"""
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video_gfx as G  # noqa: E402
from render_video import (  # noqa: E402
    CODE_FAST,
    CODE_STREAM,
    FPS,
    OUT_DIR,
    ROOT,
    T,
    Timeline,
    _fade_rgb,
    emit_sbs_single_phase,
)

OUT_MP4 = os.path.join(OUT_DIR, "chrono_trigger_fastload_v1.0_directors_cut.mp4")
OUT_SHEET = os.path.join(OUT_DIR, "contact_sheet_v2.png")

CODE_VBCACHE_RAM8 = [
    "/* hooks/vcache.c -- 24-sector battle-surviving VRAM cache (2 MB) */",
    "#define VBC_BASE  0x800318C0u  /* 4 slots @ verified-zero RAM */",
    "/* Slot 0 (18s): current room SUBMAP -- 0 CD reads on exit    */",
    "/* Slots 1..3 (2s each): battle + field CROBGM -- 0 CD reads  */",
    "static const u16 vbc_rect[4][4] = {",
    "    { 320, 404, 192, 96 },     /* 36,864 B = 18 sect (safe in BTL) */",
    "    { 320, 500, 128, 16 },     /*  4,096 B =  2 sect (CROBGM #1)   */",
    "    { 448, 500, 128, 16 },     /*  4,096 B =  2 sect (CROBGM #2)   */",
    "    { 320, 488, 128, 16 },     /*  4,096 B =  2 sect (CROBGM #3)   */",
    "};",
    "",
    "/* hooks/hooks.c -- Hardware-safe 8 MB probe (flushes R3000A buf) */",
    "static int probe_8mb_ram(void) {",
    "    u32 base = *(volatile u32 *)0xA000FFF0u;",
    "    *(volatile u32 *)0xA020FFF0u = base ^ 0xA55A1337u;",
    "    (void)*(volatile u32 *)0xBFC00000u; /* flush 4-word write buf */",
    "    if (*(volatile u32 *)0xA000FFF0u != base) return 0;",
    "    return (*(volatile u32 *)0xA020FFF0u == (base ^ 0xA55A1337u));",
    "}",
]


def _clock_state(rel, b0, b1, dur, fast_tag, slow_tag="DONE", is_fast=True, loading_tag="LOADING..."):
    if rel < 0:
        return dict(mode="ready", frames=0, tag="READY")
    if dur == 0:
        return dict(mode="done", frames=0, tag=fast_tag)
    if rel < b0:
        return dict(mode="running", frames=0, tag="STARTING...")
    if rel < b1:
        return dict(mode="running", frames=rel - b0, tag=loading_tag)
    return dict(mode="done", frames=dur, tag=fast_tag if is_fast else slow_tag)


def emit_3way_menu_roundtrip(tl, t_orig_name, t_2mb_name, t_8mb_name, headline, subline, sample_prefix):
    to, t2, t8 = T(t_orig_name), T(t_2mb_name), T(t_8mb_name)
    m_open = to.marks["open"]
    m_close = to.marks["close"]
    ob0, ob1 = to.timing["open_b0"], to.timing["open_b1"]
    cb0, cb1 = to.timing["close_b0"], to.timing["close_b1"]
    ob_dur, cb_dur = ob1 - ob0, cb1 - cb0

    # Phase 1: Press Triangle to Open
    f0 = 15
    p1_len = (m_open - f0) + ob1 + 50
    for i in range(p1_len):
        abs_f = f0 + i
        rel = abs_f - m_open
        if rel < 0:
            so = dict(mode="ready", frames=0, tag="PRESS TRIANGLE")
            s2 = dict(mode="ready", frames=0, tag="PRESS TRIANGLE")
            s8 = dict(mode="ready", frames=0, tag="PRESS TRIANGLE")
            summ = None
        else:
            so = _clock_state(rel, ob0, ob1, ob_dur, "OPENED", slow_tag="OPENED", is_fast=False, loading_tag="LOADING MENU...")
            s2 = dict(mode="done", frames=0, tag="0f INSTANT")
            s8 = dict(mode="done", frames=0, tag="0f INSTANT")
            summ = f"Pause Open:   Original {ob_dur/60:.2f}s ({ob_dur}f)   ->   2 MB: 0.00s (0f)   |   8 MB: 0.00s (0f)"
        im = G.compose_3way_clock(
            to.frame(abs_f), t2.frame(abs_f), t8.frame(abs_f),
            headline, subline + "   •   Phase 1: Press Triangle to Open",
            so, s2, s8, bottom_summary=summ,
        )
        tl.emit(im, f"{sample_prefix}_open" if i == (m_open - f0) + 150 else None)

    # Phase 2: Press Circle to Close
    c_start = m_close - 20
    p2_len = min(to.n_frames - c_start, 20 + cb1 + 50)
    tot_orig = ob_dur + cb_dur
    for i in range(p2_len):
        abs_f = c_start + i
        rel = abs_f - m_close
        if rel < 0:
            so = dict(mode="ready", frames=0, tag="PRESS CIRCLE")
            s2 = dict(mode="ready", frames=0, tag="PRESS CIRCLE")
            s8 = dict(mode="ready", frames=0, tag="PRESS CIRCLE")
            summ = None
        else:
            so = _clock_state(rel, cb0, cb1, cb_dur, "CLOSED", slow_tag="CLOSED", is_fast=False, loading_tag="RELOADING MAP...")
            s2 = dict(mode="done", frames=0, tag="0f INSTANT")
            s8 = dict(mode="done", frames=0, tag="0f INSTANT")
            summ = f"Full Round-Trip:   Original {tot_orig/60:.2f}s ({tot_orig}f)   ->   2 MB & 8 MB: 0.00s (0f)"
        im = G.compose_3way_clock(
            to.frame(abs_f), t2.frame(abs_f), t8.frame(abs_f),
            headline, subline + "   •   Phase 2: Press Circle to Close",
            so, s2, s8, bottom_summary=summ,
        )
        tl.emit(im, f"{sample_prefix}_close" if i == 20 + 150 else None)


def emit_3way_aligned_load(tl, t_orig_name, t_2mb_name, t_8mb_name, headline, subline,
                           lead_f, post_f, align_mode="mark", loading_tag="LOADING...",
                           tag2_override=None, tag8_override=None, summary_prefix="Load", sample_tag=None):
    to, t2, t8 = T(t_orig_name), T(t_2mb_name), T(t_8mb_name)
    if align_mode == "mark":
        trig_o, trig_2, trig_8 = to.marks["go"], t2.marks["go"], t8.marks["go"]
        bo0, bo1 = to.timing["b0"], to.timing["b1"]
        b20, b21 = t2.timing["b0"], t2.timing["b1"]
        b80, b81 = t8.timing["b0"], t8.timing["b1"]
    else:
        trig_o, trig_2, trig_8 = to.timing["b0"], t2.timing["b0"], t8.timing["b0"]
        bo0, bo1 = 0, to.timing["b1"] - to.timing["b0"]
        b20, b21 = 0, t2.timing["b1"] - t2.timing["b0"]
        b80, b81 = 0, t8.timing["b1"] - t8.timing["b0"]

    do = max(1, bo1 - bo0)
    d2 = max(1, b21 - b20)
    d8 = max(1, b81 - b80)

    lead = min(lead_f, trig_o, trig_2, trig_8)
    s_o, s_2, s_8 = trig_o - lead, trig_2 - lead, trig_8 - lead
    total_f = min(
        lead + bo1 + post_f,
        to.n_frames - s_o,
        t2.n_frames - s_2,
        t8.n_frames - s_8,
    )
    tag2 = tag2_override or f"{do/d2:.1f}x FASTER"
    tag8 = tag8_override or f"{do/d8:.1f}x FASTER"
    summ_txt = (
        f"{summary_prefix}:   Original {do/60:.2f}s ({do}f)   ->   "
        f"2 MB: {d2/60:.2f}s ({d2}f)   |   8 MB: {d8/60:.2f}s ({d8}f)"
    )
    sample_i = min(total_f - 20, lead + b21 + 45)

    for i in range(total_f):
        rel = i - lead
        so = _clock_state(rel, bo0, bo1, do, "DONE", slow_tag="DONE", is_fast=False, loading_tag=loading_tag)
        s2 = _clock_state(rel, b20, b21, d2, tag2, is_fast=True, loading_tag=loading_tag)
        s8 = _clock_state(rel, b80, b81, d8, tag8, is_fast=True, loading_tag=loading_tag)
        im = G.compose_3way_clock(
            to.frame(s_o + i), t2.frame(s_2 + i), t8.frame(s_8 + i),
            headline, subline, so, s2, s8,
            bottom_summary=summ_txt if rel >= b81 else None,
        )
        tl.emit(im, sample_tag if (sample_tag and i == sample_i) else None)


def emit_chapter_v2(tl, ch_num, total_ch, ch_title, beats, broll_take, broll_start, broll_label, broll_badge="LIVE CAPTURE"):
    bt = T(broll_take)
    bf = broll_start
    for b_idx, (panel_im, sub, sec) in enumerate(beats):
        nf = int(round(sec * FPS))
        for i in range(nf):
            fr = bt.frame(bf % bt.n_frames)
            bf += 1
            im = G.compose_tech_frame_v2(ch_num, total_ch, ch_title, panel_im, fr, broll_label, sub, broll_badge=broll_badge)
            tag = f"ch{ch_num:02d}" if (b_idx == 0 and i == nf // 2) else (f"ch{ch_num:02d}_b" if (b_idx == len(beats) - 1 and i == nf // 2 and len(beats) >= 5) else None)
            tl.emit(im, tag)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    tl = Timeline(OUT_MP4)

    m_o = T("v2_menu_orig").timing
    menu_tot_s = (m_o["open_black"] + m_o["close_black"]) / 60.0
    bs_o, bs_2, bs_8 = T("v2_btl_start_orig").timing["black"], T("v2_btl_start_2mb").timing["black"], T("v2_btl_start_8mb").timing["black"]
    be_o, be_2, be_8 = T("v2_btl_exit_orig").timing["black"], T("v2_btl_exit_2mb").timing["black"], T("v2_btl_exit_8mb").timing["black"]
    rm_o, rm_2, rm_8 = T("v2_room_orig").timing["black"], T("v2_room_2mb").timing["black"], T("v2_room_8mb").timing["black"]
    wt_o, wt_2, wt_8 = T("v2_w2t_orig").timing["black"], T("v2_w2t_2mb").timing["black"], T("v2_w2t_8mb").timing["black"]

    print("=== MEASURED 3-WAY TIMINGS (600 A.D. CATHEDRAL / WORLD MAP) ===", flush=True)
    print(f"  Menu Round-Trip : ORIG {menu_tot_s:.2f}s | 2MB 0.00s | 8MB 0.00s", flush=True)
    print(f"  World->Cathedral: ORIG {wt_o/60:.2f}s ({wt_o}f) | 2MB {wt_2/60:.2f}s ({wt_2}f) | 8MB {wt_8/60:.2f}s ({wt_8}f)", flush=True)
    print(f"  Battle #2 Start : ORIG {bs_o/60:.2f}s ({bs_o}f) | 2MB {bs_2/60:.2f}s ({bs_2}f) | 8MB {bs_8/60:.2f}s ({bs_8}f)", flush=True)
    print(f"  Post-Battle Exit: ORIG {be_o/60:.2f}s ({be_o}f) | 2MB {be_2/60:.2f}s ({be_2}f) | 8MB {be_8/60:.2f}s ({be_8}f)", flush=True)
    print(f"  Room Transition : ORIG {rm_o/60:.2f}s ({rm_o}f) | 2MB {rm_2/60:.2f}s ({rm_2}f) | 8MB {rm_8/60:.2f}s ({rm_8}f)", flush=True)

    # ================================================================
    # PART 1: PROLOGUE, INTRO & 3-WAY SHOWDOWNS (~2:00)
    # ================================================================
    boot = T("boot_intro")
    c1_f = boot.marks["card1"]
    s3 = boot.segs[3]["start"]

    # Track 1: Pure Chrono Trigger Main Theme (Music Box Track 2 — ZERO FMV sword clashes/SFX!)
    tl.start_music("bgm_main_clean", offset_s=0.2, vol=0.82)

    print("[Part 1] Cinematic 1999 Prologue -> PEPA Soft House -> Anime Intro -> Hero Title...", flush=True)
    pro_bg1 = T("broll_fair").frame(60)
    pro_bg2 = T("v2_w2t_orig").frame(10)
    pro_bg3 = T("v2_menu_orig").frame(80)

    def emit_prologue_beat(bg, lines, n_f, eyebrow=None, dim=0.22, fade_in=16, fade_out=14, stag=None):
        card = G.compose_prologue_card(bg, lines, eyebrow=eyebrow, dim=dim)
        for i in range(n_f):
            im = card
            if fade_in and i < fade_in:
                im = _fade_rgb(im, (i + 1) / fade_in)
            elif fade_out and i >= n_f - fade_out:
                im = _fade_rgb(im, (n_f - i) / fade_out)
            tl.emit(im, stag if (stag and i == n_f // 2) else None)

    emit_prologue_beat(
        pro_bg1,
        [("In 1999, Square brought to PlayStation", 54, G.SILVER),
         ("the best RPG ever made.", 64, G.GOLD)],
        n_f=222, eyebrow="1999   •   PLAYSTATION", dim=0.20, stag="prologue_1",
    )
    emit_prologue_beat(
        pro_bg2,
        [("The problem was that, like other conversions to PS1,", 48, G.SILVER),
         ("the port was insufferable.", 64, G.RED)],
        n_f=234, dim=0.18, stag="prologue_2",
    )
    emit_prologue_beat(
        pro_bg3,
        [("Plagued with load times and resolution changes.", 50, G.WHITE),
         ("Just playing it was a battle of will.", 56, G.AMBER)],
        n_f=252, dim=0.16, stag="prologue_3",
    )
    emit_prologue_beat(
        None,
        [("Not anymore.", 84, G.WHITE)],
        n_f=138, dim=0.0, fade_in=10, fade_out=14, stag="prologue_4",
    )

    # PEPA Soft House presents -> Anime Intro Montage -> Hero Title Card
    tl.emit_fade_in(lambda i: G.compose_single_shot(boot.frame(c1_f + 10 + i), raw_fill=True),
                    144, fade_f=12, sample_at=72, sample_tag="card1_pepa")

    intro_cuts = [
        (s3 + 14 * 120, 78),   # Frog + Lucca
        (s3 + 17 * 120, 156),  # Crono -> CHRONO TRIGGER logo reveal
        (s3 + 27 * 120, 108),  # Spinning Era Clock + Epoch flying
        (s3 + 35 * 120, 108),  # Ayla + Robo
    ]
    for idx, (sf, nf) in enumerate(intro_cuts):
        for i in range(nf):
            tl.emit(G.compose_single_shot(boot.frame(sf + i), raw_fill=True),
                    "intro_logo" if (idx == 1 and i == 110) else None)

    hero_bg = boot.frame(s3 + 19 * 120)
    for i in range(228):
        fl = max(0.0, 1.0 - i / 14.0) * 0.75
        tl.emit(G.compose_title_card(
            hero_bg,
            [("CHRONO TRIGGER (PS1)", 88, G.WHITE), ("FAST LOAD PATCH v1.0", 74, G.GOLD)],
            subtitle="0.00s Pause Menus   •   Real 2 MB Hardware & Auto 8 MB RAM   •   Releasing 12/02/2026",
            pill="RELEASING 12/02/2026   •   github.com/pepasjc/chrono-trigger-fast-load",
            flash_alpha=fl,
        ), "hero_title" if i == 100 else None)

    # Side-by-side Title Reveal: Stock 2 MB vs Auto-Detected 8 MB
    im_2mb_title = Image.open(os.path.join(ROOT, "shots", "regress", "2mb_title.png")).convert("RGB")
    im_8mb_title = Image.open(os.path.join(ROOT, "shots", "regress", "8mb_title.png")).convert("RGB")
    title_reveal = G.compose_title_2mb_8mb(im_2mb_title, im_8mb_title)
    tl.emit_fade_in(lambda i: title_reveal, 312, fade_f=12, sample_at=150, sample_tag="reveal_2mb_8mb")

    # 3-Way Showdown 1: Pause Menu Round-Trip (600 A.D. World Map)
    print("[Part 1] Showdown 1: 3-Way Pause Menu Open & Close...", flush=True)
    emit_3way_menu_roundtrip(
        tl, "v2_menu_orig", "v2_menu_2mb", "v2_menu_8mb",
        "Pause Menu: Original vs. 2 MB vs. 8 MB",
        "All three press the button on the exact same frame (600 A.D. World Map)",
        "sbs3_menu",
    )

    # Track 2: FROG'S THEME — 3-Way Battle Start, Post-Battle Exit, Room, World Map & Warp
    print("[Part 1] Track 2: FROG'S THEME — 3-Way Showdowns...", flush=True)
    tl.start_music("bgm_frog", offset_s=0.2, vol=0.84, xfade_s=1.4)

    emit_3way_aligned_load(
        tl, "v2_btl_start_orig", "v2_btl_start_2mb", "v2_btl_start_8mb",
        "Battle Start (600 A.D. Cathedral): Original vs. 2 MB vs. 8 MB",
        "2 MB: zero-CD music + streamed BTL.DZ   •   8 MB: BTL resident in 6 MB expansion RAM",
        lead_f=30, post_f=75, align_mode="freeze", loading_tag="LOADING BATTLE...",
        tag8_override=f"{bs_o/max(1,bs_8):.1f}x FASTER (RAM8)",
        summary_prefix="Battle Start",
        sample_tag="sbs3_btl_start",
    )

    emit_3way_aligned_load(
        tl, "v2_btl_exit_orig", "v2_btl_exit_2mb", "v2_btl_exit_8mb",
        "Post-Battle Exit: Original vs. 2 MB (vbcache) vs. 8 MB",
        "2 MB: 24-sector battle-safe VRAM cache   •   8 MB: direct KOK + SUBMAP copy from RAM",
        lead_f=36, post_f=75, align_mode="freeze", loading_tag="RELOADING MAP...",
        tag2_override=f"{be_o/max(1,be_2):.1f}x FASTER (VBC)",
        tag8_override=f"{be_o/max(1,be_8):.1f}x FASTER (RAM8)",
        summary_prefix="Post-Battle Exit",
        sample_tag="sbs3_btl_exit",
    )

    emit_3way_aligned_load(
        tl, "v2_room_orig", "v2_room_2mb", "v2_room_8mb",
        "Room Transition (Cathedral): Original vs. 2 MB vs. 8 MB",
        "Interleaved [SUBMAP+MONSTER] pairs + next-room prefetcher + 8 MB RAM cache",
        lead_f=18, post_f=55, align_mode="mark", loading_tag="LOADING ROOM...",
        summary_prefix="Room Transition",
        sample_tag="sbs3_room",
    )

    emit_3way_aligned_load(
        tl, "v2_w2t_orig", "v2_w2t_2mb", "v2_w2t_8mb",
        "World Map -> Cathedral: Original vs. 2 MB vs. 8 MB",
        "2 MB: VRAM KOK cache + streamed DEFLATE   •   8 MB: full overlay mega-cache",
        lead_f=20, post_f=55, align_mode="mark", loading_tag="LOADING TOWN...",
        summary_prefix="World Map -> Town",
        sample_tag="sbs3_w2t",
    )

    # Showdown 6 (2-Way): Time Gate Warp (WARP.BIN 95 -> 7 sectors)
    wp_o, wp_v = T("warp_orig"), T("warp_v10")
    wp_start = 250
    emit_sbs_single_phase(
        tl, "warp_orig", "warp_v10",
        "Time Gate Warp (/GAME2/WARP.BIN: 95 -> 7 Sectors)",
        "Tail-split in-place DEFLATE cuts CD reads by 93.3% on both 2 MB and 8 MB",
        start_f=wp_start, trigger_f=315 - wp_start,
        left_b0=wp_o.marks["go"] + wp_o.timing["b0"] - 315,
        left_b1=wp_o.marks["go"] + wp_o.timing["b1"] - 315,
        right_b0=wp_v.marks["go"] + wp_v.timing["b0"] - 315,
        right_b1=wp_v.marks["go"] + wp_v.timing["b1"] - 315,
        total_f=min(wp_o.n_frames, wp_v.n_frames) - wp_start - 40,
        fast_tag=f"{wp_o.timing['black']/max(1,wp_v.timing['black']):.1f}x FASTER",
        bottom_summary=f"Time Gate Warp (95 -> 7 sectors):   {wp_o.timing['black']/60:.2f}s ({wp_o.timing['black']}f)   ->   {wp_v.timing['black']/60:.2f}s ({wp_v.timing['black']}f)",
        sample_tag="sbs_warp",
    )

    # Track 3: Guardia's Millennial Fair — Tight Instant NMENU Feature Showcase
    print("[Part 1] Instant NMENU Feature Showcase (Millennial Fair BGM)...", flush=True)
    tl.start_music("bgm_fair", offset_s=0.5, vol=0.80, xfade_s=1.6)
    tour = T("tour_cold_v10")
    tour_beats = [
        (tour.marks["open"], 210,
         "Authentic UI — 0.00s Everywhere",
         "Original portraits  •  8x8 font  •  nonstop music & native SPU sound effects", "0f OPEN", "tour_main"),
        (tour.marks["equip"], 240,
         "Live Equip Previews & All 256 Descriptions",
         "Green/red stat diffs  •  exact stat math  •  max indicators", "0f EQUIP", "tour_equip"),
        (tour.marks["item"], 210,
         "Full Item Menu: Use, Swap & Sort",
         "Square swaps slots  •  L1/R1 sorts  •  save-point & shelter aware", "0f ITEM", None),
        (tour.marks["tech"], 270,
         "Single, Dual & Triple Techs — Live Healing",
         "Single techs  •  Dual techs (Aura Whirl)  •  Triple techs (Delta Force)", "0f TECH", "tour_tech"),
        (tour.marks["cfg"], min(210, tour.n_frames - tour.marks["cfg"]),
         "Config, Party Order & Original Save Fallback",
         "Live stereo/mono  •  Select launches the original MENU.BIN anytime", "100% COMPATIBLE", None),
    ]
    for sf, nf, cap, sub, badge, stag in tour_beats:
        nf = min(nf, tour.n_frames - sf)
        for i in range(nf):
            tl.emit(G.compose_single_shot(tour.frame(sf + i), title=cap, subtitle=sub, badge=badge),
                    stag if (stag and i == nf // 2) else None)

    # ================================================================
    # PART 2: MAKING OF & ARCHITECTURE DEEP DIVE (~4:50 — 7 Chapters!)
    # ================================================================
    print("[Part 2] Rendering 7-Chapter Making-Of Documentary (with live 9-PiP Autopilot Wall)...", flush=True)
    tl.start_music("bgm_wind", offset_s=0.5, vol=0.76, xfade_s=1.8)

    zeal_bg = T("bgm_zeal").frame(120)
    for i in range(228):
        fl = max(0.0, 1.0 - i / 14.0) * 0.60
        tl.emit(G.compose_title_card(
            zeal_bg,
            [("MAKING OF FAST LOAD v1.0", 80, G.GOLD), ("WHY PS1 CHRONO TRIGGER WAS SLOW & HOW I FIXED IT", 52, G.WHITE)],
            subtitle="SNES vs. PS1 architecture   •   disc layout   •   0.00s menu   •   2 MB vs. 8 MB   •   autopilot QA",
            pill="PART 2   •   BEHIND THE PATCH",
            flash_alpha=fl,
        ), "part2_card" if i == 110 else None)

    diag_arch = G.render_diagram_snes_vs_ps1_arch()
    diag_tose = G.render_diagram_tose_problem()
    diag_disc2 = G.render_diagram_disc_layout_v2()
    code_stream = G.render_code_panel("hooks/start.S + hooks/hooks.c", "SCRATCHPAD & STREAMING",
                                      CODE_STREAM, highlight_rows=(1, 2, 3, 4, 14, 15, 18))
    code_fast = G.render_code_panel("hooks/fast.c + hooks/hooks.c", "MIPS R3000 LUT & VRAM CACHE",
                                    CODE_FAST, highlight_rows=(1, 10, 11, 18, 19))
    diag_mem = G.render_diagram_memory_map()
    diag_data = G.render_diagram_data_extraction()
    diag_2v8 = G.render_diagram_2mb_vs_8mb()
    code_vbc8 = G.render_code_panel("hooks/vcache.c + hooks/hooks.c", "2 MB VBCACHE & 8 MB PROBE",
                                    CODE_VBCACHE_RAM8, highlight_rows=(5, 6, 7, 8, 13, 14, 15, 16))
    diag_qa = G.render_diagram_qa_warstories()
    diag_qa_bc = G.render_diagram_qa_bootcards()
    diag_pilot = G.render_diagram_autopilot()

    metrics_3way = [
        ("Pause Menu (Open+Close)", menu_tot_s, 0.00, 0.00, "INSTANT (-100%)"),
        ("World Map -> Cathedral", wt_o / 60.0, wt_2 / 60.0, wt_8 / 60.0, f"{wt_o/max(1,wt_8):.1f}x FASTER"),
        ("Battle Start (Warm)", bs_o / 60.0, bs_2 / 60.0, bs_8 / 60.0, f"{bs_o/max(1,bs_8):.1f}x FASTER"),
        ("Post-Battle Exit", be_o / 60.0, be_2 / 60.0, be_8 / 60.0, f"{be_o/max(1,be_8):.1f}x FASTER"),
        ("Room Transition", rm_o / 60.0, rm_2 / 60.0, rm_8 / 60.0, f"{rm_o/max(1,rm_8):.1f}x FASTER"),
        ("Time Gate Warp", wp_o.timing["black"] / 60.0, wp_v.timing["black"] / 60.0, wp_v.timing["black"] / 60.0, "-93.3% CD DATA"),
    ]
    diag_bench3 = G.render_benchmark_chart_3way(metrics_3way)

    # Chapter 01 (44s) — SNES vs. PS1: Why It Was So Slow
    emit_chapter_v2(
        tl, 1, 7, "SNES vs. PS1: WHY IT WAS SO SLOW",
        [
            (diag_arch, "In 1995, Chrono Trigger ran off a 4 MB SNES cartridge mapped straight\nto the CPU bus — zero seeks, zero overlays, and instant menus.", 6.4),
            (diag_arch, "When TOSE ported it to the PlayStation in 1999, they ran into a wall:\nthe PS1 only has 2 MB of main RAM and a 300 KB/s 2x CD-ROM drive.", 6.4),
            (diag_arch, "Instead of rewriting the game natively, TOSE wrapped the SNES code\ninside big CD-ROM overlays that all share one slot at 0x800A0000.", 6.4),
            (diag_arch, "On top of that, SNES 4bpp bitplane tiles, LZ16 maps, and memory copies\nwere decoded in slow C loops on the 33 MHz MIPS R3000 CPU.", 6.2),
            (diag_tose, "So pressing Triangle in a town destroys KOK.BIN, seeks across the disc,\nreads 649 KB of MENU.BIN, and unpacks three LZ16 blobs before opening.", 6.2),
            (diag_tose, "Pressing Circle throws MENU.BIN away and reloads KOK.BIN from scratch —\nover 11 seconds of black screens just to check your equipment.", 6.2),
            (diag_tose, "Every battle triggers the exact same overlay swap with 575 KB BTL.BIN.\nTo fix it, I rebuilt the disc layout, compression, CPU loops, and menu.", 6.2),
        ],
        broll_take="broll_fair", broll_start=0,
        broll_label="The 1999 overlay tax\n4 MB SNES ROM -> 2 MB PS1 RAM\nOne shared 0x800A0000 slot",
    )

    # Chapter 02 (40s) — Disc Relayout & Scratchpad Streamed DEFLATE
    emit_chapter_v2(
        tl, 2, 7, "DISC LAYOUT & SCRATCHPAD DEFLATE",
        [
            (diag_disc2, "First, I moved unused duplicate files out to the end of the disc and packed\nevery hot overlay and archive tightly together around LBA 5199 to 5617.", 6.6),
            (diag_disc2, "I interleaved all 496 SUBMAP and MONSTER pairs into contiguous streams,\nand placed BTL.DZ, KOK.DZ, CROBGM.DZ, and MAPS.DZ right back-to-back.", 6.8),
            (diag_disc2, "Single-load assets went into /SDZ.DZ with tail-split in-place DEFLATE,\nshrinking WARP.BIN Time Gate loads from 95 sectors down to just 7.", 6.8),
            (code_stream, "To hide decompression behind the CD drive, I wrote a MIPS assembly\ninflate engine that decodes sectors while the drive is still reading.", 6.6),
            (code_stream, "Hot Huffman tables sit in the 1 KB zero-wait Scratchpad at 0x1F800000,\nwith spad_check swapping KAZ's own Scratchpad stack to main RAM first.", 6.6),
            (code_stream, "I also hooked VSync so queued CD commands dispatch mid-frame — shaving\noff a 16.7 ms stall on every multi-part room, music, and battle load.", 6.6),
        ],
        broll_take="broll_lavos", broll_start=0,
        broll_label="Zero-seek battle band\nLBA 5199: BTL -> KOK -> BGM -> MAPS\n0-wait Scratchpad streamed DEFLATE",
    )

    # Track 5: 12,000 B.C. Kingdom of Zeal (Chapter 3)
    tl.start_music("bgm_zeal", offset_s=0.5, vol=0.78, xfade_s=1.8)

    # Chapter 03 (44s) — MIPS Fast Paths, 0.00s Resident NMENU & Authentic UI
    emit_chapter_v2(
        tl, 3, 7, "MIPS FAST PATHS & 0.00s NMENU",
        [
            (code_fast, "Once CD reads dropped, CPU profiling exposed TOSE's SNES loops.\nI rewrote MVN, MVP, and SNES LZ in tight 32-bit MIPS assembly.", 6.2),
            (code_fast, "For graphics tiles, fast_conv4bpp uses a 1 KB bitplane lookup table\nat 0x80032E00 to pack 8 pixels per word and DMA straight to GP0.", 6.4),
            (diag_mem, "To hit 0.00s pause menus, I stopped unloading the town altogether.\nI built NMENU — a 46 KB LZSS-packed native menu resident at 0x801E4000.", 6.4),
            (diag_mem, "On Triangle, NMENU stashes 8 KB of VRAM safely away from live music\nat 0x801F0000 and draws all six menu screens without touching the disc.", 6.4),
            (diag_mem, "Every cursor click, equip, and heal calls the game's own SPU driver\nat 0x8003E80C. Saving at a Save Point or pressing Select loads MENU.BIN.", 6.4),
            (diag_data, "At build time, my script pulls all 7 Toriyama portraits, the 8x8 font,\nand decodes all 256 original item descriptions from MENU0's <e0> table.", 6.2),
            (diag_data, "I reverse-engineered every stat formula — including Ayla's Fist scaling\nand accessories — and verified 84 of 84 character records with 0 diffs.", 6.0),
        ],
        broll_take="tour_cold_v10", broll_start=24,
        broll_label="Resident NMENU (46 KB)\n0f open / 0f close — nonstop music\n84 / 84 character stats exact",
    )

    # Track 6: FROG'S THEME REPRISE (Chapter 4 — 2 MB vs 8 MB!)
    tl.start_music("bgm_frog", offset_s=18.0, vol=0.80, xfade_s=1.8)

    # Chapter 04 (44s) — Stock 2 MB vs. Auto-Detected 8 MB RAM
    emit_chapter_v2(
        tl, 4, 7, "STOCK 2 MB vs. AUTO 8 MB RAM",
        [
            (diag_2v8, "One single disc supports both stock 2 MB PlayStation hardware and\n8 MB expansion setups automatically, with zero configuration.", 6.4),
            (diag_2v8, "On stock 2 MB, I used every safe byte of 1 MB VRAM: a 104.75-sector\npool caches KOK.DZ across world maps, verified on all 496 maps.", 6.4),
            (diag_2v8, "To speed up post-battle exits on 2 MB, I carved a 24-sector VRAM\ncache (vbcache) that survives battles — zero CD reads for SUBMAP & BGM.", 6.6),
            (code_vbc8, "Paired with my 76 KB RAM ring and next-room prefetcher, 2 MB battle\nexits drop from 3.80s to 1.48s and warm battles start in 2.18s.", 6.2),
            (code_vbc8, "At boot, probe_8mb_ram tests 0xA020FFF0 and flushes the R3000A write\nbuffer through BIOS ROM so real 2 MB consoles never false-detect 8 MB.", 6.4),
            (diag_2v8, "When 8 MB RAM is present, RAM8.BIN unlocks a 6 MB mega-cache at\n0x80200000 — marked by the cyan 8MB badge on the title screen.", 6.0),
            (diag_2v8, "On 8 MB, warm battle starts plunge from 6.37s down to 0.65s (9.8x!),\nand post-battle exits drop from 3.80s to just 0.57s (6.7x faster).", 6.0),
        ],
        broll_take="v2_btl_exit_8mb", broll_start=15,
        broll_label="Two tiers, one disc\n2 MB: vpool + 24s vbcache + dcache\n8 MB: 6 MB RAM8 overlay cache",
        broll_badge="8 MB CAPTURE",
    )

    # Track 7: The Brink of Time (Chapters 5 & 6 — Hardest Bugs + Automated Autopilot Wall!)
    tl.start_music("bgm_brink", offset_s=0.5, vol=0.78, xfade_s=1.8)

    # Chapter 05 (38s) — Hardest Bugs Found on Real Hardware
    emit_chapter_v2(
        tl, 5, 7, "THE HARDEST BUGS ON REAL HARDWARE",
        [
            (diag_qa, "Testing on real hardware turned up subtle bugs that short emulator\ntests never caught, and each one taught me something about the engine.", 6.4),
            (diag_qa, "On Mt. Denadoro, closing NMENU turned mountain tiles into grey squares.\nMy second framebuffer sat at y=240 and painted marble over live CLUTs.", 6.6),
            (diag_qa, "Moving FB1 down to y=256 with strict 224p clipping fixed it for good —\nnow checked by an automated test asserting zero CLUT pixels touched.", 6.4),
            (diag_qa, "I also fixed a dialog-corner overlap in vpool[11], moved dslots out\nof InflateSm's buffer to 0x80031800, and auto-healed Lavos Song 63.", 6.4),
            (diag_qa_bc, "Even the boot cards sit inside SLUS's zero BSS gap — adding zero disc\nsectors and wiping themselves clean out of RAM before gameplay starts.", 6.2),
            (diag_qa_bc, "Once those bugs were fixed, I wanted a way to make sure no corner of\nthe game could ever silently break again.", 6.0),
        ],
        broll_take="bgm_brink", broll_start=120,
        broll_label="Real-hardware bug hunting\nEvery fix turned into an automated\nassertion in my test framework",
    )

    # Chapter 06 (30s) — Automated Autopilot Testing Framework: Progressive 1 -> 4 -> 9 -> 16 -> 25 Live Screen Cascade!
    print("[Part 2] Rendering Chapter 06: Live 1 -> 4 -> 9 -> 16 -> 25 Multi-PiP Autopilot Cascade...", flush=True)

    def _take_feed(name, start_f=0, span=260):
        tk = T(name)
        s0 = max(0, min(start_f, tk.n_frames - 2))
        sp = max(1, min(span, tk.n_frames - s0))
        return lambda i: tk.frame(s0 + (i % sp))

    # 25 100% genuine, naturally-entered, visually distinct 60fps Chrono Trigger feeds (zero raw warp pokes!)
    pip_feeds_25 = [
        # 1..4 (Core 2x2 showcase)
        (_take_feed("broll_fair", 30, 360),        "MILLENNIAL FAIR",    "0 DIFF"),
        (_take_feed("v2_btl_start_8mb", 95, 280),  "CATHEDRAL BATTLE",   "VBC OK"),
        (_take_feed("tour_cold_v10", 40, 170),     "0.00s NMENU MAIN",   "0f OK"),
        (_take_feed("bgm_zeal", 80, 360),          "KINGDOM OF ZEAL",    "0 DIFF"),
        # 5..9 (Expands to 3x3 = 9!)
        (_take_feed("warp_v10", 636, 72),          "TIME GATE WARP",     "-93%"),
        (_take_feed("bgm_wind", 60, 360),          "600 AD OVERWORLD",   "0 DIFF"),
        (_take_feed("v2_room_8mb", 130, 230),      "600 AD CATHEDRAL",   "0 CLUT"),
        (_take_feed("bgm_brink", 80, 360),         "END OF TIME",        "0 DIFF"),
        (_take_feed("broll_lavos", 40, 360),       "LAVOS FINAL BOSS",   "SONG63"),
        # 10..16 (Expands to 4x4 = 16!)
        (_take_feed("towmap_v10", 210, 250),       "1000 AD OVERWORLD",  "0 DIFF"),
        (_take_feed("warp_v10", 140, 150),         "TRUCE CANYON GATE",  "0 DIFF"),
        (_take_feed("v2_btl_exit_8mb", 100, 260),  "POST-BATTLE EXIT",   "0.57s"),
        (_take_feed("v2_menu_8mb", 50, 340),       "600 AD INSTANT MENU","0f OK"),
        (_take_feed("tour_cold_v10", 240, 260),    "LIVE EQUIP DIFFS",   "84/84"),
        (_take_feed("tour_cold_v10", 992, 54),     "DUAL TECHS",         "SPU OK"),
        (_take_feed("tour_cold_v10", 1300, 95),    "PARTY ORDER",        "84/84"),
        # 17..25 (Expands to 5x5 = 25 SIMULTANEOUS LIVE SCREENS!!)
        (_take_feed("room_v10", 200, 220),         "CRONO'S HOUSE",      "0 DIFF"),
        (_take_feed("totown_v10", 240, 260),       "FAIR ENTRANCE",      "0 DIFF"),
        (_take_feed("v2_w2t_8mb", 180, 260),       "CATHEDRAL NAVE",     "0 CLUT"),
        (_take_feed("v2_menu_2mb", 490, 340),      "2 MB MAP WALK",      "0 DIFF"),
        (_take_feed("tour_cold_v10", 575, 240),    "ITEM ORGANIZE",      "0 DIFF"),
        (_take_feed("bgm_frog", 100, 360),         "EXTRAS MUSIC BOX",   "87 BGM"),
        (_take_feed("tour_cold_v10", 1120, 160),   "CONFIG MENU",        "0 DIFF"),
        (_take_feed("menu_wmap_v10", 480, 340),    "ZEAL OVERWORLD",     "0 DIFF"),
        (_take_feed("v2_btl_start_2mb", 200, 240), "2 MB BATTLE",        "VBC OK"),
    ]

    # Stage 1 (5.5s): 1 live pilot + Framework overview
    for i in range(int(5.5 * FPS)):
        fr = pip_feeds_25[1][0](i)
        im = G.compose_tech_frame_v2(
            6, 7, "AUTOMATED AUTOPILOT TESTING", diag_pilot, fr,
            "Live headless test pilot\nDrives real inputs on 2 MB & 8 MB\nAudits VRAM, CLUTs & RAM every run",
            "To catch bugs across every era, I built an automated pilot that boots\nthe patched disc cold and plays Chrono Trigger on its own.",
            broll_badge="PILOT #1  ACTIVE",
        )
        tl.emit(im, "ch06_pilot_1" if i == 165 else None)

    # Stage 2 (5.2s): Cascade 1 -> 4 live screens (2x2)
    n_s2 = int(5.2 * FPS)
    for i in range(n_s2):
        lit = min(4, 1 + i // 18)
        fl = (lit - 1) if (i < 4 * 18 and (i % 18) < 8) else -1
        items4 = [(pip_feeds_25[k][0](i), pip_feeds_25[k][1], pip_feeds_25[k][2]) for k in range(4)]
        im = G.compose_autopilot_wall(
            6, 7, "AUTOMATED AUTOPILOT TESTING", items4,
            "Instead of testing one screen at a time, I spin up parallel pilots\nacross different eras, battles, and menu screens simultaneously.",
            layout_mode="grid4", stats_banner=f"{lit} PARALLEL PILOTS ACTIVE   •   0 FAILURES",
            active_count=lit, flash_idx=fl,
        )
        tl.emit(im, "ch06_pilot_4" if i == n_s2 - 40 else None)

    # Stage 3 (5.2s): Cascade 4 -> 9 live screens (3x3)
    n_s3 = int(5.2 * FPS)
    for i in range(n_s3):
        lit = min(9, 4 + i // 10)
        fl = (lit - 1) if (lit <= 9 and i < 5 * 10 + 8 and (i % 10) < 6) else -1
        items9 = [(pip_feeds_25[k][0](i + 60), pip_feeds_25[k][1], pip_feeds_25[k][2]) for k in range(9)]
        im = G.compose_autopilot_wall(
            6, 7, "AUTOMATED AUTOPILOT TESTING", items9,
            "Each pilot warps across maps, opens all six NMENU screens, fights\nbattles, and checks 1 MB of VRAM for a single corrupted pixel.",
            layout_mode="grid9", stats_banner=f"{lit} PARALLEL PILOTS ACTIVE   •   0 FAILURES",
            active_count=lit, flash_idx=fl,
        )
        tl.emit(im, "ch06_pilot_9" if i == n_s3 - 40 else None)

    # Stage 4 (5.4s): Cascade 9 -> 16 live screens (4x4)
    n_s4 = int(5.4 * FPS)
    for i in range(n_s4):
        lit = min(16, 9 + i // 7)
        fl = (lit - 1) if (i < 7 * 7 + 6 and (i % 7) < 5) else -1
        items16 = [(pip_feeds_25[k][0](i + 120), pip_feeds_25[k][1], pip_feeds_25[k][2]) for k in range(16)]
        im = G.compose_autopilot_wall(
            6, 7, "AUTOMATED AUTOPILOT TESTING", items16,
            "Before any build ships, the full suite sweeps all 496 maps, all 87\nmusic tracks, and all 1,171 compressed archives automatically.",
            layout_mode="grid16", stats_banner=f"{lit} PARALLEL PILOTS   •   496 MAPS   •   PASS",
            active_count=lit, flash_idx=fl,
        )
        tl.emit(im, "ch06_pilot_16" if i == n_s4 - 40 else None)

    # Stage 5 (7.5s): Cascade 16 -> 25 SIMULTANEOUS LIVE 60 FPS SCREENS (5x5 WALL!!)
    n_s5 = int(7.5 * FPS)
    for i in range(n_s5):
        lit = min(25, 16 + i // 6)
        fl = (lit - 1) if (i < 9 * 6 + 6 and (i % 6) < 4) else -1
        items25 = [(pip_feeds_25[k][0](i + 180 + k * 7), pip_feeds_25[k][1], pip_feeds_25[k][2]) for k in range(25)]
        im = G.compose_autopilot_wall(
            6, 7, "AUTOMATED AUTOPILOT TESTING", items25,
            "25 live test feeds across both 2 MB and 8 MB emulators — catching\nedge-case hardware bugs in minutes so every corner stays spotless.",
            layout_mode="grid25", stats_banner=f"{lit} LIVE PILOTS  •  496 MAPS  •  87 BGM  •  0 BUGS",
            active_count=lit, flash_idx=fl,
        )
        tl.emit(im, "ch06_pilot_25" if i == n_s5 - 60 else None)

    # Track 8: Pure Chrono Trigger Main Theme Reprise (ZERO SFX!) for Chapter 7 Benchmarks + Release Credits
    tl.start_music("bgm_main_clean", offset_s=0.2, vol=0.82, xfade_s=1.8)

    # Chapter 07 (24s Chart + 8.5s Release/Credits Card)
    emit_chapter_v2(
        tl, 7, 7, "FINAL BENCHMARKS & RELEASE",
        [
            (diag_bench3, "Here is the final comparison: 0.00s pause menus everywhere (11.13s -> 0s),\n2.9x faster battles on stock 2 MB, and up to 9.8x faster on 8 MB RAM.", 6.0),
            (diag_bench3, "Stock 2 MB works identically on real PlayStation hardware and 2 MB\nemulators, while 8 MB setups unlock RAM8 automatically on the same disc.", 6.0),
            (diag_bench3, "Chrono Trigger Fast Load v1.0 releases on 12/02/2026 at\ngithub.com/pepasjc/chrono-trigger-fast-load — thanks for watching!", 6.0),
            (diag_bench3, "If you enjoyed this deep dive, please leave a like and subscribe!\nFollow @pepasjc for more PlayStation 1 restoration and speed hacks.", 6.0),
        ],
        broll_take="broll_fair", broll_start=120,
        broll_label="Fast Load v1.0 — 12/02/2026\ngithub.com/pepasjc/chrono-trigger-fast-load\nLike & Subscribe  •  @pepasjc",
    )

    # Chrono Trigger Release & Credits Card (8.5s, fades smoothly to black before post-credits teaser)
    print("[Part 2] Rendering Release & Credits Card (12/02/2026)...", flush=True)
    outro_bg = T("bgm_zeal").frame(400)
    outro_n = 510
    outro_card = G.compose_title_card(
        outro_bg,
        [("CHRONO TRIGGER (PS1)", 90, G.GOLD), ("FAST LOAD PATCH v1.0", 72, G.WHITE)],
        subtitle="RELEASING 12/02/2026   •   https://github.com/pepasjc/chrono-trigger-fast-load",
        pill="THANKS FOR WATCHING   •   @pepasjc",
    )
    d = ImageDraw.Draw(outro_card)
    cta_txt = "ENJOYED THIS VIDEO?   LEAVE A LIKE & SUBSCRIBE!"
    cta_f = G.fit_font(d, cta_txt, "segoeuib.ttf", 32, G.W - 260)
    cta_bb = d.textbbox((0, 0), cta_txt, font=cta_f)
    cta_w = (cta_bb[2] - cta_bb[0]) + 76
    G.draw_rounded_box(
        d, [(G.W - cta_w) // 2, 768, (G.W + cta_w) // 2, 838],
        fill=(24, 34, 58), outline=G.AMBER, width=3, radius=32,
    )
    G.draw_shadow_text(d, (G.W // 2, 803), cta_txt, cta_f, G.WHITE, off=2, anchor="mm")
    G.draw_fit_text(d, (G.W // 2, 924), "PATCH & SOURCE CODE:   github.com/pepasjc/chrono-trigger-fast-load", "segoeuib.ttf", 36, G.W - 140, G.CYAN, off=2, anchor="mm")
    for i in range(outro_n):
        im = outro_card if i <= outro_n - 60 else _fade_rgb(outro_card, (outro_n - i) / 60.0)
        tl.emit(im, "outro_end" if i == 180 else None)

    # ================================================================
    # POST-CREDITS TEASER (~9.0s): CLEAN RECENT X-MEN: CHILDREN OF THE ATOM (PS1)!
    # ================================================================
    print("[Post-Credits] Rendering updated X-Men: Children of the Atom teaser (teaser_cota_v2)...", flush=True)
    tl.stop_music(fade_s=0.6)
    black = Image.new("RGB", (G.W, G.H), (0, 0, 0))
    for _ in range(24):
        tl.emit(black)

    cota = T("teaser_cota_v2")
    # 2.5s clean Character Select (highlighting visible Row 2: JUG / MAG / AKU!)
    sel_start = 20
    sel_n = 150
    # 6.0s clean 60 FPS Wolverine vs Cyclops combat (including native XFONT First Blood achievement!)
    fgt_start = cota.marks["fight"] + 110
    fgt_n = min(330, cota.n_frames - fgt_start)

    tl.add_sfx(sel_n, "teaser_cota_v2", sel_start, gain=0.90, duck=0.0, norm_rms=0.095)
    for i in range(sel_n):
        fl = max(0.0, 1.0 - i / 10.0) * 0.75
        tl.emit(G.compose_teaser_cota(cota.frame(sel_start + i), phase_idx=0, flash_alpha=fl),
                "teaser_cota_sel" if i == 90 else None)

    tl.add_sfx(fgt_n, "teaser_cota_v2", fgt_start, gain=0.95, duck=0.0, norm_rms=0.105)
    for i in range(fgt_n):
        fl = max(0.0, 1.0 - i / 8.0) * 0.55
        im = G.compose_teaser_cota(cota.frame(fgt_start + i), phase_idx=1, flash_alpha=fl)
        if i > fgt_n - 45:
            im = _fade_rgb(im, (fgt_n - i) / 45.0)
        tl.emit(im, "teaser_cota_fgt" if i == 175 else None)

    import render_video as RV
    RV.OUT_SHEET = OUT_SHEET
    tl.finish_video_and_mux()


if __name__ == "__main__":
    main()
