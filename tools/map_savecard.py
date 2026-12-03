"""Memory cards with one in-game save per map, for checking maps by hand on hardware.

    uv run python tools/map_savecard.py --maps 0xc5,0x139 --out work/mapcheck_1.mcd
    uv run python tools/map_savecard.py --from-sweep mister_2mb --out work/mapcheck.mcd

From the 600 A.D. Cathedral card (work/mister_v03.mcd, block 1 kept) each map gets a save in
the next free block (blocks 2..15, 14 per card; more maps -> mapcheck_2.mcd, ...). The save is
made through the game's own MENU.BIN save screen with the current-map word (0x8002E100) and the
save-point flag (0x800101CF bit 7) held every frame, so loading the block enters that map at
its default entrance and runs its entry script (a boss room starts its fight). Every character
is maxed first (level 99, HP 999, MP 99, stats at the caps, all techs) so the story fights the
saves land in are won; --verify also checks the levels after loading.

--from-sweep TAG: the maps tools/map_sweep.py failed in shots/sweep_TAG/ whose failure is not
only a dialog-box hit (those were all ordinary story text boxes / battle menus).
--verify: boot each card and load every block, checking the map id (slow).
"""
import argparse
import json
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

MAP = 0x8002E100
SAVE_FLAG = 0x800101CF
PER_CARD = 14


def used_blocks(card):
    """Directory frames 1..15 whose state is 0x51 (first block of a file)."""
    return sum(1 for i in range(1, 16) if card[i * 128] == 0x51)


def sweep_failures(tag, baseline="emu"):
    run = json.load(open(os.path.join(str(paths.SHOTS), "sweep_" + tag, "results.json")))
    base = json.load(open(os.path.join(str(paths.SHOTS), "sweep_" + baseline, "results.json")))
    out = []
    for k, r in sorted(run.items()):
        b = base.get(k, {})
        bad = r.get("fail") or (b.get("reached") and not r.get("reached")) \
            or (r.get("corrupt") and not b.get("corrupt") and "stripe_blocks=0 " not in r.get("stripes", "") + " ")
        if bad:
            out.append(int(k, 16))
    return out


CHAR = 0x80020600            # 7 records of 0x50 (layout as nmenu/nmenu.c calc_stats)



def max_party(g):
    """Every character level 99, HP 999 / MP 99, stats at the caps, all techs (map_sweep's
    max_party_writes): the check saves sit deep in the story, where an early-game party dies."""
    import map_sweep
    for a, d in map_sweep.max_party_writes():
        g.poke(a, d)


class Saver:
    def __init__(self, strong=True):
        self.strong = strong
        import map_sweep as ms
        self.t = ms.EmuTarget()
        self.g = self.t.g

    def _step(self, n, target, hold=()):
        g = self.g
        for _ in range(n):
            g.poke(SAVE_FLAG, bytes([g.u8(SAVE_FLAG) | 0x80]))
            g.poke(MAP, struct.pack("<H", target))
            g.step(1, hold=hold)

    def _press(self, b, target, after=30):
        self._step(4, target, (b,))
        self._step(after, target)

    def free_selected(self):
        """The highlighted list row reads "Free Block": bright orange text (unselected free
        rows are dim orange, used rows white/grey)."""
        a = np.asarray(self.g.emu.image().convert("RGB"), dtype=np.int16)[40:130, 40:240]
        m = (a[..., 0] > 200) & (a[..., 1] > 120) & (a[..., 1] < 220) & (a[..., 2] < 90)
        return int(m.sum()) > 60

    def save(self, target, block, card_in):
        """Cathedral -> pause menu -> SELECT (MENU.BIN) -> Save -> slot 1 -> block."""
        g = self.g
        g.restore(self.t.cath_st)
        g.emu.load_card(card_in)
        g.step(30)
        if self.strong:
            max_party(g)
        p = lambda b, a=30: self._press(b, target, a)  # noqa: E731
        p("triangle")
        p("select", 400)
        for _ in range(5):
            p("right", 20)
        p("cross", 300)                     # SAVE DATA: memory card slot 1 / 2
        p("cross", 300)                     # slot 1: block list
        for _ in range(16):                 # down to the first free block (presses get lost
            if self.free_selected():        # while the list scrolls: look, don't count)
                break
            p("down", 60)
        else:
            raise RuntimeError("no free block selected for map %03x" % target)
        p("cross", 200)                    # "OK to save here?" (cursor on No)
        p("up", 40)
        p("cross", 400)
        self._step(200, target)


