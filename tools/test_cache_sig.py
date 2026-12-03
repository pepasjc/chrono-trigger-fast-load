"""Fault-injection tests for the cache signatures (FNV-1a over sampled words).

  python tools/test_cache_sig.py           Beetle PSX 2 MB: resident NMENU (0x801E4000)
  python tools/test_cache_sig.py --8mb     SwanStation 8 MB: RAM8 KOK overlay cache

Each test corrupts one word of a cached copy that the old 1-in-64 sampling never read
(index 64*m + 8) and checks the game gets the right data anyway: the signature must catch
the damage and the data must come back from the disc.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from regress import _boot_to_title, _boot_load_cathedral, PATCHED_CUE, CARD_CATH  # noqa: E402

NMENU_AT = 0x801E4000
OVL_KOK_B1 = 0x80204000 + 0x84000          # ram8.c OVL_KOK_BASE + blob 1 slot
KOK_B1_DST = 0x80123000                    # build.py STREAM: KOK blob 1 destination


def unsampled_word(n_words, near_end=True):
    m = (n_words - 200) // 64 if near_end else 4
    return 64 * m + 8


def test_nmenu(g, wmap_st):
    errs = []
    g.restore(wmap_st)
    g.step(30)
    raw_len = os.path.getsize(os.path.join(os.path.dirname(__file__), "prebuilt", "nmenu_code.bin"))
    k = unsampled_word(raw_len // 4 + 600)            # inside the disc tables after the code
    addr = NMENU_AT + 4 * k
    good = g.ram(addr, 4)
    g.poke(addr, bytes(b ^ 0xFF for b in good))
    g.press("triangle", 4, 60)                        # nmenu_ensure checks the signature first
    g.press("circle", 4, 40)
    now = g.ram(addr, 4)
    print("  NMENU word %d @%08x: good %s, after menu %s" % (k, addr, good.hex(), now.hex()), flush=True)
    if now != good:
        errs.append("corrupted NMENU word %08x not detected (still %s, want %s)" % (addr, now.hex(), good.hex()))
    return errs


def test_ram8_kok(g, wmap_st, cath_st):
    errs = []
    if g._ram_mask < 0x7FFFFF:
        return ["not running with 8 MB RAM"]
    g.restore(cath_st)
    g.step(30)
    # leave the Cathedral and come back: the second KOK load is served from the RAM8 cache
    g.step(60, hold=("down",))
    g.step(400)
    k = unsampled_word(0x1000, near_end=False)
    addr_c = OVL_KOK_B1 + 4 * k
    good = g.ram(addr_c, 4)
    g.poke(addr_c, bytes(b ^ 0xFF for b in good))
    g.press("up", 12, 4)
    g.press("cross", 4, 280)                          # back into the Cathedral
    m = g.u16(0x8002E100)
    got = g.ram(KOK_B1_DST + 4 * k, 4)
    print("  RAM8 KOK blob1 word %d: good %s, loaded %s, map %03x" % (k, good.hex(), got.hex(), m), flush=True)
    if m != 0x81:
        errs.append("did not get back into the Cathedral (map %03x)" % m)
    elif got != good:
        errs.append("corrupted RAM8 KOK cache word served to the game (%s, want %s)" % (got.hex(), good.hex()))
    return errs


def main():
    from emu import Game
    ram8 = "--8mb" in sys.argv
    if ram8 and os.environ.get("CORE") != "swanstation":
        import subprocess
        env = dict(os.environ, CORE="swanstation")
        res = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", "cache_sig_8mb.result")
        if os.path.exists(res):
            os.remove(res)
        env["REGRESS_RESULT"] = res
        subprocess.call([sys.executable, os.path.abspath(__file__), "--8mb"], env=env)
        n = int(open(res).read()) if os.path.exists(res) else 1
        print("SUMMARY: %s" % ("all passed" if not n else "%d failed" % n), flush=True)
        os._exit(1 if n else 0)
    g = Game(PATCHED_CUE, card=CARD_CATH)
    _boot_to_title(g)
    wmap_st, cath_st = _boot_load_cathedral(g)
    errs = test_ram8_kok(g, wmap_st, cath_st) if ram8 else test_nmenu(g, wmap_st)
    name = "ram8_kok_cache" if ram8 else "nmenu_cache"
    print("[%s] %s" % ("PASS" if not errs else "FAIL", name), flush=True)
    for e in errs:
        print("    ", e, flush=True)
    if os.environ.get("REGRESS_RESULT"):
        with open(os.environ["REGRESS_RESULT"], "w") as f:
            f.write(str(len(errs)))
    print("SUMMARY: %s" % ("all passed" if not errs else "%d failed" % len(errs)), flush=True)
    sys.stdout.flush()
    os._exit(1 if errs else 0)


if __name__ == "__main__":
    main()
