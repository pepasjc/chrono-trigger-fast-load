"""Battle sweep: every character in battle, every tech (single, dual, triple) and battle items.

    uv run python tools/battle_sweep.py [--parties all|cover] [--tag NAME]      Beetle PSX, 2 MB

From the 600 A.D. Cathedral save (work/mister_v03.mcd) the party is set before the Diablos
fight in room 0x82: chosen trio, every tech learned (single 8 each, all dual and triple bits),
full HP/MP and a bag of battle items. In battle the enemies are made tough (HP 30000) so the
fight lasts until each character has gone through its tech list (cursor index 0..TECHS-1:
single techs, then the dual/triple techs the party can do) and a few items; MP is refilled
every turn. Then the enemies' HP is set to 1 and the party attacks until the fight ends.

Per battle: started, every turn's menu came up (no hang), casts made (MP actually spent),
the fight ended and the field came back, RES_PACK intact, post-battle screenshot through the
corruption detectors, the resident menu opens and closes after the fight, screenshots of
every cast in shots/battle_<tag>/. Exit code 1 when any battle failed.

--parties cover: 7 trios, each character in each slot once; all: the 35 trios (every dual
and triple combination).
"""
import argparse
import itertools
import json
import os
import struct
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

W2 = 0x8001E000
PARTY = W2 + 0x2980
TECH_LV = W2 + 0x2830
DUAL_BITS = W2 + 0x283E
TRIPLE_BITS = W2 + 0x284D
CFG_FLAGS = W2 + 0x2990
INV_ID, INV_QTY = W2 + 0x2400, W2 + 0x2500
CHAR = W2 + 0x2600
BSTAT = 0x80023E30          # battle stat blocks, 0x80 each: +0 HP, +2 max HP, +4 MP
OVL = 0x800A0000            # overlay code area: KOK in the field, BTL in battle
RES_PACK, RES_MAGIC = 0x801FAB00, 0x52455333
VCOUNT = 0x8005B6A4
NAMES = ["Crono", "Marle", "Lucca", "Robo", "Frog", "Ayla", "Magus"]
TECHS = 12                  # tech cursor positions tried per character
ITEMS = [0xBD, 0xBE, 0xC0, 0xC1, 0xC3, 0xC5]    # Tonic, Mid Tonic, Ether, Mid Ether, Elixir, MegaElixir
NAME_ROWS = (171, 183, 195)


def cover_parties():
    return [tuple((s + k) % 7 for k in range(3)) for s in range(7)]