def verify(card, blocks, check_levels=True):
    from emu import Game
    from regress import PATCHED_CUE, _boot_to_title
    g = Game(PATCHED_CUE, card=card)
    _boot_to_title(g)
    title = g.state()
    bad = []
    for blk, m in blocks:
        g.restore(title)
        g.press("cross", 4, 300)            # Load Game: block list
        for _ in range(blk - 1):
            g.press("down", 4, 40)
        g.press("cross", 4, 120)            # "OK to proceed?" (cursor on Yes)
        g.press("cross", 4, 60)
        got = None
        for _ in range(8):
            g.step(150)
            got = g.u16(MAP)
            if got == m:
                break
        lv = [g.u8(CHAR + cid * 0x50 + 0x12) for cid in range(7)]
        strong = all(v == 99 for v in lv)
        print("  block %2d -> map %03x %s levels %s" % (blk, got, "ok" if got == m else "WANT %03x" % m,
                                                       lv), flush=True)
        if got != m or (check_levels and not strong):
            bad.append(blk)
    return bad


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--check":        # child: load each block of one card
        blocks = [(int(b), int(m, 16)) for b, m in (kv.split(":") for kv in sys.argv[3].split(","))]
        print(os.path.basename(sys.argv[2]), flush=True)
        os._exit(1 if verify(sys.argv[2], blocks) else 0)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--maps", help="map ids, e.g. 0xc5,0x139-0x13d")
    ap.add_argument("--from-sweep", help="sweep tag, e.g. mister_2mb")
    ap.add_argument("--first", default=None, help="maps to put first (comma list)")
    ap.add_argument("--out", default=os.path.join(str(paths.WORK), "mapcheck.mcd"))
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()
    import map_sweep as ms
    maps = ms.parse_maps(a.maps) if a.maps else sweep_failures(a.from_sweep)
    if a.first:
        first = ms.parse_maps(a.first)
        maps = first + [m for m in maps if m not in first]
    chunks = [maps[i:i + PER_CARD] for i in range(0, len(maps), PER_CARD)]
    s = Saver()
    stem, ext = os.path.splitext(a.out)
    index = {}
    fails = 0
    for n, chunk in enumerate(chunks, 1):
        out = a.out if len(chunks) == 1 else "%s_%d%s" % (stem, n, ext)
        card = str(paths.CARD_CATH)
        blocks = []
        for i, m in enumerate(chunk):
            blk = i + 2
            s.save(m, blk, card)
            s.g.emu.save_card(out)
            used = used_blocks(open(out, "rb").read())
            if used != blk:                                 # a save landed on an existing block
                sys.exit("map %03x: card has %d used blocks after saving block %d" % (m, used, blk))
            card = out
            blocks.append((blk, m))
            print("%s block %2d = map %03x" % (os.path.basename(out), blk, m), flush=True)
        index[os.path.basename(out)] = {str(b): "%03x" % m for b, m in blocks}
    json.dump(index, open(os.path.splitext(a.out)[0] + "_index.json", "w"), indent=1)
    if a.verify:                                    # one emulator per process: check in children
        import subprocess
        for name, blocks in index.items():
            spec = ",".join("%s:%s" % kv for kv in blocks.items())
            rc = subprocess.call([sys.executable, os.path.abspath(__file__), "--check",
                                  os.path.join(os.path.dirname(a.out), name), spec])
            fails += rc != 0
    print("SUMMARY: %d maps on %d cards, %d verify failures" % (len(maps), len(chunks), fails), flush=True)
    os._exit(1 if fails else 0)


if __name__ == "__main__":
    main()
