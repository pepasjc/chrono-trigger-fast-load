"""Emulator scenario tests for the v1.0 pre-release review fixes.

  python tools/test_v10_fixes.py            (runs on the build in paths.OUT, Beetle PSX 2 MB)

1. World map pause menu must not overflow the 2.25 KB hook RAM stack
   (0x801FC700..0x801FCFE0) into RES_PACK (0x801FAB00..0x801FC6FF).
2. Double Cure must charge Marle (Cure 2) and Frog (Cure 2), not Marle twice.
3. A KO'd caster cannot cast healing Single or Dual Techs from the menu.
4. Changing the leader in Order (town) reloads the map at the leader's tile,
   so the new leader's sprite is drawn (the original menu's close does this).
5. Equip has no "Remove" entry (CT never leaves a gear slot empty).
6. An equip swap whose old item cannot go back to the inventory is refused.
7. MegaElixir does not revive a KO'd party member.
8. Changing the leader in Order on the world map refreshes the leader's world-map graphics
   (SNES VRAM buffer 0x80089902) exactly as entering the world map with that leader does.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from regress import _boot_to_title, _boot_load_cathedral, PATCHED_CUE, CARD_CATH  # noqa: E402

W = 0x8001E000
PARTY = W + 0x2980
TECH_LV = W + 0x2830
DUAL_BITS = W + 0x283E
RES_LO, RES_HI = 0x801FAB00, 0x801FC700
STK_LO, STK_TOP = 0x801FC700, 0x801FCFE0
PAINT = 0xA5
MIN_STACK_MARGIN = 128          # bytes that must stay untouched above RES_PACK


def cptr(cid):
    return W + 0x2600 + cid * 0x50


def hp(g, cid): return g.u16(cptr(cid) + 0x03)
def mp(g, cid): return g.u16(cptr(cid) + 0x07)
def set_hp(g, cid, v): g.poke(cptr(cid) + 0x03, struct.pack("<H", v))
def set_mp(g, cid, v): g.poke(cptr(cid) + 0x07, struct.pack("<H", v))


def tech_mp_table(g):
    """TECH_MP[56] read back from the resident NMENU tables (layout: NmenuTables)."""
    # __nmenu_tables = 0x801E4000 + len(nmenu_code.bin); verify its "NMTB" magic
    code_len = os.path.getsize(os.path.join(os.path.dirname(__file__), "prebuilt", "nmenu_code.bin"))
    base = 0x801E4000 + code_len
    assert g.u32(base) == 0x4E4D5442, "NMENU tables not found at %08x" % base
    off = (6 * 4 + 256 * 2 + 116 * 2 + 8 * 2 + 7 * 2 + 4 * 2 + 2 + 7 * 32 + 4 * 32
           + 256 + 189 * 3 + 22 * 2 + 256)
    return g.ram(base + off, 56)


def test_wmap_stack(g, wmap_st):
    errs = []
    g.restore(wmap_st)
    g.step(30)
    res0 = g.ram(RES_LO, RES_HI - RES_LO)
    g.poke(STK_LO, bytes([PAINT]) * 0x400)           # paint the lower 1 KB of the hook stack
    g.press("triangle", 4, 40)                        # open NMENU on the world map
    g.press("right", 4, 10)
    g.press("right", 4, 10)
    g.press("cross", 4, 20)                           # Tech screen (portrait re-upload)
    g.press("circle", 4, 10)
    g.press("circle", 4, 40)                          # close
    res1 = g.ram(RES_LO, RES_HI - RES_LO)
    diff = [i for i in range(len(res0)) if res0[i] != res1[i]]
    if diff:
        errs.append("RES_PACK corrupted: %d bytes changed, lowest %08x highest %08x"
                    % (len(diff), RES_LO + diff[0], RES_LO + diff[-1]))
    stk = g.ram(STK_LO, 0x400)
    used_lo = next((i for i in range(len(stk)) if stk[i] != PAINT), None)
    margin = used_lo if used_lo is not None else 0x400
    print("  stack: lowest touched %s, margin above RES_PACK end %d bytes"
          % ("%08x" % (STK_LO + used_lo) if used_lo is not None else "none in lower 1 KB", margin))
    if not diff and margin < MIN_STACK_MARGIN:
        errs.append("hook stack margin only %d bytes" % margin)
    return errs


def _setup_marle_frog(g, wmap_st):
    g.restore(wmap_st)
    g.step(30)
    g.poke(PARTY, bytes([1, 4, 0]))                   # Marle, Frog, Crono
    g.poke(TECH_LV + 1, bytes([8]))
    g.poke(TECH_LV + 4, bytes([8]))
    g.poke(DUAL_BITS, bytes(15))
    g.poke(DUAL_BITS + 7, bytes([0x20]))              # Marle+Frog group: Double Cure only
    set_mp(g, 1, 50)
    set_mp(g, 4, 50)
    set_hp(g, 0, 10)                                  # Crono needs healing


def _open_tech(g):
    g.press("triangle", 4, 40)
    g.press("right", 4, 10)
    g.press("right", 4, 10)
    g.press("cross", 4, 20)


def _close(g):
    for _ in range(4):
        g.press("circle", 4, 10)
    g.step(30)


def test_double_cure(g, wmap_st):
    errs = []
    tmp = tech_mp_table(g)
    want_marle, want_frog = tmp[14], tmp[38]
    _setup_marle_frog(g, wmap_st)
    _open_tech(g)
    g.press("right", 4, 15)                            # Dual tab
    g.press("cross", 4, 30)                           # cast Double Cure
    _close(g)
    dm, df = 50 - mp(g, 1), 50 - mp(g, 4)
    print("  Double Cure: Marle paid %d (want %d), Frog paid %d (want %d), Crono hp %d"
          % (dm, want_marle, df, want_frog, hp(g, 0)))
    if hp(g, 0) <= 10:
        errs.append("Double Cure did not heal (Crono hp %d)" % hp(g, 0))
    if (dm, df) != (want_marle, want_frog):
        errs.append("Double Cure MP: Marle paid %d (want %d), Frog paid %d (want %d)"
                    % (dm, want_marle, df, want_frog))
    return errs


def test_ko_caster(g, wmap_st):
    errs = []
    # Dual: Marle KO'd -> Double Cure must not cast
    _setup_marle_frog(g, wmap_st)
    set_hp(g, 1, 0)
    _open_tech(g)
    g.press("right", 4, 15)
    g.press("cross", 4, 30)
    _close(g)
    if hp(g, 0) != 10 or mp(g, 1) != 50 or mp(g, 4) != 50:
        errs.append("KO'd Marle cast Double Cure (Crono hp %d, Marle mp %d, Frog mp %d)"
                    % (hp(g, 0), mp(g, 1), mp(g, 4)))
    # Single: KO'd Marle casts Aura (tid 8) on Crono (party slot 2)
    _setup_marle_frog(g, wmap_st)
    set_hp(g, 1, 0)
    _open_tech(g)
    g.press("cross", 4, 15)                           # char Marle -> tech list
    g.press("cross", 4, 15)                           # Aura -> target pick
    g.press("down", 4, 10)
    g.press("down", 4, 10)                            # Crono
    g.press("cross", 4, 30)
    _close(g)
    if hp(g, 0) != 10 or mp(g, 1) != 50:
        errs.append("KO'd Marle cast Aura (Crono hp %d, Marle mp %d)" % (hp(g, 0), mp(g, 1)))
    print("  KO caster: dual + single checked")
    return errs


E0 = 0x8002E000
INV_ID, INV_QTY = W + 0x2400, W + 0x2500


def nm_table(g, field_off, n):
    code_len = os.path.getsize(os.path.join(os.path.dirname(__file__), "prebuilt", "nmenu_code.bin"))
    base = 0x801E4000 + code_len
    assert g.u32(base) == 0x4E4D5442, "NMENU tables not found at %08x" % base
    return g.ram(base + field_off, n)


EQ_MASK_OFF = 6 * 4 + 256 * 2 + 116 * 2 + 8 * 2 + 7 * 2 + 4 * 2 + 2 + 7 * 32 + 4 * 32 + 256 + 189


def set_inv(g, items):
    ids, qty = bytearray(256), bytearray(256)
    for k, (i, q) in enumerate(items):
        ids[k], qty[k] = i, q
    g.poke(INV_ID, ids)
    g.poke(INV_QTY, qty)


def inv_qty(g, item):
    ids, qty = g.ram(INV_ID, 256), g.ram(INV_QTY, 256)
    return sum(qty[k] for k in range(256) if ids[k] == item)


def _black_seen(g, frames):
    import numpy as np
    seen = False
    for _ in range(frames):
        g.step(1)
        if float(np.asarray(g.emu.image(), dtype=np.uint8).mean()) < 2.0:
            seen = True
    return seen


def test_leader_refresh(g, wmap_st, cath_st):
    errs = []
    g.restore(cath_st)
    g.step(30)
    g.step(40, hold=("up",))
    g.step(30, hold=("left",))
    g.step(10)
    x, y = g.u8(E0 + 0x1803), g.u8(E0 + 0x1883)
    party0 = g.ram(PARTY, 3)
    g.press("triangle", 4, 40)
    for _ in range(4):
        g.press("right", 4, 10)                       # Order
    g.press("cross", 4, 15)
    g.press("cross", 4, 15)                           # pick slot 0
    g.press("down", 4, 10)
    g.press("cross", 4, 15)                           # swap with slot 1
    g.press("circle", 4, 10)
    g.press("circle", 4, 2)                           # close
    reloaded = _black_seen(g, 300)
    _shot = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shots", "regress")
    os.makedirs(_shot, exist_ok=True)
    g.emu.image().save(os.path.join(_shot, "leader_refresh_after.png"))
    party1 = g.ram(PARTY, 3)
    print("  leader: party %s -> %s, map %03x tile (%d,%d) -> (%d,%d), reload %s"
          % (party0.hex(), party1.hex(), g.u16(E0 + 0x100), x, y,
             g.u8(E0 + 0x1803), g.u8(E0 + 0x1883), reloaded))
    if party1[0] == party0[0]:
        errs.append("Order swap did not change the leader")
    if not reloaded:
        errs.append("no map reload after the leader changed")
    if g.u16(E0 + 0x100) != 0x81 or (g.u8(E0 + 0x1803), g.u8(E0 + 0x1883)) != (x, y):
        errs.append("reload moved the party: map %03x tile (%d,%d), want 081 (%d,%d)"
                    % (g.u16(E0 + 0x100), g.u8(E0 + 0x1803), g.u8(E0 + 0x1883), x, y))
    # no leader change -> no reload
    g.restore(cath_st)
    g.step(30)
    g.press("triangle", 4, 40)
    g.press("circle", 4, 2)
    if _black_seen(g, 120):
        errs.append("menu close reloaded the map although the leader did not change")
    return errs


WMAP_GFX, WMAP_GFX_LEN = 0x80089902, 2044


def test_leader_refresh_wmap(g, wmap_st, cath_st):
    errs = []
    # reference: leave the Cathedral with the swapped party already in place
    g.restore(cath_st)
    g.step(30)
    g.poke(PARTY, bytes([2, 0, 4]))
    g.step(60, hold=("down",))
    g.step(400)
    ref = g.ram(WMAP_GFX, WMAP_GFX_LEN)
    # the fix: Crono leads on the world map, Order swaps Lucca to the front
    g.restore(wmap_st)
    g.step(30)
    before = g.ram(WMAP_GFX, WMAP_GFX_LEN)
    g.press("triangle", 4, 40)
    for _ in range(4):
        g.press("right", 4, 10)                       # Order
    g.press("cross", 4, 15)
    g.press("cross", 4, 15)                           # pick slot 0
    g.press("down", 4, 10)
    g.press("cross", 4, 15)                           # swap with slot 1
    g.press("circle", 4, 10)
    g.press("circle", 4, 2)                           # close
    g.step(300)
    after = g.ram(WMAP_GFX, WMAP_GFX_LEN)
    diff = sum(1 for a, b in zip(after, ref) if a != b)
    print("  world map leader: party %s, map %03x, gfx bytes differing from reference %d (before %d)"
          % (g.ram(PARTY, 3).hex(), g.u16(E0 + 0x100), diff,
             sum(1 for a, b in zip(before, ref) if a != b)))
    if g.ram(PARTY, 1)[0] != 2:
        errs.append("Order swap did not put Lucca first")
    if g.u16(E0 + 0x100) != 0x1F1:
        errs.append("left the world map (map %03x)" % g.u16(E0 + 0x100))
    if diff:
        errs.append("world-map leader graphics not refreshed (%d bytes differ from entering with Lucca)" % diff)
    return errs


def _crono_helmets(g):
    mask = nm_table(g, EQ_MASK_OFF, 189)
    return [i for i in range(0x7C, 0x95) if mask[i] & 0x80]


def _open_equip_helmet(g):
    g.press("triangle", 4, 40)
    g.press("cross", 4, 15)                           # Equip
    g.press("cross", 4, 15)                           # Crono
    g.press("down", 4, 10)                            # helmet slot
    g.press("cross", 4, 15)                           # item list


def test_equip_no_remove(g, wmap_st):
    errs = []
    g.restore(wmap_st)
    g.step(30)
    cur = g.u8(cptr(0) + 0x27)
    other = next(i for i in _crono_helmets(g) if i != cur)
    set_inv(g, [(other, 1)])
    _open_equip_helmet(g)
    g.press("up", 4, 10)                              # wrap to the last entry
    g.press("cross", 4, 20)
    _close(g)
    hlm = g.u8(cptr(0) + 0x27)
    print("  equip: helmet %02x -> %02x (offered %02x)" % (cur, hlm, other))
    if hlm == 0:
        errs.append("helmet slot left empty (item 0)")
    elif hlm != other:
        errs.append("helmet %02x, want %02x" % (hlm, other))
    return errs


def test_equip_full_inventory(g, wmap_st):
    errs = []
    g.restore(wmap_st)
    g.step(30)
    cur = g.u8(cptr(0) + 0x27)
    other = next(i for i in _crono_helmets(g) if i != cur)
    set_inv(g, [(other, 1), (cur, 99)])
    _open_equip_helmet(g)
    g.press("cross", 4, 20)                           # try to equip `other`
    _close(g)
    hlm = g.u8(cptr(0) + 0x27)
    print("  full inv: helmet %02x, %02x x%d, %02x x%d"
          % (hlm, cur, inv_qty(g, cur), other, inv_qty(g, other)))
    if hlm != cur or inv_qty(g, cur) != 99 or inv_qty(g, other) != 1:
        errs.append("swap with no room for the old helmet: helmet %02x, old x%d, new x%d"
                    % (hlm, inv_qty(g, cur), inv_qty(g, other)))
    return errs


def test_megaelixir_ko(g, wmap_st):
    errs = []
    g.restore(wmap_st)
    g.step(30)
    party = g.ram(PARTY, 3)
    ko, alive = party[1], party[0]
    set_hp(g, ko, 0)
    set_hp(g, alive, 1)
    set_inv(g, [(0xC5, 3)])
    g.press("triangle", 4, 40)
    g.press("right", 4, 10)                           # Item
    g.press("cross", 4, 15)
    g.press("cross", 4, 30)                           # use MegaElixir
    _close(g)
    print("  MegaElixir: KO'd hp %d, alive hp %d/%d, left x%d"
          % (hp(g, ko), hp(g, alive), g.u16(cptr(alive) + 0x3F), inv_qty(g, 0xC5)))
    if hp(g, ko) != 0:
        errs.append("MegaElixir revived a KO'd member (hp %d)" % hp(g, ko))
    if hp(g, alive) <= 1 or inv_qty(g, 0xC5) != 2:
        errs.append("MegaElixir did not heal the living party (hp %d, left x%d)"
                    % (hp(g, alive), inv_qty(g, 0xC5)))
    return errs


def main():
    from emu import Game
    g = Game(PATCHED_CUE, card=CARD_CATH)
    _boot_to_title(g)
    wmap_st, cath_st = _boot_load_cathedral(g)
    results = []
    for name, fn in (("wmap_stack", test_wmap_stack),
                     ("double_cure", test_double_cure),
                     ("ko_caster", test_ko_caster),
                     ("leader_refresh", lambda g, w: test_leader_refresh(g, w, cath_st)),
                     ("leader_refresh_wmap", lambda g, w: test_leader_refresh_wmap(g, w, cath_st)),
                     ("equip_no_remove", test_equip_no_remove),
                     ("equip_full_inventory", test_equip_full_inventory),
                     ("megaelixir_ko", test_megaelixir_ko)):
        errs = fn(g, wmap_st)
        results.append((name, errs))
        print("[%s] %s" % ("PASS" if not errs else "FAIL", name), flush=True)
        for e in errs:
            print("    ", e, flush=True)
    nfail = sum(1 for _, e in results if e)
    print("SUMMARY: %d passed, %d failed" % (len(results) - nfail, nfail), flush=True)
    sys.stdout.flush()
    os._exit(1 if nfail else 0)


if __name__ == "__main__":
    main()