class Battle:
    def __init__(self, g, room_st, out):
        self.g, self.room_st, self.out = g, room_st, out

    def frame(self):
        return np.asarray(self.g.emu.image().convert("RGB"), dtype=np.int16)

    @staticmethod
    def menu_open(a):
        """The command menu (Att./Tech/Item) puts bright text on all three rows of the
        bottom-left box; the enemy-name box it replaces has one line."""
        if a.shape[0] < 205:
            return False
        lum = a.mean(axis=2)
        return any(all(int((lum[y:y + 8, x0:x0 + 34] > 170).sum()) > 12 for y in NAME_ROWS)
                   for x0 in range(0, 96, 8))                      # the box moves; names start at 104

    def active_slot(self, a):
        lum = a.mean(axis=2)
        return int(np.argmax([int((lum[y:y + 8, 104:144] > 200).sum()) for y in NAME_ROWS]))

    def prepare(self, party):
        g = self.g
        g.restore(self.room_st)
        g.step(2)
        g.poke(PARTY, bytes(party))
        g.poke(TECH_LV, bytes([8] * 7))
        g.poke(DUAL_BITS, bytes([0xE0] * 15))
        g.poke(TRIPLE_BITS, bytes([0x80] * 15))
        g.poke(CFG_FLAGS, bytes([g.u8(CFG_FLAGS) | 0x80]))       # WAIT battle mode
        for c in range(7):
            p = CHAR + c * 0x50
            g.poke(p + 0x03, g.ram(p + 0x3F, 2))                  # HP = max HP
            g.poke(p + 0x07, g.ram(p + 0x09, 2))                  # MP = max MP
        ids, qty = bytearray(256), bytearray(256)
        for k, i in enumerate(ITEMS):
            ids[k], qty[k] = i, 20
        g.poke(INV_ID, ids)
        g.poke(INV_QTY, qty)

    def start(self):
        g = self.g
        kok = g.ram(OVL, 64)
        for f in range(900):
            g.step(1, hold=("up",) if f < 40 else ("left",))
            if g.ram(OVL, 64) != kok:
                self.kok = kok
                g.step(140)
                return True
        return False

    def enemies(self):
        return [k for k in range(3, 11) if self.g.u16(BSTAT + 0x80 * k + 2) > 1]

    def set_enemy_hp(self, hp):
        for k in self.enemies():
            if hp > 1 or self.g.u16(BSTAT + 0x80 * k) > 1:          # never revive a dead enemy
                self.g.poke(BSTAT + 0x80 * k, struct.pack("<HH", hp, max(hp, 1)))

    def act(self, kind, k):
        g = self.g
        g.press("up", 3, 5)                                       # the battle remembers each
        g.press("up", 3, 5)                                       # character's last command
        if kind == "tech":
            g.press("down", 3, 6)
            g.press("cross", 3, 10)
            for _ in range(k):
                g.press("down", 3, 5)
            g.press("cross", 3, 10)
            g.press("cross", 3, 10)
            g.press("cross", 3, 10)
        elif kind == "item":
            g.press("down", 3, 6)
            g.press("down", 3, 6)
            g.press("cross", 3, 10)
            for _ in range(k):
                g.press("down", 3, 5)
            g.press("cross", 3, 10)
            g.press("cross", 3, 10)
        else:
            g.press("cross", 3, 10)
            g.press("cross", 3, 10)
        g.step(20)
        if self.menu_open(self.frame()):                          # nothing happened: back out
            for _ in range(3):
                g.press("circle", 3, 6)
            g.press("cross", 3, 10)
            g.press("cross", 3, 10)
            return False
        return True

    def run(self, party, tag):
        g = self.g
        r = {"party": [NAMES[c] for c in party], "started": False}
        self.prepare(party)
        if not self.start():
            r["error"] = "battle did not start"
            return r
        r["started"] = True
        self.set_enemy_hp(30000)
        # consecutive turns usually belong to different characters: each entry three times
        queue = [(kind, k) for kind, n in (("tech", TECHS), ("item", len(ITEMS)))
                 for k in range(n) for _ in range(3)]
        casts, spent, idle, shots = 0, 0, 0, 0
        t_end = 30000
        for f in range(0, t_end, 4):
            g.step(4)
            a = self.frame()
            if not self.menu_open(a):
                idle += 4
                if idle % 300 == 0:                                # a submenu left open: back out
                    if idle == 1200:
                        g.emu.image().save(os.path.join(self.out, "%s_stuck.png" % tag))
                    for _ in range(3):
                        g.press("circle", 3, 6)
                    if idle >= 900:
                        g.press("cross", 3, 10)
                if idle > 2400:
                    v0 = g.u32(VCOUNT)
                    g.step(10)
                    r["error"] = "no battle menu for 40 s" + ("" if g.u32(VCOUNT) != v0 else " (hang)")
                    break
                continue
            idle = 0
            for s in range(3):                                     # MP spent since last turn?
                if g.u16(BSTAT + 0x80 * s + 4) < 99:
                    spent += 1
                g.poke(BSTAT + 0x80 * s + 4, struct.pack("<H", 99))
                g.poke(BSTAT + 0x80 * s, g.ram(BSTAT + 0x80 * s + 2, 2))   # keep the party up
            if not queue:
                break
            kind, k = queue.pop(0)
            if self.act(kind, k):
                casts += 1
                if casts % 3 == 0:
                    g.step(40)
                    g.emu.image().save(os.path.join(self.out, "%s_%02d.png" % (tag, shots)))
                    shots += 1
        r["casts"], r["mp_spent_turns"] = casts, spent
        if "error" not in r:
            self.set_enemy_hp(1)
            ended = False
            for i in range(600):
                self.set_enemy_hp(1)
                a = self.frame()
                if self.menu_open(a):
                    self.act("attack", 0)
                else:
                    g.step(8)
                    if i % 40 == 39:
                        for _ in range(3):
                            g.press("circle", 3, 6)
                if g.ram(OVL, 64) == self.kok:
                    ended = True
                    break
            r["ended"] = ended
            if not ended:
                r["error"] = "battle did not end"
                g.emu.image().save(os.path.join(self.out, "%s_noend.png" % tag))
                r["enemy_hp"] = [(k, g.u16(BSTAT + 0x80 * k), g.u16(BSTAT + 0x80 * k + 2)) for k in range(11)]
        if r.get("ended"):
            g.step(160)
            import mister_test as mt
            post = os.path.join(self.out, "%s_post.png" % tag)
            g.emu.image().save(post)
            ok_s, _, msg_s = mt.check_vertical_stripes(post)
            ok_g, _, msg_g = mt.check_stale_grey_tiles(post)
            r["post"] = "%s; %s" % (msg_s, msg_g)
            r["post_ok"] = ok_s and ok_g
            g.press("triangle", 4, 50)
            g.emu.image().save(os.path.join(self.out, "%s_menu.png" % tag))
            g.press("circle", 4, 60)
            r["res_pack"] = g.u32(RES_PACK) == RES_MAGIC
        r["fail"] = bool(r.get("error")) or not r.get("post_ok", False) or not r.get("res_pack", False) \
            or r.get("casts", 0) < 10
        return r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--parties", default="cover", choices=("cover", "all"))
    ap.add_argument("--tag", default="emu")
    ap.add_argument("--only", default=None, help="one party, e.g. 0,2,4")
    a = ap.parse_args()
    from emu import Game
    from regress import _boot_to_title, _boot_load_cathedral, PATCHED_CUE, CARD_CATH
    out = os.path.join(str(paths.SHOTS), "battle_" + a.tag)
    os.makedirs(out, exist_ok=True)
    g = Game(PATCHED_CUE, card=CARD_CATH)
    _boot_to_title(g)
    _, cath = _boot_load_cathedral(g)
    g.restore(cath)
    g.step(1)
    g.press("up", 285, 4); g.press("left", 105, 4); g.press("up", 35, 4); g.press("cross", 6, 300)
    g.press("down", 105, 4); g.press("right", 85, 4); g.press("up", 65, 4); g.press("right", 85, 4)
    g.press("down", 60, 4); g.press("right", 130, 4)
    for _ in range(120):
        g.step(1, hold=("up",))
        if g.u16(0x8002E100) == 0x82:
            break
    g.step(160)
    room = g.state()
    b = Battle(g, room, out)
    parties = cover_parties() if a.parties == "cover" else list(itertools.combinations(range(7), 3))
    if a.only:
        parties = [tuple(int(c) for c in a.only.split(","))]
    results = []
    for p in parties:
        tag = "".join(NAMES[c][0] for c in p) + "".join(str(c) for c in p)
        t0 = time.time()
        r = b.run(p, tag)
        r["secs"] = round(time.time() - t0, 1)
        results.append(r)
        print("%s %-22s casts=%s spent=%s ended=%s post=%s %s %.0fs" % (
            "FAIL" if r["fail"] else "ok  ", "/".join(r["party"]), r.get("casts"), r.get("mp_spent_turns"),
            r.get("ended"), r.get("post_ok"), r.get("error", ""), r["secs"]), flush=True)
        json.dump(results, open(os.path.join(out, "results.json"), "w"), indent=1)
    n = sum(1 for r in results if r["fail"])
    print("SUMMARY: %d battles, %d failed" % (len(results), n), flush=True)
    os._exit(1 if n else 0)


if __name__ == "__main__":
    main()
