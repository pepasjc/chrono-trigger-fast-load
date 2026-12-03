"""Visit every map (towns, dungeons, world maps) and check each one loads cleanly.

    uv run python tools/map_sweep.py emu    [--maps 0-503] [--tag NAME]          # Beetle PSX baseline
    uv run python tools/map_sweep.py mister [--maps 0-503] [--tag NAME] [--ram8] [--life 43200]
    uv run python tools/map_sweep.py report --tag MISTER_TAG [--baseline EMU_TAG]

Warp: from the 600 A.D. Cathedral save (memory card slot 13 / work/mister_v03.mcd) the field
exit request is written (WRAM 0x8002E112..117: map, x, y, 0, 0x80) - the same request a door
makes - and the game loads that map. Maps are visited in a chain; a map that does not load
(story-gated, a scene that takes control away) is retried from the Cathedral, and on the MiSTer
a stuck game is reloaded from the CHD before going on.

Per map: reached (map id), alive (VSync counter 0x8005B6A4 advancing), RES_PACK intact,
screenshot + corruption detectors (vertical stripes, dialog border speckles), and the resident
pause menu opened and closed (screenshot). Results: shots/sweep_<tag>/results.json (+ PNGs);
`report` makes report.png with failures first and, with --baseline, flags maps the emulator
reached but the MiSTer did not.

The MiSTer run uses the PSX_Debug core (pepa.hw.mister) for live RAM peek/poke; the CHD must
already be on the MiSTer (pepa.hw.mister.push). MISTER_HOST from pepa config / local_paths.json.
"""
import argparse
import json
import os
import struct
import sys
import time

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

MAP = 0x8002E100
REQ = 0x8002E110            # word 0x110..0x113 (map at +2), word 0x114..0x117 (x, y, 0, 0x80)
VCOUNT = 0x8005B6A4
RES_PACK = 0x801FAB00
RES_MAGIC = 0x52455333
NMENU = 0x801E4000
NMENU_MAGIC = 0x4E4D454E
CATH, CATH_X, CATH_Y = 0x081, 0x08, 0x1C
JP_HOME = 0x10F             # Japan (SLPS-02430): New Game -> Crono's bedroom is the home map
JP_VCOUNT = 0x8005D8A8      # Japan executable's VSync counter
JP_CHD = ("/media/usb0/games/PSX/Chrono Trigger (Japan) [Fast Load v1.0]/"
          "Chrono Trigger (Japan) [Fast Load v1.0].chd")
ALL_MAPS = list(range(0x000, 0x1F8))
DEFAULT_CHD = ("/media/usb0/games/PSX/Chrono Trigger (USA) [Fast Load v1.0]/"
               "Chrono Trigger (USA) [Fast Load v1.0].chd")


def parse_maps(spec):
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        lo = int(a, 0)
        hi = int(b, 0) if b else lo
        out += list(range(lo, hi + 1))
    return out


def lit(img):
    return float(np.asarray(img.convert("L"), dtype=np.uint8).mean())


# --------------------------------------------------------------------------- targets

CHAR = 0x80020600            # 7 records of 0x50 (layout as nmenu/nmenu.c calc_stats)
TECH_LV, DUAL_BITS, TRIPLE_BITS = 0x80020830, 0x8002083E, 0x8002084D


def max_party_writes():
    """(address, bytes) that max every character: level 99, HP 999 / MP 99, base and equipped
    stats at the caps, all techs. Story fights the warps land in are then won instead of
    ending the run in a game over."""
    w = []
    for cid in range(7):
        c = CHAR + cid * 0x50
        w.append((c + 0x03, struct.pack("<HHHH", 999, 999, 99, 99)))       # HP, base max HP, MP, max MP
        w.append((c + 0x0B, bytes([99, 99, 16, 99, 99, 99, 99, 99])))      # pwr stam spd mag hit ev mdef, lv
        w.append((c + 0x36, bytes([99, 99, 16, 99, 99, 99, 99, 255, 255])))  # equipped stats, atk, def
        w.append((c + 0x3F, struct.pack("<H", 999)))                      # max HP with equipment
    w += [(TECH_LV, bytes([8] * 7)), (DUAL_BITS, bytes([0xE0] * 15)), (TRIPLE_BITS, bytes([0x80] * 15))]
    return w


