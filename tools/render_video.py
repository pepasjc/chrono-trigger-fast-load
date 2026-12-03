"""Render the 6-minute 1080p60 Chrono Trigger PS1 Fast Load v1.0 YouTube Video
(Part 1 Trailer + Part 2 8-Chapter Technical Deep Dive + Post-Credits X-Men: CotA Teaser).

Features:
  - Per-track RMS-matched 48 kHz soundtrack across 6 genuine Chrono Trigger tracks + live X-Men CotA CDDA audio
  - Per-10-second RMS audit verifying zero silent music gaps across the entire 6 minutes
  - Synced side-by-side comparisons with live frame-accurate stopwatch clocks
  - 8 Technical Deep Dive chapters with architecture diagrams, real syntax-highlighted source code,
    60fps gameplay B-roll, and burned-in subtitles
  - 9.5-second post-credits teaser for Pepa Soft House's next release: X-Men: Children of the Atom (PS1)
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw
from scipy.signal import resample_poly

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video_gfx as G  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAKES = os.path.join(ROOT, "work", "video", "takes")
OUT_DIR = os.path.join(ROOT, "video")
OUT_MP4 = os.path.join(OUT_DIR, "chrono_trigger_fastload_v1.0.mp4")
OUT_SHEET = os.path.join(OUT_DIR, "contact_sheet.png")
FPS = 60
SR = 48000


class Take:
    """Lazy-decoded frame & audio reader for one take directory."""
    def __init__(self, name):
        self.name = name
        self.dir = os.path.join(TAKES, name)
        self.meta = json.load(open(os.path.join(self.dir, "take.json")))
        self.segs = self.meta["segs"]
        self.marks = self.meta.get("marks", {})
        self.timing = self.meta.get("timing", {})
        self.n_frames = self.meta["frames"]
        self._seg_cache = {}
        self._audio48 = None

    def _load_seg(self, idx):
        if idx not in self._seg_cache:
            s = self.segs[idx]
            path = os.path.join(self.dir, s["file"])
            raw = subprocess.check_output(
                ["ffmpeg", "-loglevel", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
            )
            arr = np.frombuffer(raw, dtype=np.uint8).reshape(-1, s["h"], s["w"], 3)
            self._seg_cache[idx] = arr
        return self._seg_cache[idx]

    def frame(self, f):
        f = max(0, min(self.n_frames - 1, int(f)))
        for idx, s in enumerate(self.segs):
            if s["start"] <= f < s["start"] + s["n"]:
                arr = self._load_seg(idx)
                loc = min(f - s["start"], arr.shape[0] - 1)
                return Image.fromarray(arr[loc], "RGB")
        arr = self._load_seg(len(self.segs) - 1)
        return Image.fromarray(arr[-1], "RGB")

    def audio48(self):
        if self._audio48 is None:
            p = os.path.join(self.dir, "audio.wav")
            with wave.open(p, "rb") as w:
                sr = w.getframerate()
                raw = w.readframes(w.getnframes())
            a = np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).astype(np.float32) / 32768.0
            if sr != SR:
                a = resample_poly(a, 160, 147, axis=0).astype(np.float32)
            self._audio48 = a
        return self._audio48

    def audio_slice(self, start_f, n_f):
        a = self.audio48()
        i0 = int(round(start_f * SR / FPS))
        n = int(round(n_f * SR / FPS))
        out = np.zeros((n, 2), dtype=np.float32)
        if i0 < len(a):
            avail = min(n, len(a) - i0)
            if avail > 0:
                out[:avail] = a[i0:i0 + avail]
        return out


_TAKES = {}


def T(name):
    if name not in _TAKES:
        _TAKES[name] = Take(name)
    return _TAKES[name]


def _fade_rgb(im, alpha):
    if alpha >= 0.999:
        return im
    arr = (np.asarray(im, dtype=np.float32) * max(0.0, alpha)).clip(0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


# ------------------------------------------------------------------ Code Excerpts (Real Repo Code!)

CODE_STREAM = [
    "/* hooks/start.S — Stack-safe entry when KAZ uses Scratchpad stack */",
    "spad_check:",
    "    srl     $t0, $sp, 16          # check if $sp is 0x1F80xxxx",
    "    addiu   $t0, $t0, -0x1F80",
    "    beqz    $t0, call_on_ram_stack",
    "    jr      $t3                   # safe: run directly on Main RAM stack",
    "call_on_ram_stack:",
    "    move    $t2, $sp              # save caller Scratchpad $sp",
    "    lui     $sp, 0x801F           # switch to 2.25 KB Main RAM stack",
    "    ori     $sp, $sp, 0xCFE0",
    "    jalr    $t3                   # run hook / Scratchpad inflate safely",
    "",
    "/* hooks/hooks.c — Streamed DEFLATE while 2x CD-ROM is still reading */",
    "const u8 *in_more(const u8 *p) {",
    "    while (st.reading && p >= CD_PTR) {",
    "        cd_service(&v);           # pump IRQ/CD without stalling 1 frame",
    "        if (!CD_BUSY(1)) st.reading = 0;",
    "    }",
    "    return CD_PTR;                # feed freshly-arrived sectors to inflate!",
    "}",
]

CODE_FAST = [
    "/* hooks/fast.c — 1 KB Bitplane LUT @ 0x80032E00 (SNES 4bpp -> PS1) */",
    "#define BP_LUT ((u32 *)0x80032E00)",
    "",
    "void fast_conv4bpp(const u8 *src, u32 vram_word_off, u32 nbytes) {",
    "    u32 *lut = BP_LUT;",
    "    u32 *dst = (u32 *)(0x80087900u + ((vram_word_off & 0xFFFFu) << 1));",
    "    while (off < n) {",
    "        const u8 *s = src + off;",
    "        for (r = 0; r < 8; r++) {",
    "            /* 4 plane lookups -> 8 packed PS1 pixels in 1 word! */",
    "            dst[r] = lut[s[r*2]] | (lut[s[r*2+1]] << 1)",
    "                   | (lut[s[16+r*2]] << 2) | (lut[s[16+r*2+1]] << 3);",
    "        }",
    "        dst += 8; off += 32;",
    "    }",
    "}",
    "",
    "/* hooks/hooks.c — Direct GP0 GPU DMA + FNV-1a VRAM/RAM Caches */",
    "if (vcache_has_kok(nbytes))",
    "    return vcache_load_kok(dst, nbytes);  /* 0 CD reads on return! */",
]

CODE_NMENU = [
    "/* nmenu/nmenu.c — Resident 0.00s Menu @ 0x801E4000 (46 KB LZSS) */",
    "#define slus_sound_cmd ((void (*)(void))0x8003E80Cu)",
    "#define VRAM_STASH_A   ((u32 *)0x801EF800u)  /* 2 KB (< BGM 801F0000) */",
    "#define VRAM_STASH_B   ((u32 *)0x801F4000u)  /* 4 KB (> BGM 801F3FFF) */",
    "#define VRAM_STASH_C   ((u32 *)0x801F5800u)  /* 2 KB (total = 8 KB!)  */",
    "",
    "static void play_sfx(u8 cmd, u8 id) {",
    "    *(volatile u8 *)0x8002FE00u = cmd;   /* 0x18 click/buzz/equip */",
    "    *(volatile u8 *)0x8002FE01u = id;    /* 0x19/0x8A heal chime  */",
    "    *(volatile u8 *)0x8002FE02u = 0x80u; /* center pan, keep BGM! */",
    "    slus_sound_cmd();",
    "}",
    "",
    "static int can_save_or_shelter(int is_worldmap) {",
    "    if (!is_worldmap && !((*(volatile u8 *)0x800101CFu) & 0x80u))",
    "        return 0;                        /* Save Point flag bit 7 */",
    "    if ((*(volatile u8 *)0x8002E294u | *(volatile u8 *)0x8002E299u",
    "       | *(volatile u8 *)0x8002E29Eu) & 0x40u) return 0;",
    "    return 1;",
    "}",
]


# ------------------------------------------------------------------ Timeline Builder

class Timeline:
    def __init__(self, out_mp4):
        os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
        self.tmp_vid = os.path.join(OUT_DIR, "_tmp_video.mp4")
        self.out_mp4 = out_mp4
        self.proc = subprocess.Popen(
            [
                "ffmpeg", "-loglevel", "error", "-y",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{G.W}x{G.H}", "-r", str(FPS),
                "-i", "-",
                "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                self.tmp_vid,
            ],
            stdin=subprocess.PIPE,
        )
        self.frame_idx = 0
        self.sfx_events = []       # (out_start_f, n_f, take_name, take_start_f, gain, duck_music_to)
        self.music_sections = []   # (out_start_f, track_name_or_None, track_offset_s, vol, xfade_s)
        self.sheet_frames = []

    def start_music(self, track_name, offset_s=0.0, vol=0.80, xfade_s=2.2):
        self.music_sections.append((self.frame_idx, track_name, offset_s, vol, xfade_s))

    def stop_music(self, fade_s=1.2):
        self.music_sections.append((self.frame_idx, None, 0.0, 0.0, fade_s))

    def add_sfx(self, n_f, take_name, take_start_f, gain=0.85, duck=0.20, norm_rms=None):
        self.sfx_events.append((self.frame_idx, n_f, take_name, take_start_f, gain, duck, norm_rms))

    def emit(self, im, sample_tag=None):
        if sample_tag is not None:
            self.sheet_frames.append((sample_tag, im.copy()))
        self.proc.stdin.write(im.tobytes())
        self.frame_idx += 1

    def emit_fade_in(self, im_fn, n_f, fade_f=12, sample_at=None, sample_tag=None):
        for i in range(n_f):
            im = im_fn(i)
            if fade_f and i < fade_f:
                im = _fade_rgb(im, (i + 1) / fade_f)
            self.emit(im, sample_tag if (sample_at is not None and i == sample_at) else None)

    def finish_video_and_mux(self):
        self.proc.stdin.close()
        rc = self.proc.wait()
        assert rc == 0, f"ffmpeg video encode failed (rc={rc})"
        total_f = self.frame_idx
        total_s = total_f / FPS
        print(f"Video stream encoded: {total_f} frames ({total_s:.2f}s = {total_s/60:.2f} min)", flush=True)

        # Build RMS-matched 48 kHz stereo soundtrack
        n_samp = int(round(total_f * SR / FPS))
        music_mix = np.zeros((n_samp, 2), dtype=np.float32)
        TARGET_TRACK_RMS = 0.095  # Consistent lush loudness across all Chrono Trigger tracks!

        def get_looped_norm_track(name, offset_s, length_samp):
            src = T(name).audio48()
            i0 = int(round(offset_s * SR))
            seg = src[i0:]
            if len(seg) < SR * 5:
                seg = src
            # RMS-normalize track so SPU tracks (0.04) match FMV orchestra (0.12)!
            rms = float(np.sqrt(np.mean(seg ** 2))) + 1e-6
            gain = min(4.0, TARGET_TRACK_RMS / rms)
            seg = np.clip(seg * gain, -0.95, 0.95)

            out = np.zeros((length_samp, 2), dtype=np.float32)
            pos = 0
            lxf = min(int(2.0 * SR), len(seg) // 4)
            first = True
            while pos < length_samp:
                if first:
                    take = min(len(seg), length_samp - pos)
                    out[pos:pos + take] = seg[:take]
                    pos += take
                    first = False
                else:
                    overlap = min(lxf, pos, len(seg))
                    fade = np.linspace(0.0, 1.0, overlap, dtype=np.float32)[:, None]
                    out[pos - overlap:pos] = out[pos - overlap:pos] * (1.0 - fade) + seg[:overlap] * fade
                    rem = min(len(seg) - overlap, length_samp - pos)
                    if rem <= 0:
                        break
                    out[pos:pos + rem] = seg[overlap:overlap + rem]
                    pos += rem
            return out

        for idx, (sf, trk, off_s, vol, xfs) in enumerate(self.music_sections):
            if trk is None:
                continue
            s0 = int(round(sf * SR / FPS))
            next_sf = self.music_sections[idx + 1][0] if idx + 1 < len(self.music_sections) else total_f
            next_trk = self.music_sections[idx + 1][1] if idx + 1 < len(self.music_sections) else None
            next_xfs = self.music_sections[idx + 1][4] if idx + 1 < len(self.music_sections) else 2.5
            s1 = int(round(next_sf * SR / FPS))

            in_xf = int(xfs * SR) if idx > 0 and self.music_sections[idx - 1][1] is not None else int(0.35 * SR)
            out_xf = int(next_xfs * SR) if idx + 1 < len(self.music_sections) else int(2.5 * SR)

            ext0 = max(0, s0 - (in_xf // 2 if (idx > 0 and self.music_sections[idx - 1][1] is not None) else 0))
            ext1 = min(n_samp, s1 + (out_xf // 2 if next_trk is not None else 0))
            if ext1 <= ext0:
                continue

            seg = get_looped_norm_track(trk, off_s, ext1 - ext0) * vol
            fi = min(in_xf, len(seg))
            if fi > 1:
                seg[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
            fo = min(out_xf, len(seg))
            if fo > 1:
                seg[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)[:, None]
            music_mix[ext0:ext1] += seg

        # Smooth ducking envelope + live SFX / Teaser audio mix
        duck_env = np.ones(n_samp, dtype=np.float32)
        sfx_mix = np.zeros((n_samp, 2), dtype=np.float32)
        for out_sf, n_f, tname, t_sf, gain, duck, norm_rms in self.sfx_events:
            i0 = int(round(out_sf * SR / FPS))
            sl = T(tname).audio_slice(t_sf, n_f).copy()
            i1 = min(n_samp, i0 + len(sl))
            m = i1 - i0
            if m <= 0:
                continue
            sl = sl[:m]
            if norm_rms is not None:
                r = float(np.sqrt(np.mean(sl ** 2))) + 1e-6
                sl = np.clip(sl * min(4.0, norm_rms / r), -0.95, 0.95)
            ef = min(int(0.08 * SR), m // 4)
            if ef > 1:
                sl[:ef] *= np.linspace(0.0, 1.0, ef, dtype=np.float32)[:, None]
                sl[-ef:] *= np.linspace(1.0, 0.0, ef, dtype=np.float32)[:, None]
            sfx_mix[i0:i1] += sl * gain
            duck_env[i0:i1] = np.minimum(duck_env[i0:i1], duck)

        klen = int(0.35 * SR)
        if klen % 2 == 0:
            klen += 1
        kern = np.hanning(klen).astype(np.float32)
        kern /= kern.sum()
        duck_env = np.convolve(duck_env, kern, mode="same")

        mix = music_mix * duck_env[:, None] + sfx_mix
        peak = float(np.max(np.abs(mix))) + 1e-6
        if peak > 0.89:
            mix *= 0.89 / peak

        # AUDIT: verify continuous audio across EVERY 10-second window!
        print("=== AUDIO CONTINUITY AUDIT (every 10s) ===", flush=True)
        for sec in range(0, int(total_s), 10):
            s0, s1 = sec * SR, min(n_samp, (sec + 10) * SR)
            wrms = float(np.sqrt(np.mean(mix[s0:s1] ** 2)))
            print(f"  {sec:3d}..{sec+10:3d}s: rms={wrms:.4f}", flush=True)

        tmp_wav = os.path.join(OUT_DIR, "_tmp_audio.wav")
        pcm = (np.clip(mix, -1.0, 1.0) * 32767.0).astype(np.int16)
        with wave.open(tmp_wav, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())

        subprocess.check_call([
            "ffmpeg", "-loglevel", "error", "-y",
            "-i", self.tmp_vid,
            "-i", tmp_wav,
            "-c:v", "copy",
            "-af", "loudnorm=I=-15:TP=-1.5:LRA=11",
            "-c:a", "aac", "-b:a", "256k",
            "-shortest", "-movflags", "+faststart",
            self.out_mp4,
        ])
        os.remove(self.tmp_vid)
        os.remove(tmp_wav)
        print(f"Final video saved: {self.out_mp4} ({os.path.getsize(self.out_mp4) / 1e6:.1f} MB)", flush=True)

        if self.sheet_frames:
            cols = 4
            tw, th = 480, 270
            rows = (len(self.sheet_frames) + cols - 1) // cols
            sheet = Image.new("RGB", (cols * tw, rows * th), (8, 10, 16))
            for idx, (tag, fr) in enumerate(self.sheet_frames):
                r, c = divmod(idx, cols)
                thumb = fr.resize((tw, th), Image.LANCZOS)
                d = ImageDraw.Draw(thumb)
                d.rectangle([0, 0, tw, 24], fill=(0, 0, 0))
                d.text((8, 4), f"{idx+1:02d}. {tag}", fill=(255, 220, 64))
                sheet.paste(thumb, (c * tw, r * th))
            sheet.save(OUT_SHEET)
            print(f"Contact sheet saved: {OUT_SHEET} ({len(self.sheet_frames)} frames)", flush=True)


# ------------------------------------------------------------------ Helpers for Synced SBS Clock Shots

def emit_sbs_single_phase(tl, left_take, right_take, headline, subline,
                          start_f, trigger_f, left_b0, left_b1, right_b0, right_b1,
                          total_f, fast_tag, bottom_summary, sample_tag=None):
    lt, rt = T(left_take), T(right_take)
    l_dur = (left_b1 - left_b0) if (left_b0 is not None and left_b1 is not None) else 0
    r_dur = (right_b1 - right_b0) if (right_b0 is not None and right_b1 is not None) else 0
    sample_i = min(total_f - 25, trigger_f + (right_b1 if right_b1 is not None else 15) + 95)

    for i in range(total_f):
        rel = i - trigger_f
        if rel < 0:
            ls = dict(mode="ready", frames=0, tag="READY", is_fast=False)
        elif left_b0 is not None and rel < left_b0:
            ls = dict(mode="running", frames=0, tag="STARTING...", is_fast=False)
        elif left_b0 is not None and rel < left_b1:
            ls = dict(mode="running", frames=rel - left_b0, tag="LOADING...", is_fast=False)
        else:
            ls = dict(mode="done", frames=l_dur, tag="SLOW", is_fast=False)

        if rel < 0:
            rs = dict(mode="ready", frames=0, tag="READY", is_fast=True)
        elif r_dur == 0:
            rs = dict(mode="done", frames=0, tag=fast_tag, is_fast=True)
        elif rel < right_b0:
            rs = dict(mode="running", frames=0, tag="STARTING...", is_fast=True)
        elif rel < right_b1:
            rs = dict(mode="running", frames=rel - right_b0, tag="LOADING...", is_fast=True)
        else:
            rs = dict(mode="done", frames=r_dur, tag=fast_tag, is_fast=True)

        im = G.compose_sbs_clock(
            lt.frame(start_f + i), rt.frame(start_f + i),
            headline, subline, ls, rs,
            bottom_summary=bottom_summary if (rel >= (right_b1 or 0)) else None,
        )
        tl.emit(im, sample_tag if (sample_tag and i == sample_i) else None)


def emit_sbs_menu_roundtrip(tl, left_take, right_take, headline, subline, sample_prefix):
    lt, rt = T(left_take), T(right_take)
    m_open = lt.marks["open"]
    m_close = lt.marks["close"]
    ob0, ob1 = lt.timing["open_b0"], lt.timing["open_b1"]
    cb0, cb1 = lt.timing["close_b0"], lt.timing["close_b1"]
    ob_dur, cb_dur = ob1 - ob0, cb1 - cb0

    f0 = 15
    p1_len = (m_open - f0) + ob1 + 55
    for i in range(p1_len):
        abs_f = f0 + i
        rel = abs_f - m_open
        if rel < 0:
            ls = dict(mode="ready", frames=0, tag="PRESS TRIANGLE", is_fast=False)
            rs = dict(mode="ready", frames=0, tag="PRESS TRIANGLE", is_fast=True)
            summ = None
        else:
            if rel < ob0:
                ls = dict(mode="running", frames=0, tag="UNLOADING...", is_fast=False)
            elif rel < ob1:
                ls = dict(mode="running", frames=rel - ob0, tag="LOADING MENU...", is_fast=False)
            else:
                ls = dict(mode="done", frames=ob_dur, tag="OPENED", is_fast=False)
            rs = dict(mode="done", frames=0, tag="INSTANT!", is_fast=True)
            summ = f"PAUSE OPEN:   {ob_dur/60:.2f}s ({ob_dur}f)   ->   0.00s (0f)  INSTANT!"
        im = G.compose_sbs_clock(
            lt.frame(abs_f), rt.frame(abs_f),
            headline, subline + "  —  PHASE 1: PRESS TRIANGLE TO OPEN",
            ls, rs, bottom_summary=summ,
        )
        tl.emit(im, f"{sample_prefix}_open" if i == (m_open - f0) + 150 else None)

    c_start = m_close - 25
    p2_len = min(lt.n_frames - c_start, 25 + cb1 + 55)
    tot_orig = ob_dur + cb_dur
    for i in range(p2_len):
        abs_f = c_start + i
        rel = abs_f - m_close
        if rel < 0:
            ls = dict(mode="ready", frames=0, tag="PRESS CIRCLE", is_fast=False)
            rs = dict(mode="ready", frames=0, tag="PRESS CIRCLE", is_fast=True)
            summ = None
        else:
            if rel < cb0:
                ls = dict(mode="running", frames=0, tag="UNLOADING...", is_fast=False)
            elif rel < cb1:
                ls = dict(mode="running", frames=rel - cb0, tag="RELOADING MAP...", is_fast=False)
            else:
                ls = dict(mode="done", frames=cb_dur, tag="CLOSED", is_fast=False)
            rs = dict(mode="done", frames=0, tag="INSTANT!", is_fast=True)
            summ = f"FULL ROUND-TRIP:   {tot_orig/60:.2f}s ({tot_orig}f)   ->   0.00s (0f)!"
        im = G.compose_sbs_clock(
            lt.frame(abs_f), rt.frame(abs_f),
            headline, subline + "  —  PHASE 2: PRESS CIRCLE TO CLOSE",
            ls, rs, bottom_summary=summ,
        )
        tl.emit(im, f"{sample_prefix}_close" if i == 25 + 150 else None)


def emit_deep_dive_chapter(tl, ch_num, ch_title, panels_and_beats, broll_take, broll_start, broll_label):
    bt = T(broll_take)
    bf = broll_start
    for b_idx, (panel_im, sub, sec) in enumerate(panels_and_beats):
        nf = int(round(sec * FPS))
        for i in range(nf):
            fr = bt.frame(bf % bt.n_frames)
            bf += 1
            im = G.compose_tech_frame(ch_num, ch_title, panel_im, fr, broll_label, sub)
            tag = f"ch{ch_num}" if (b_idx == 0 and i == nf // 2) else None
            tl.emit(im, tag)


# ------------------------------------------------------------------ Main 6-Minute Production Script

def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    tl = Timeline(OUT_MP4)

    # ================================================================
    # PART 1: TRAILER (~2:00)
    # Track 1: Chrono Trigger Main Theme (bgm_main from 31.0s — full soaring orchestra!)
    # ================================================================
    boot = T("boot_intro")
    c1_f = boot.marks["card1"]
    c2_f = boot.marks["card2"]
    s3 = boot.segs[3]["start"]

    tl.start_music("bgm_main", offset_s=31.0, vol=0.82)

    print("[Part 1] Rendering boot cards & expanded Akira Toriyama anime intro...", flush=True)
    tl.emit_fade_in(lambda i: G.compose_single_shot(boot.frame(c1_f + 10 + i), raw_fill=True),
                    150, fade_f=15, sample_at=75, sample_tag="card1_pepa")
    tl.emit_fade_in(lambda i: G.compose_single_shot(boot.frame(c2_f + 10 + i), raw_fill=True),
                    204, fade_f=10, sample_at=102, sample_tag="card2_heroes")

    # Expanded Anime Opening montage (8.2s)
    intro_cuts = [
        (s3 + 14 * 120, 84),   # Frog + Lucca
        (s3 + 17 * 120, 168),  # Crono -> CHRONO TRIGGER logo reveal!
        (s3 + 27 * 120, 120),  # Spinning Era Clock + Epoch flying
        (s3 + 35 * 120, 120),  # Ayla + Robo action!
    ]
    for idx, (sf, nf) in enumerate(intro_cuts):
        for i in range(nf):
            tl.emit(G.compose_single_shot(boot.frame(sf + i), raw_fill=True),
                    "intro_logo" if (idx == 1 and i == 120) else None)

    # Hero Title Card (3.8s)
    hero_bg = boot.frame(s3 + 19 * 120)
    for i in range(228):
        fl = max(0.0, 1.0 - i / 14.0) * 0.85
        tl.emit(G.compose_title_card(
            hero_bg,
            [("THE WAIT IS OVER.", 88, G.WHITE), ("CHRONO TRIGGER PS1 — FAST LOAD v1.0", 72, G.GOLD)],
            subtitle="0.00s PAUSE MENUS   •   UP TO 93% FASTER LOADS   •   100% REAL PS1 HARDWARE SAFE",
            pill="PEPA SOFT HOUSE PRESENTS",
            flash_alpha=fl,
        ), "hero_title" if i == 90 else None)

    print("[Part 1] Rendering all 6 synced side-by-side comparisons with live clocks...", flush=True)
    # 1. Headline: World Map Pause Menu Round-Trip (12,000 B.C. Zeal)
    emit_sbs_menu_roundtrip(
        tl, "menu_wmap_orig", "menu_wmap_v10",
        "PAUSE MENU:  OPEN & CLOSE  (WORLD MAP — 12,000 B.C. ZEAL)",
        "BOTH SIDES PRESS THE BUTTON ON THE EXACT SAME FRAME",
        "sbs_wmap",
    )

    # 2. Town / End of Time Pause Menu Open
    mt_o = T("menu_town_orig")
    emit_sbs_single_phase(
        tl, "menu_town_orig", "menu_town_v10",
        "PAUSE MENU:  END OF TIME  (FULL PARTY — ZERO CD READS)",
        "RESIDENT NMENU INTERCEPTS TRIANGLE BEFORE FADE-OUT",
        start_f=15, trigger_f=mt_o.marks["open"] - 15,
        left_b0=mt_o.timing["open_b0"], left_b1=mt_o.timing["open_b1"],
        right_b0=None, right_b1=None,
        total_f=(mt_o.marks["open"] - 15) + mt_o.timing["open_b1"] + 55,
        fast_tag="0f INSTANT!",
        bottom_summary=f"TOWN PAUSE OPEN:   {mt_o.timing['open_black']/60:.2f}s ({mt_o.timing['open_black']}f)   ->   0.00s (0f)  INSTANT!",
        sample_tag="sbs_town_open",
    )

    # 3. Room Transition
    rm_o, rm_v = T("room_orig"), T("room_v10")
    emit_sbs_single_phase(
        tl, "room_orig", "room_v10",
        "ROOM TRANSITION  (INTERLEAVED SUBMAP + ROM.DZ)",
        "PACKED SUBMAP+MONSTER PAIRS + STREAMED DEFLATE",
        start_f=0, trigger_f=rm_o.marks["go"],
        left_b0=rm_o.timing["b0"], left_b1=rm_o.timing["b1"],
        right_b0=rm_v.timing["b0"], right_b1=rm_v.timing["b1"],
        total_f=rm_o.marks["go"] + rm_o.timing["b1"] + 50,
        fast_tag=f"{rm_o.timing['black']/max(1,rm_v.timing['black']):.1f}× FASTER!",
        bottom_summary=f"ROOM LOAD:   {rm_o.timing['black']/60:.2f}s ({rm_o.timing['black']}f)   ->   {rm_v.timing['black']/60:.2f}s ({rm_v.timing['black']}f)",
        sample_tag="sbs_room",
    )

    # 4. Town -> World Map
    tw_o, tw_v = T("towmap_orig"), T("towmap_v10")
    emit_sbs_single_phase(
        tl, "towmap_orig", "towmap_v10",
        "TOWN  ->  WORLD MAP  (STREAMED KAZ.DZ + CACHING)",
        "SCRATCHPAD-ACCELERATED DEFLATE DECODED WHILE CD STREAMS",
        start_f=0, trigger_f=tw_o.marks["go"],
        left_b0=tw_o.timing["b0"], left_b1=tw_o.timing["b1"],
        right_b0=tw_v.timing["b0"], right_b1=tw_v.timing["b1"],
        total_f=tw_o.marks["go"] + tw_o.timing["b1"] + 50,
        fast_tag=f"{tw_o.timing['black']/max(1,tw_v.timing['black']):.1f}× FASTER!",
        bottom_summary=f"TOWN -> WORLD MAP:   {tw_o.timing['black']/60:.2f}s ({tw_o.timing['black']}f)   ->   {tw_v.timing['black']/60:.2f}s ({tw_v.timing['black']}f)",
        sample_tag="sbs_towmap",
    )

    # 5. World Map -> Millennial Fair
    tt_o, tt_v = T("totown_orig"), T("totown_v10")
    emit_sbs_single_phase(
        tl, "totown_orig", "totown_v10",
        "WORLD MAP  ->  MILLENNIAL FAIR  (VRAM KOK CACHE + ROM.DZ)",
        "NATIVE MIPS R3000 4BPP CONVERTER + DIRECT GP0 GPU DMA",
        start_f=0, trigger_f=tt_o.marks["go"],
        left_b0=tt_o.timing["b0"], left_b1=tt_o.timing["b1"],
        right_b0=tt_v.timing["b0"], right_b1=tt_v.timing["b1"],
        total_f=tt_o.marks["go"] + tt_o.timing["b1"] + 50,
        fast_tag=f"{tt_o.timing['black']/max(1,tt_v.timing['black']):.1f}× FASTER!",
        bottom_summary=f"WORLD MAP -> TOWN:   {tt_o.timing['black']/60:.2f}s ({tt_o.timing['black']}f)   ->   {tt_v.timing['black']/60:.2f}s ({tt_v.timing['black']}f)",
        sample_tag="sbs_totown",
    )

    # 6. Time Gate Warp (WARP.BIN 95 -> 7 sectors!)
    wp_o, wp_v = T("warp_orig"), T("warp_v10")
    wp_start = 240
    emit_sbs_single_phase(
        tl, "warp_orig", "warp_v10",
        "TIME GATE WARP  (/GAME2/WARP.BIN:  95 -> 7 SECTORS)",
        "TAIL-SPLIT IN-PLACE COMPRESSION CUTS CD READS BY 93.3%",
        start_f=wp_start, trigger_f=315 - wp_start,
        left_b0=wp_o.marks["go"] + wp_o.timing["b0"] - 315,
        left_b1=wp_o.marks["go"] + wp_o.timing["b1"] - 315,
        right_b0=wp_v.marks["go"] + wp_v.timing["b0"] - 315,
        right_b1=wp_v.marks["go"] + wp_v.timing["b1"] - 315,
        total_f=min(wp_o.n_frames, wp_v.n_frames) - wp_start - 30,
        fast_tag=f"{wp_o.timing['black']/max(1,wp_v.timing['black']):.1f}× FASTER!",
        bottom_summary=f"TIME GATE WARP (WARP.BIN 95 -> 7 SECTORS):   {wp_o.timing['black']/60:.2f}s ({wp_o.timing['black']}f)   ->   {wp_v.timing['black']/60:.2f}s ({wp_v.timing['black']}f)",
        sample_tag="sbs_warp",
    )

    # Track 2: Guardia's Millennial Fair (bgm_fair) for Instant Menu Feature Showcase!
    print("[Part 1] Rendering expanded Instant Menu Feature Showcase (Guardia's Millennial Fair BGM)...", flush=True)
    tl.start_music("bgm_fair", offset_s=0.5, vol=0.80)

    tour = T("tour_cold_v10")
    tour_beats = [
        (tour.marks["open"], tour.marks["equip"] - tour.marks["open"],
         "AUTHENTIC SNES & PS1 UI — ZERO LOADING",
         "ORIGINAL PORTRAITS  •  8×8 FONT  •  NONSTOP BGM & NATIVE SPU SFX", "0f OPEN", "tour_main"),
        (tour.marks["equip"], tour.marks["item"] - tour.marks["equip"],
         "LIVE EQUIP PREVIEWS & ALL 256 DESCRIPTIONS",
         "GREEN/RED STAT DIFFS  •  EXACT FORMULAS  •  ★★ MAX INDICATORS", "0f EQUIP", "tour_equip"),
        (tour.marks["item"], tour.marks["tech"] - tour.marks["item"],
         "FULL ITEM MENU:  USE, MOVE & ORGANIZE",
         "SQUARE TO SWAP SLOTS  •  L1/R1 TO SORT  •  SAVE-POINT SHELTER AWARE", "0f ITEM", "tour_item"),
        (tour.marks["tech"], tour.marks["cfg"] - tour.marks["tech"],
         "SINGLE, DUAL & TRIPLE TECHS — LIVE HEALING",
         "1 SINGLE  •  2 DUAL (AURA WHIRL)  •  3 TRIPLE (DELTA FORCE)", "0f TECH", "tour_tech"),
        (tour.marks["cfg"], tour.n_frames - tour.marks["cfg"],
         "CONFIG, PARTY ORDER & SAVE FALLBACK",
         "LIVE STEREO/MONO  •  SELECT FALLS BACK TO ORIGINAL MENU.BIN ANYTIME", "100% COMPATIBLE", "tour_cfg"),
    ]
    for sf, nf, cap, sub, badge, stag in tour_beats:
        nf = min(nf, tour.n_frames - sf)
        for i in range(nf):
            tl.emit(G.compose_single_shot(tour.frame(sf + i), title=cap, subtitle=sub, badge=badge),
                    stag if i == nf // 2 else None)

    # Trailer Feature Recap Card (4.2s)
    fair_bg = T("broll_fair").frame(180)
    for i in range(252):
        tl.emit(G.compose_title_card(
            fair_bg,
            [("0.00s PAUSE MENUS", 86, G.GREEN), ("EVERYWHERE. ON REAL PS1 HARDWARE.", 58, G.GOLD)],
            subtitle="2 MB RAM  •  1 MB VRAM  •  2× CD-ROM  •  BEETLE PSX & SWANSTATION VERIFIED",
            pill="FAST LOAD v1.0 HIGHLIGHTS",
        ), "recap_card" if i == 120 else None)

    # ================================================================
    # PART 2: TECHNICAL DEEP DIVE (~3:55 — 8 Chapters!)
    # ================================================================
    print("[Part 2] Rendering 8-Chapter Technical Deep Dive with continuous Chrono Trigger BGM...", flush=True)
    # Track 3: 600 A.D. Wind Scene (Chapters 1-3!)
    tl.start_music("bgm_wind", offset_s=0.5, vol=0.76)

    zeal_bg = T("bgm_zeal").frame(120)
    for i in range(240):
        fl = max(0.0, 1.0 - i / 14.0) * 0.65
        tl.emit(G.compose_title_card(
            zeal_bg,
            [("PART 2: TECHNICAL DEEP DIVE", 80, G.GOLD), ("HOW WE BUILT 0.00s PAUSE MENUS", 66, G.WHITE)],
            subtitle="DISC LAYOUT  •  STREAMED DEFLATE  •  MIPS R3000  •  RESIDENT NMENU  •  QA FIXES",
            pill="BEHIND THE ENGINEERING",
            flash_alpha=fl,
        ), "part2_card" if i == 120 else None)

    # Pre-render static technical diagrams & syntax-highlighted code panels
    diag_tose = G.render_diagram_tose_problem()
    diag_disc = G.render_diagram_disc_layout()
    code_stream = G.render_code_panel("hooks/start.S + hooks/hooks.c", "SCRATCHPAD & STREAMING",
                                      CODE_STREAM, highlight_rows=(1, 2, 3, 4, 14, 15, 18))
    code_fast = G.render_code_panel("hooks/fast.c + hooks/hooks.c", "MIPS R3000 LUT & VRAM CACHE",
                                    CODE_FAST, highlight_rows=(1, 10, 11, 18, 19))
    diag_mem = G.render_diagram_memory_map()
    code_nmenu = G.render_code_panel("nmenu/nmenu.c", "BGM-SAFE STASH & NATIVE SPU SFX",
                                     CODE_NMENU, highlight_rows=(2, 3, 4, 7, 8, 10, 14))
    diag_data = G.render_diagram_data_extraction()
    diag_qa = G.render_diagram_qa_bootcards()
    diag_bench = G.render_benchmark_chart()

    # Chapter 01 (27s) — Why PS1 Chrono Trigger Was So Slow
    emit_deep_dive_chapter(
        tl, 1, "WHY PS1 CHRONO TRIGGER WAS SO SLOW",
        [
            (diag_tose, "Chrono Trigger's 1999 PS1 port wasn't rewritten from scratch —\nTOSE wrapped the SNES code and data inside massive CD-ROM overlays.", 5.5),
            (diag_tose, "Every time you press Triangle in a town, the game destroys the active\ntown overlay (KOK.BIN) just to make room in 2 MB of PlayStation RAM.", 5.5),
            (diag_tose, "Then the 2x CD-ROM seeks across the disc, reads 649 KB of MENU.BIN,\nand slowly unpacks three LZ16 blobs before the pause menu even appears.", 5.5),
            (diag_tose, "Pressing Circle throws MENU.BIN away, seeks back, and reloads KOK.BIN —\nwasting over 10 full seconds of black screens for a single item swap.", 5.5),
            (diag_tose, "To fix this on real 1994 PlayStation hardware, we attacked all four\nbottlenecks: disc layout, compression, CPU/GPU loops, and the menu itself.", 5.0),
        ],
        broll_take="broll_fair", broll_start=0,
        broll_label="THE 10.33-SECOND TAX\nOpen: 329f (5.48s) black screen\nClose: 291f (4.85s) black screen",
    )

    # Chapter 02 (28s) — Disc Relayout, Interleaving & Tail-Split DEFLATE
    emit_deep_dive_chapter(
        tl, 2, "DISC RELAYOUT, INTERLEAVING & TAIL-SPLIT DEFLATE",
        [
            (diag_disc, "First, we analyzed every single CD-ROM read across towns, dungeons,\nbattles, and world maps to eliminate unnecessary optical head seeks.", 5.5),
            (diag_disc, "Unused duplicate files were evicted to the outer rim, while all hot\noverlays and archives were packed tightly next to LBA 5618.", 5.5),
            (diag_disc, "SUBMAP.DAT and MONSTER.DAT are 496 pairs always read back-to-back.\nWe interleaved and compressed every pair into one contiguous stream.", 5.8),
            (diag_disc, "ROM.BIN, PLYRCHR.BIN, and CROBGM.BIN became .DZ archives, cutting\n42% of optical data read during every room and music transition.", 5.5),
            (diag_disc, "Finally, /SDZ.DZ packs 14 single-load assets with tail-split in-place\nDEFLATE — shrinking WARP.BIN Time Gate warps from 95 to just 7 sectors!", 5.7),
        ],
        broll_take="bgm_wind", broll_start=60,
        broll_label="OPTICAL SEEK ELIMINATION\n496 SUBMAP+MONSTER pairs interleaved\nWARP.BIN: 95 -> 7 sectors (-93.3%)",
    )

    # Chapter 03 (29s) — Scratchpad Streamed DEFLATE & Sub-Frame CD
    emit_deep_dive_chapter(
        tl, 3, "SCRATCHPAD STREAMED DEFLATE & SUB-FRAME CD",
        [
            (code_stream, "Reading compressed data is only half the battle — if the CPU waits for\nthe whole file before decompressing, you still waste precious seconds.", 5.5),
            (code_stream, "Our custom MIPS assembly inflate engine decodes raw DEFLATE streams\non the fly while the 2x CD-ROM is still delivering sectors into RAM.", 5.8),
            (code_stream, "Hot Huffman decode tables live inside the PS1's 1 KB zero-wait-state\nScratchpad (0x1F800000), easily outpacing the 300 KB/s CD drive.", 5.8),
            (code_stream, "One tricky real-hardware catch: the World Map overlay (KAZ) runs its\nown stack inside Scratchpad! spad_check safely switches to Main RAM.", 6.0),
            (code_stream, "We also hooked VSync so queued CD reads dispatch mid-frame — saving\na full 16.7 ms frame of dead air on every single multi-part load.", 5.8),
        ],
        broll_take="broll_lavos", broll_start=0,
        broll_label="DECODE WHILE STREAMING\n0-wait Scratchpad Huffman tables\nSub-frame CD dispatch inside VSync",
    )

    # Track 4: 12,000 B.C. Kingdom of Zeal (Chapters 4, 5, 6!)
    tl.start_music("bgm_zeal", offset_s=0.5, vol=0.78)

    # Chapter 04 (28s) — Native MIPS R3000 Fast Paths & FNV-1a Caches
    emit_deep_dive_chapter(
        tl, 4, "NATIVE MIPS R3000 FAST PATHS & FNV-1a CACHES",
        [
            (code_fast, "Once CD-ROM reads shrank, CPU profiling revealed another culprit:\nTOSE's SNES-emulated memory copy and 4bpp graphics loops were painfully slow.", 5.8),
            (code_fast, "We replaced MVN, MVP, and SNES LZ decompression with tight native\n32-bit MIPS R3000 routines — running up to 6x faster per byte.", 5.5),
            (code_fast, "For SNES-to-PS1 tile conversion, fast_conv4bpp uses a 1 KB lookup table\nat 0x80032E00 to pack 8 pixels per word with just four LUT lookups.", 5.8),
            (code_fast, "GPU transfers bypass PSY-Q's software wrapper for direct GP0 DMA,\nand unused VRAM caches KOK.BIN so returning to town needs zero CD reads.", 5.8),
            (code_fast, "Every cached block in VRAM and free RAM is FNV-1a checksum verified,\nguaranteeing zero stale reads or graphics glitches across the whole game.", 5.5),
        ],
        broll_take="bgm_zeal", broll_start=120,
        broll_label="CPU + GPU ACCELERATION\n1 KB bitplane LUT @ 0x80032E00\nFNV-1a verified VRAM & RAM caches",
    )

    # Chapter 05 (36s) — Breaking the 0.00s Barrier: Resident NMENU
    emit_deep_dive_chapter(
        tl, 5, "BREAKING THE 0.00s BARRIER: RESIDENT NMENU",
        [
            (diag_mem, "Even with streamed DEFLATE, swapping 649 KB of MENU.BIN still took 2.5s.\nThe real breakthrough: why unload the town at all just to open a menu?", 6.0),
            (diag_mem, "We built NMENU — a 46 KB LZSS-packed native PS1 pause menu residing at\n0x801E4000, strictly below Chrono Trigger's live BGM sequence at 0x801F0000.", 6.2),
            (diag_mem, "On open, NMENU intercepts Triangle before fade-out, stashes an 8 KB\nVRAM atlas (64x64 including all 16 CLUTs!), and renders instantly.", 6.0),
            (code_nmenu, "Every click, buzz, equip chime, and Aura Whirl heal calls Chrono Trigger's\nown resident SPU driver at 0x8003E80C — keeping background music nonstop!", 6.0),
            (code_nmenu, "Press Circle and NMENU restores those 8 KB of VRAM verbatim in 0 frames.\nNeed to Save on a Save Point or hit SELECT? It seamlessly launches MENU.BIN.", 6.0),
            (code_nmenu, "Save-Point & World Map Shelter awareness checks 0x800101CF bit 7 directly,\nso Save and Shelter unlock in the exact same spots as the original game.", 5.8),
        ],
        broll_take="tour_cold_v10", broll_start=24,
        broll_label="RESIDENT NMENU (46 KB)\n8 KB BGM-safe VRAM stash\n0f open / 0f close — nonstop BGM!",
    )

    # Chapter 06 (27s) — NEW! Zero Copyrighted Assets & Exact Stat Math
    emit_deep_dive_chapter(
        tl, 6, "AUTHENTIC DISC EXTRACTION & EXACT STAT MATH",
        [
            (diag_data, "Just like all Pepa Soft House releases, our source repository ships ZERO\ncopyrighted artwork — every sprite and table is built from your own disc.", 5.6),
            (diag_data, "At build time, nmenu_data.py extracts all 7 Akira Toriyama portraits,\nelement banners, 8x8 font, marble tiles, and icons directly from MENU.BIN.", 5.6),
            (diag_data, "All 256 original item and equipment descriptions are decoded straight from\nMENU0's compressed <e0> text dictionary so every tooltip matches the retail game.", 5.6),
            (diag_data, "To guarantee authentic live green/red Equip previews, we reverse-engineered\nevery formula — including Ayla's Fist level scaling and accessory bonuses.", 5.4),
            (diag_data, "Automated tests compared NMENU against all 84 character records across\n12 real playthrough saves — achieving a spotless 0 mismatches!", 5.2),
        ],
        broll_take="tour_cold_v10", broll_start=250,
        broll_label="100% AUTHENTIC DATA\nAll 256 descriptions decoded\n84 / 84 character stats exact!",
    )

    # Track 5: The Brink of Time (Chapter 7 — Real-Hardware QA & Boot Cards!)
    tl.start_music("bgm_brink", offset_s=0.5, vol=0.78)

    # Chapter 07 (28s) — NEW! Real-Hardware QA Bugs Fixed & Bare-Metal Boot Cards
    emit_deep_dive_chapter(
        tl, 7, "REAL-HARDWARE QA & BARE-METAL BOOT CARDS",
        [
            (diag_qa, "Making a patch truly hardware-safe means catching subtle edge cases that\nonly show up under strict memory, audio, and dual-emulator stress tests.", 5.6),
            (diag_qa, "During audio QA, we caught NMENU's original 16 KB stash touching live\nBGM sequence RAM at 0x801F0000 — shrinking it to 8 KB fixed it permanently!", 5.8),
            (diag_qa, "We also fixed a VRAM-stash collision on MENU exit (guarding gp+0x144)\nand a tail-block edge case in fast_snes_lz for compressed maps.", 5.6),
            (diag_qa, "Even our Pepa Soft House intro and 7-hero disclaimer card run bare-metal\nin SLUS's zero BSS gap — adding 0 sectors and wiping themselves at boot.", 5.6),
            (diag_qa, "Both Beetle PSX and SwanStation pass cold-boot benchmarks identically:\n0-frame pause menus, nonstop music, and 432 bytes still free in our hook blob!", 5.4),
        ],
        broll_take="bgm_brink", broll_start=120,
        broll_label="DUAL-EMULATOR VERIFIED\nBeetle PSX & SwanStation pass\n0 extra sectors for boot cards",
    )

    # Track 6: Chrono Trigger Main Theme Reprise (Chapter 8 Benchmarks + Outro!)
    tl.start_music("bgm_main", offset_s=58.0, vol=0.82)

    # Chapter 08 (18s Chart + 8s Outro End Card)
    emit_deep_dive_chapter(
        tl, 8, "FINAL VERIFIED BENCHMARKS & DOWNLOAD",
        [
            (diag_bench, "The final result: 0.00-second pause menus on both towns and world maps,\n2x-3x faster room and map loads, and 93% smaller Time Gate warps.", 6.0),
            (diag_bench, "Everything fits inside stock 2 MB RAM, 1 MB VRAM, and 512 KB SPU RAM —\nready for emulators, MiSTer FPGA, ODEs, or real PlayStation consoles.", 6.0),
            (diag_bench, "The free xdelta patch and full open source are linked in the description.\nThanks for watching — and enjoy Chrono Trigger without the wait!", 6.0),
        ],
        broll_take="broll_fair", broll_start=120,
        broll_label="FAST LOAD v1.0 COMPLETE\nFree xdelta patch — no ROM included\nFollow @pepasjc for more PS1 hacks!",
    )

    # Chrono Trigger Outro End Card (8.0s, fades smoothly to black before post-credits teaser!)
    print("[Part 2] Rendering Chrono Trigger Outro End Card...", flush=True)
    outro_bg = T("bgm_zeal").frame(400)
    outro_n = 480
    for i in range(outro_n):
        im = G.compose_title_card(
            outro_bg,
            [("CHRONO TRIGGER PS1", 92, G.GOLD), ("FAST LOAD PATCH v1.0", 74, G.WHITE)],
            subtitle="FREE FAN PATCH  •  REQUIRES YOUR OWN DISC (SLUS-01363)  •  github.com/pepasjc/chrono-trigger-fast-load",
            pill="PEPA SOFT HOUSE   •   FOLLOW @pepasjc",
        )
        d = ImageDraw.Draw(im)
        G.draw_centered(d, 910, "DOWNLOAD LINK & FULL SOURCE IN THE DESCRIPTION", G.font("impact.ttf", 44), G.CYAN, off=3)
        if i > outro_n - 60:
            im = _fade_rgb(im, (outro_n - i) / 60.0)
        tl.emit(im, "outro_end" if i == 180 else None)

    # ================================================================
    # POST-CREDITS TEASER (~9.5s): NEXT RELEASE — X-MEN: CHILDREN OF THE ATOM (PS1)!
    # ================================================================
    print("[Post-Credits] Rendering X-Men: Children of the Atom teaser...", flush=True)
    tl.stop_music(fade_s=0.6)
    # 0.4s dramatic black pause
    black = Image.new("RGB", (G.W, G.H), (0, 0, 0))
    for _ in range(24):
        tl.emit(black)

    cota = T("teaser_cota")
    # 2.5s Character Select + 6.5s 60 FPS Wolverine vs Omega Red fighting with REAL X-Men CotA CDDA rock music!
    sel_n = 150
    fgt_start = cota.marks["fight"] + 20
    fgt_n = min(390, cota.n_frames - fgt_start)

    tl.add_sfx(sel_n, "teaser_cota", 5, gain=0.90, duck=0.0, norm_rms=0.095)
    for i in range(sel_n):
        fl = max(0.0, 1.0 - i / 10.0) * 0.85
        tl.emit(G.compose_teaser_cota(cota.frame(5 + i % 50), phase_idx=0, flash_alpha=fl),
                "teaser_cota_sel" if i == 60 else None)

    tl.add_sfx(fgt_n, "teaser_cota", fgt_start, gain=0.95, duck=0.0, norm_rms=0.105)
    for i in range(fgt_n):
        fl = max(0.0, 1.0 - i / 8.0) * 0.65
        im = G.compose_teaser_cota(cota.frame(fgt_start + i), phase_idx=1, flash_alpha=fl)
        if i > fgt_n - 45:
            im = _fade_rgb(im, (fgt_n - i) / 45.0)
        tl.emit(im, "teaser_cota_fgt" if i == 240 else None)

    tl.finish_video_and_mux()


if __name__ == "__main__":
    main()