def max_party(t):
    for a, d in max_party_writes():
        t.write(a, d)


class EmuTarget:
    """Beetle PSX (2 MB) through tools/emu.py; orig=True runs the unpatched disc (the truth
    table: what each map looks like without the patch)."""
    fps = 60

    def __init__(self, orig=False, jp=False):
        from emu import Game
        from regress import _boot_to_title, _boot_load_cathedral, PATCHED_CUE, ORIG_CUE, CARD_CATH
        self.orig, self.jp = orig, jp
        if jp:                                            # Japan: New Game -> Crono's bedroom
            import test_jp
            self.vcount, self.back = JP_VCOUNT, "cross"
            self.g = Game(str(paths.IMAGE_JP if orig else paths.OUT_JP))
            if orig:
                self._boot_jp_orig()
            else:
                test_jp._boot_to_bedroom(self.g)
            self.g.step(600)                              # requests are ignored until the field runs
            self.home = self.g.u16(MAP)
            if self.home != JP_HOME:
                raise RuntimeError("Japan boot did not reach Crono's bedroom (map %03x)" % self.home)
        else:
            self.g = Game(ORIG_CUE if orig else PATCHED_CUE, card=CARD_CATH)
            _boot_to_title(self.g)
            if orig:
                self._boot_orig()
            else:
                _boot_load_cathedral(self.g)
        max_party(self)
        self.g.step(2)
        self.cath_st = self.g.state()

    def write(self, a, d): self.g.poke(a, d)

    def _until(self, m, frames):
        for _ in range(frames // 10):
            if self.g.u16(MAP) == m:
                return True
            self.g.step(10)
        return self.g.u16(MAP) == m

    def _boot_jp_orig(self):
        """Stock Japan disc: Start skips the intro movie (at the title it only shows "no save
        data"), Up then moves to New Game; battle mode and name entry come up late, so Circle /
        Start alternate until the 1000 A.D. flyover (map 0x1F0) starts."""
        g = self.g
        g.step(3000)
        for _ in range(12):
            g.press("start", 6, 60)
        g.step(150)
        g.press("up", 10, 90)
        g.press("circle", 6, 520)                                  # New Game
        seen = False
        for i in range(200):
            g.step(30)
            mp = g.u16(MAP)
            if mp == 0x1F0:
                seen = True
            elif not seen:
                g.press("circle" if i % 2 else "start", 8, 60)
            elif mp != 0x1F0 and g.u32(0x800A1F50) == 4:
                break

    def _boot_orig(self):
        """The Cathedral route with stock load times: same presses, waits polled."""
        g = self.g
        for _ in range(6):                                # title -> Load -> block 1 -> Yes
            g.press("cross", 4, 200)
            if self._until(0x1F1, 400):
                break
        if not self._until(0x1F1, 3000):
            raise RuntimeError("unpatched boot did not reach the 600 A.D. world map")
        g.step(300)                                       # the "600 A.D." banner, then control
        for _ in range(4):
            g.press("up", 12, 4)
            g.press("cross", 4, 20)
            if self._until(CATH, 600):
                break
        if not self._until(CATH, 900):
            raise RuntimeError("unpatched boot did not enter the Cathedral")
        g.step(600)                                       # stock fade-in: requests are ignored until the field runs

    def u16(self, a): return self.g.u16(a)
    def u32(self, a): return self.g.u32(a)

    def request(self, m, x, y):
        self.g.poke(REQ + 2, struct.pack("<HBBBB", m, x, y, 0, 0x80))

    def wait(self, frames): self.g.step(frames)
    def press(self, btn, hold=4, after=20): self.g.press(btn, hold, after)
    def image(self): return self.g.emu.image().convert("RGB")
    def recover(self): self.g.restore(self.cath_st); self.g.step(30)


class MisterTarget:
    """Real MiSTer FPGA, PSX_Debug core: RAM via the debug bridge, pads and screenshots via ssh."""
    fps = 60

    def __init__(self, session, chd, ram8, jp=False):
        from pepa.hw.mister.debug import PsxDebug
        self.m, self.chd, self.ram8, self.jp = session, chd, ram8, jp
        if jp:
            self.home, self.vcount, self.back = JP_HOME, JP_VCOUNT, "cross"
        self.dbg = PsxDebug(session)
        self.tmp = os.path.join(str(paths.WORK), "_sweep_shot.png")
        self.boot()

    def boot_jp(self):
        """Japan: New Game -> Crono's bedroom. Start skips the cards and intro (at the title it
        only shows "no save data"), Up moves to New Game, then Circle / Start alternate through
        battle mode and name entry until the 1000 A.D. flyover (0x1F0); RAM-checked."""
        m = self.m
        time.sleep(20.0)
        for _ in range(14):
            m.pad("1:start:100 wait:1000")
        time.sleep(2.5)
        m.pad("1:up:170 wait:1500 1:circle:100 wait:9000")      # New Game
        seen = False
        for i in range(90):
            mp = self.u16(MAP)
            if os.environ.get("SWEEP_DEBUG"):
                print("  boot_jp %d map %03x" % (i, mp), flush=True)
            if mp == 0x1F0:
                seen = True
            elif seen and mp == JP_HOME:
                break
            if not seen:
                m.pad("1:%s:130 wait:1000" % ("circle" if i % 2 else "start"))
            else:
                time.sleep(1.0)
        time.sleep(10.0)
        if self.u16(MAP) != JP_HOME:
            self.image().save(os.path.join(str(paths.WORK), "_jp_boot_fail.png"))
            raise RuntimeError("MiSTer Japan boot did not reach Crono's bedroom (map %03x)" % self.u16(MAP))
        max_party(self)

    def boot(self):
        m = self.m
        m.load(self.chd, wait=6.0, core="psx_dbg", ram8=self.ram8)
        if self.jp:
            return self.boot_jp()
        time.sleep(40.0)
        for _ in range(12):
            m.pad("1:start:100 wait:700")
        time.sleep(1.0)
        m.pad("1:cross:100 wait:5500")                    # Load Game -> memory card list
        for _ in range(13):
            m.pad("1:down:90 wait:220")                   # slot 13: 600 A.D. Cathedral
        m.pad("1:cross:100 wait:900 1:cross:100 wait:10000")
        m.pad("1:up:220 wait:150 1:cross:100 wait:5500")  # into the Cathedral
        if self.u16(MAP) != CATH:
            raise RuntimeError("MiSTer boot did not reach the Cathedral (map %03x)" % self.u16(MAP))
        max_party(self)

    def write(self, a, d):
        """Byte write through the 32-bit debug bridge: read-modify-write the covering words."""
        lo, hi = a & ~3, (a + len(d) + 3) & ~3
        buf = bytearray(b"".join(struct.pack("<I", self.dbg.peek(w)) for w in range(lo, hi, 4)))
        buf[a - lo:a - lo + len(d)] = d
        self.dbg.poke([(lo + i, struct.unpack_from("<I", buf, i)[0]) for i in range(0, len(buf), 4)])

    def u32(self, a): return self.dbg.peek(a & ~3)

    def u16(self, a):
        w = self.u32(a)
        return (w >> (8 * (a & 2))) & 0xFFFF

    def request(self, m, x, y):
        lo = self.u32(REQ)
        self.dbg.poke([(REQ, (lo & 0xFFFF) | (m << 16)),
                       (REQ + 4, x | (y << 8) | (0x80 << 24))])

    def wait(self, frames): time.sleep(frames / self.fps)

    def press(self, btn, hold=4, after=20):
        self.m.pad("1:%s:%d wait:%d" % (btn, hold * 1000 // 60, after * 1000 // 60))

    def image(self):
        self.m.shot(self.tmp)
        return Image.open(self.tmp).convert("RGB")

    def recover(self):
        self.m.menu()
        self.boot()


# --------------------------------------------------------------------------- sweep

def visit(t, m, x=CATH_X, y=CATH_Y, timeout=480):
    """Request map m; True once the map id is m and the screen is lit again."""
    t.request(m, x, y)
    step = 30
    for _ in range(timeout // step):
        t.wait(step)
        if t.u16(MAP) == m and lit(t.image()) > 6:
            return True
    return False


def check_map(t, m, out, mt):
    r = {"map": m, "reached": False}
    orig = getattr(t, "orig", False)
    tmo = 1500 if orig else int(os.environ.get("SWEEP_TIMEOUT", "480"))  # stock CD loads are slower
    reached = visit(t, m, timeout=tmo)
    home = getattr(t, "home", CATH)
    if not reached and t.u16(MAP) != home:
        visit(t, home, timeout=tmo)                       # retry from the home map
        reached = visit(t, m, timeout=tmo)
    r["reached"] = reached
    vc = getattr(t, "vcount", VCOUNT)
    v0 = t.u32(vc)
    t.wait(60)
    v1 = t.u32(vc)
    r["alive"] = v1 != v0
    r["map_now"] = t.u16(MAP)
    r["res_pack"] = t.u32(RES_PACK) == RES_MAGIC
    img = t.image()
    shot = os.path.join(out, "%03x.png" % m)
    img.save(shot)
    r["shot"] = os.path.basename(shot)
    r["lit"] = round(lit(img), 1)
    ok_s, _, msg_s = mt.check_vertical_stripes(shot)
    ok_d, _, msg_d = mt.check_dialog_border(shot)
    r["stripes"], r["dialog"] = msg_s, msg_d
    r["corrupt"] = not (ok_s and ok_d)
    if orig:                                              # no RES_PACK / NMENU in the stock game
        r["res_pack"] = None
        r["fail"] = not r["alive"]
        return r
    if reached and r["alive"]:
        t.press("triangle", 4, 50)                        # resident pause menu
        menu = t.image()
        menu.save(os.path.join(out, "%03x_menu.png" % m))
        a, b = np.asarray(menu, dtype=np.int16), np.asarray(img, dtype=np.int16)
        r["menu_changed"] = a.shape != b.shape or float(np.abs(a - b).mean()) > 12
        t.press(getattr(t, "back", "circle"), 4, 60)
        r["nmenu_ok"] = t.u32(NMENU) == NMENU_MAGIC
        after = t.image()
        after.save(os.path.join(out, "%03x_after.png" % m))
        ok_a, _, msg_a = mt.check_vertical_stripes(os.path.join(out, "%03x_after.png" % m))
        r["after_menu"] = msg_a
        r["corrupt"] = r["corrupt"] or not ok_a
    # corruption detectors misfire on some legit screens (name entry, clipped boxes): they
    # count only against an emulator baseline of the same map (report --baseline)
    # nmenu_ok is information: maps that use 0x801E4000 overwrite NMENU, which reloads itself
    # on the next open (nmenu_ensure)
    r["fail"] = (not r["alive"]) or (not r["res_pack"])
    return r


def sweep(t, maps, out, log=print):
    import mister_test as mt
    os.makedirs(out, exist_ok=True)
    res_path = os.path.join(out, "results.json")
    results = json.load(open(res_path)) if os.path.exists(res_path) else {}
    for m in maps:
        if "%03x" % m in results:
            continue                                      # resume after an interruption
        t0 = time.time()
        try:
            r = check_map(t, m, out, mt)
        except Exception as e:                            # noqa: BLE001  keep the night going
            r = {"map": m, "fail": True, "error": repr(e)}
        r["secs"] = round(time.time() - t0, 1)
        results["%03x" % m] = r
        json.dump(results, open(res_path, "w"), indent=1)
        log("%03x %s reached=%s alive=%s corrupt=%s %s %ss" % (
            m, "FAIL" if r.get("fail") else "ok  ", r.get("reached"), r.get("alive"), r.get("corrupt"),
            r.get("error", ""), r["secs"]))
        sys.stdout.flush()
        if r.get("fail") or not r.get("reached"):
            try:
                tmo = 1500 if getattr(t, "orig", False) else 480
                if not r.get("alive", True) or "error" in r or not visit(t, getattr(t, "home", CATH), timeout=tmo):
                    t.recover()
            except Exception as e:                        # noqa: BLE001
                log("recover failed: %r" % (e,))
                sys.stdout.flush()
                t.recover()
    return results


def report(tag, baseline=None):
    out = os.path.join(str(paths.SHOTS), "sweep_" + tag)
    res = json.load(open(os.path.join(out, "results.json")))
    base = None
    if baseline:
        base = json.load(open(os.path.join(str(paths.SHOTS), "sweep_" + baseline, "results.json")))
    rows = []
    for k, r in sorted(res.items()):
        why = []
        if r.get("error"):
            why.append("error")
        if r.get("alive") is False:
            why.append("hang")
        if r.get("res_pack") is False:
            why.append("RES_PACK")
        b = base.get(k) if base else None
        if r.get("corrupt") and not (b and b.get("corrupt")):
            why.append("corruption")
        if not r.get("reached"):
            why.append("not reached" + (" (emulator reached it)" if b and b.get("reached") else ""))
        rows.append((k, why, r))
    bad = [x for x in rows if any(w != "not reached" for w in x[1])]
    n_fail = len(bad)
    print("%s: %d maps, %d reached, %d failed" % (tag, len(rows), sum(1 for _, _, r in rows if r.get("reached")), n_fail))
    for k, why, r in bad:
        print("  %s %s %s %s" % (k, ", ".join(why), r.get("stripes", ""), r.get("dialog", "")))
    # contact sheet: problems first, then every reached map
    order = bad + [x for x in rows if x not in bad and x[2].get("reached")]
    tiles = []
    for k, why, r in order:
        p = os.path.join(out, r.get("shot", ""))
        if r.get("shot") and os.path.exists(p):
            im = Image.open(p).convert("RGB").resize((160, 120))
            tiles.append((k + (" " + ",".join(why) if why else ""), im))
    if tiles:
        from PIL import ImageDraw
        cols = 10
        sheet = Image.new("RGB", (cols * 160, ((len(tiles) + cols - 1) // cols) * 132), (20, 20, 20))
        d = ImageDraw.Draw(sheet)
        for i, (label, im) in enumerate(tiles):
            x, y = (i % cols) * 160, (i // cols) * 132
            sheet.paste(im, (x, y + 12))
            d.text((x + 2, y), label[:26], fill=(255, 80, 80) if " " in label else (200, 200, 200))
        sheet.save(os.path.join(out, "report.png"))
        print("report:", os.path.join(out, "report.png"))
    return n_fail


CMP_SIZE = (64, 56)


def thumb(path):
    """Grey 64x56 thumbnail: MiSTer shots (281 wide, scaled) and emulator shots (256) line up,
    and sprite jitter / small animation differences mostly average out."""
    im = Image.open(path).convert("L").resize(CMP_SIZE, Image.BILINEAR)
    return np.asarray(im, dtype=np.float32)


def shot_diff(a, b):
    """Mean absolute grey difference of two shots' thumbnails, 0..255."""
    return float(np.abs(thumb(a) - thumb(b)).mean())


def compare(ref, tags, threshold=12.0):
    """Each map the reference (unpatched) run reached: per tag, reached too and screenshot
    difference. Returns {map: {tag: (status, diff)}}; writes compare_<tags>.png (worst first:
    ref | tag1 | tag2 ...) to the reference folder."""
    base = os.path.join(str(paths.SHOTS), "sweep_" + ref)
    rref = json.load(open(os.path.join(base, "results.json")))
    runs = {t: json.load(open(os.path.join(str(paths.SHOTS), "sweep_" + t, "results.json"))) for t in tags}
    table, worst = {}, []
    for k, r0 in sorted(rref.items()):
        if not r0.get("reached"):
            continue
        row, score = {}, 0.0
        for t in tags:
            r = runs[t].get(k)
            if r is None:
                continue
            if not r.get("reached"):
                row[t] = ("not reached", None)
                score = max(score, 255.0)
                continue
            d = shot_diff(os.path.join(base, r0["shot"]), os.path.join(str(paths.SHOTS), "sweep_" + t, r["shot"]))
            row[t] = ("differs" if d > threshold else "same", round(d, 1))
            score = max(score, d)
        table[k] = row
        worst.append((score, k))
    worst.sort(reverse=True)
    flagged = [k for s, k in worst if s > threshold]
    print("%s vs %s: %d maps the unpatched game reached, %d differ (diff > %.0f) or not reached"
          % (ref, ",".join(tags), len(table), len(flagged), threshold))
    for t in tags:
        n_nr = sum(1 for row in table.values() if row.get(t, ("",))[0] == "not reached")
        n_df = sum(1 for row in table.values() if row.get(t, ("",))[0] == "differs")
        print("  %-12s not reached %3d  differs %3d" % (t, n_nr, n_df))
    for k in flagged:
        print("  %s %s" % (k, "  ".join("%s=%s%s" % (t, v[0], "" if v[1] is None else " %.1f" % v[1])
                                        for t, v in table[k].items())))
    if flagged:
        from PIL import ImageDraw
        cols = 1 + len(tags)
        tw, th = 256, 224
        sheet = Image.new("RGB", (cols * (tw + 4), len(flagged) * (th + 14)), (20, 20, 20))
        d = ImageDraw.Draw(sheet)
        for i, k in enumerate(flagged):
            y = i * (th + 14)
            for j, t in enumerate([ref] + list(tags)):
                r = (rref if t == ref else runs[t]).get(k, {})
                p = os.path.join(str(paths.SHOTS), "sweep_" + t, r.get("shot", "-"))
                if r.get("shot") and os.path.exists(p):
                    sheet.paste(Image.open(p).convert("RGB").resize((tw, th)), (j * (tw + 4), y + 14))
                v = table[k].get(t)
                label = "%s %s" % (k, t) + ("" if not v else " %s %s" % (v[0], "" if v[1] is None else v[1]))
                d.text((j * (tw + 4) + 2, y + 1), label, fill=(255, 220, 80))
        p = os.path.join(base, "compare_%s.png" % "_".join(tags))
        sheet.save(p)
        print("sheet:", p)
    return table


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("emu", "orig", "mister", "report", "compare"))
    ap.add_argument("--ref", default="orig", help="compare: reference tag (unpatched run)")
    ap.add_argument("--tags", default="emu,mister_2mb,mister_8mb", help="compare: runs to check")
    ap.add_argument("--threshold", type=float, default=12.0)
    ap.add_argument("--maps", default="0x000-0x1f7")
    ap.add_argument("--tag", default=None)
    ap.add_argument("--baseline", default=None)
    ap.add_argument("--ram8", action="store_true", help="MiSTer: 8 MB RAM (status[85])")
    ap.add_argument("--chd", default=None, help="MiSTer CHD (default: the US or Japan v1.0 entry)")
    ap.add_argument("--jp", action="store_true", help="Japan (SLPS-02430): New Game -> bedroom route")
    ap.add_argument("--host", default=None, help="MiSTer user@addr (default: MISTER_HOST)")
    ap.add_argument("--life", type=int, default=43200, help="MiSTer watchdog seconds (default 12 h)")
    a = ap.parse_args()
    if a.mode == "report":
        sys.exit(1 if report(a.tag, a.baseline) else 0)
    if a.mode == "compare":
        compare(a.ref, [t for t in a.tags.split(",") if t], a.threshold)
        sys.exit(0)
    tag = a.tag or (a.mode if a.mode in ("emu", "orig") else "mister_8mb" if a.ram8 else "mister_2mb")
    out = os.path.join(str(paths.SHOTS), "sweep_" + tag)
    maps = parse_maps(a.maps)
    if a.mode in ("emu", "orig"):
        res = sweep(EmuTarget(orig=a.mode == "orig", jp=a.jp), maps, out)
        sys.stdout.flush()
        os._exit(0 if not any(r.get("fail") for r in res.values()) else 1)
    from pepa.hw.mister.session import Session
    chd = a.chd or (JP_CHD if a.jp else DEFAULT_CHD)
    kw = {"host": a.host, "allowed": {a.host.split("@")[-1]}} if a.host else {}
    with Session(life=a.life, **kw) as s:
        res = sweep(MisterTarget(s, chd, a.ram8, jp=a.jp), maps, out)
    report(tag, a.baseline)
    sys.exit(0 if not any(r.get("fail") for r in res.values()) else 1)


if __name__ == "__main__":
    main()
