"""Layer 1 - unit: this project's build helpers on synthetic data. No dump, no emulator."""
import os
import struct
import zlib

import pytest

import build
import hooks_build


@pytest.mark.unit
def test_mips_jump_encodings():
    assert hooks_build.j(0x80038588) == struct.pack("<I", 0x0800E162)
    assert hooks_build.jal(0x80038590) == struct.pack("<I", 0x0C00E164)
    assert hooks_build.ins(0, 0x24020001) == bytes(4) + struct.pack("<I", 0x24020001)


def _synthetic(n, seed=1):
    out, x = bytearray(), seed
    while len(out) < n:
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        out += bytes([(x >> 16) & 0x0F]) * (1 + (x & 7))      # compressible, not trivial
    return bytes(out[:n])


@pytest.mark.unit
def test_deflate_is_raw_deterministic_and_round_trips(golden):
    raw = _synthetic(40000)
    c = hooks_build.deflate(raw)
    assert zlib.decompress(c, -15) == raw
    assert hooks_build.deflate(raw) == c
    golden.hash("unit.deflate_synthetic", c)          # web patcher must give the same bytes


@pytest.mark.unit
def test_zopfli_resources_round_trip():
    raw = _synthetic(6000, seed=7)
    assert zlib.decompress(hooks_build.deflate_tight(raw, iterations=3), -15) == raw


@pytest.mark.unit
def test_tail_split_record_layout():
    raw = _synthetic(10 * 2048, seed=3)
    blk, ns = build.pack_tail_split(raw)
    assert len(blk) == ns * 2048
    c0_off, c1_len = struct.unpack_from("<HH", blk, 0)
    assert c0_off >= 4 and c0_off % 4 == 0 and c1_len % 4 == 0
    c1_off = ns * 2048 - c1_len
    d0 = zlib.decompressobj(-15).decompress(blk[c0_off:c1_off])
    d1 = zlib.decompressobj(-15).decompress(blk[c1_off:])
    assert d0 == raw[:-2048] and d1 == raw[-2048:]


@pytest.mark.unit
def test_inplace_margin_bounds_output_lead():
    raw = _synthetic(20000, seed=5)
    c = hooks_build.deflate(raw)
    m = build.inplace_margin(c, raw)
    assert 0 < m <= len(raw)
    # incompressible data never runs far ahead of its input
    noise = os.urandom(8192)
    assert build.inplace_margin(hooks_build.deflate(noise), noise) < 1024


@pytest.mark.unit
def test_calc_sig_samples_every_8th_word_and_the_last(golden):
    """Same sampling as calc_sig (hooks/vcache.c) and sig_fast (ram8/ram8.c); the NMENU
    signature the build stores must match what the hooks compute."""
    buf = bytearray(_synthetic(4096, seed=9))
    s0 = hooks_build.calc_sig(bytes(buf))
    golden.value("unit.calc_sig_synthetic", "%08x" % s0)
    buf[4 * 7] ^= 0xFF                               # word 7: not sampled
    assert hooks_build.calc_sig(bytes(buf)) == s0
    buf[4 * 8] ^= 0xFF                               # word 8: sampled
    assert hooks_build.calc_sig(bytes(buf)) != s0


@pytest.mark.unit
def test_web_patcher_expects_the_recorded_build(golden):
    """tools/web_plugin.py EXPECTED_SHA1S must match the SHA-1s test_build records for USA & Japan."""
    import web_plugin
    golden.value("build.out_sha1", web_plugin.EXPECTED_SHA1S["us"])
    golden.value("build.jp_out_sha1", web_plugin.EXPECTED_SHA1S["jp"])


@pytest.mark.unit
def test_jp_region_helpers():
    """ISO exe name mapping and JP Kana encoder cover both SLUS-01363 and SLPS-02430."""
    import iso
    import nmenu_data
    assert iso.table_name_of("/SLUS_013.63") == "SLUS_013_63"
    assert iso.table_name_of("/SLPS_024.30") == "MAIN_EXE"
    enc = nmenu_data._jp_enc("HPかいふく")
    assert len(enc) == 6 and enc[:2] == bytes([0xF6, 0xF8])
    assert nmenu_data._jp_enc("クロノ") == bytes([0x8E, 0xDE, 0xBA])


@pytest.mark.unit
@pytest.mark.needs_toolchain
def test_prebuilt_binaries_match_sources():
    """tools/prebuilt/ (what build.py and the web patcher ship) is what hooks/, nmenu/, bootcards/
    and ram8/ compile to for both USA and Japan. Rebuild with `uv run python tools/build_prebuilt.py`."""
    from pepa.core import config
    import bootcards
    if not os.path.exists(config.mips_prefix() + "gcc") and not os.path.exists(config.mips_prefix() + "gcc.exe"):
        pytest.skip("MIPS toolchain missing: run `uv run pepa doctor psx`")
    for region in ("us", "jp"):
        pre = hooks_build.prebuilt_dir(region)
        blob, syms, dead = hooks_build.compile_blob({}, defines=("INTERLEAVE",), dz=(), sdz=(), region=region)
        assert (blob, syms, dead) == hooks_build.load_prebuilt_blob(region=region), f"{region} hooks_blob.bin is stale"
        assert hooks_build.compile_nmenu_code(region=region) == open(os.path.join(pre, "nmenu_code.bin"), "rb").read(), \
            f"{region} nmenu_code.bin is stale"
        assert bootcards.build_card1(region=region) == bootcards.load_prebuilt_card1(region=region), \
            f"{region} card1.bin is stale"
        assert bootcards.build_card2_stub(region=region) == bootcards.load_prebuilt_card2_stub(region=region), \
            f"{region} card2_stub.bin is stale"
    assert hooks_build.compile_ram8() == open(os.path.join(hooks_build.PREBUILT, "ram8.bin"), "rb").read(), \
        "ram8.bin is stale"


@pytest.mark.unit
def test_screen_corruption_detectors_on_real_bug_shots(project):
    """tools/mister_test.py detectors (also used by regress.py) still catch the real MiSTer
    bugs and pass clean frames. The screenshots are game content kept locally in work/."""
    import mister_test
    bugs = project.root / "work" / "mister_bugs"
    clean = project.root / "shots" / "v10_fixed_post_btl1.png"
    if not bugs.is_dir() or not clean.is_file():
        pytest.skip("local bug screenshots missing (work/mister_bugs, shots/v10_fixed_post_btl1.png)")
    pre = "f40b0320-05df-4644-b3f2-d3a293a908cc-"
    cases = [
        (bugs / (pre + "fb4d8099-e5d5-42a3-add1-d2e7026fcec0.png"), mister_test.check_vertical_stripes, False),
        (bugs / (pre + "094fc7e5-e366-4547-9ae2-f6c2cb1382aa.png"), mister_test.check_dialog_border, False),
        (bugs / (pre + "53451944-c45e-4f13-92b2-9da43b6064db.png"), mister_test.check_stale_grey_tiles, False),
        (clean, mister_test.check_vertical_stripes, True),
        (clean, mister_test.check_stale_grey_tiles, True),
    ]
    for path, fn, expect in cases:
        ok, _, detail = fn(str(path))
        assert ok == expect, f"{fn.__name__}({path.name}) = {ok}, want {expect}: {detail}"


@pytest.mark.unit
def test_map_sweep_map_list_and_differential_report(tmp_path, monkeypatch):
    """tools/map_sweep.py: map ranges parse; a detector hit counts only when the emulator
    baseline of the same map is clean; a map the emulator reached but the MiSTer did not fails."""
    import json
    import map_sweep
    import paths
    assert map_sweep.parse_maps("0x10-0x12,5") == [0x10, 0x11, 0x12, 5]
    monkeypatch.setattr(paths, "SHOTS", tmp_path)
    base = {"001": {"reached": True, "corrupt": True}, "002": {"reached": True, "corrupt": False},
            "003": {"reached": True}, "004": {"reached": False}}
    run = {"001": {"reached": True, "alive": True, "corrupt": True},     # same false hit: ok
           "002": {"reached": True, "alive": True, "corrupt": True},     # new hit: corruption
           "003": {"reached": False, "alive": True},                     # emulator got there
           "004": {"reached": False, "alive": True}}                     # story-gated: ok
    for tag, data in (("base", base), ("run", run)):
        (tmp_path / ("sweep_" + tag)).mkdir()
        (tmp_path / ("sweep_" + tag) / "results.json").write_text(json.dumps(data))
    assert map_sweep.report("run", "base") == 2


@pytest.mark.unit
@pytest.mark.parametrize("region", ["", "jp"])
def test_flushcache_runs_with_interrupts_off(region):
    """BIOS FlushCache (A0:44) sets k0 then `jr k0`; an interrupt in between leaves k0 =
    0xBFC01938 and the CPU loops there forever (MiSTer New Game stalls, 2026-12-02: PC
    0xBFC0193C, k0 0xBFC01938, ra in stream_inflate). bios_flush_cache must clear SR.IEc
    before the call and restore SR after it."""
    import json
    pre = os.path.join(hooks_build.PREBUILT, region)
    blob = open(os.path.join(pre, "hooks_blob.bin"), "rb").read()
    syms = json.load(open(os.path.join(pre, "hooks_meta.json")))["syms"]
    base = 0x80099F30 if region == "" else 0x8009C140              # hooks.ld / hooks_jp.ld FNT origin
    off = int(syms["bios_flush_cache"], 16) - base
    words = struct.unpack_from("<24I", blob, off)
    is_mtc0_sr = [((w >> 21) == 0x204) and ((w >> 11) & 31) == 12 for w in words]   # mtc0 rt, $12
    is_jalr = [(w & 0xFC1F07FF) == 0x00000009 for w in words]                         # jalr rs
    assert any(is_jalr), "bios_flush_cache does not call (jalr) the BIOS: it tail-jumps with interrupts on"
    j = is_jalr.index(True)
    assert any(is_mtc0_sr[:j]), "SR not written (interrupts not disabled) before the A0:44 call"
    assert any(is_mtc0_sr[j + 1:]), "SR not restored after the A0:44 call"


@pytest.mark.unit
def test_map_sweep_compare_against_unpatched(tmp_path, monkeypatch):
    """tools/map_sweep.py compare: a map the unpatched run reached is checked per run; a
    scaled MiSTer-size copy counts as the same screen, a garbled one differs, an unreached
    one is reported; maps the unpatched game did not reach are skipped."""
    import json
    import numpy as np
    from PIL import Image
    import map_sweep
    import paths
    monkeypatch.setattr(paths, "SHOTS", tmp_path)
    rng = np.random.default_rng(2)
    scene = np.zeros((224, 256, 3), np.uint8)
    scene[40:180, 30:220] = 150
    scene[90:120, 60:200] = 30
    shots = {"orig": {"001": scene, "002": scene, "003": scene},
             "run": {"001": np.asarray(Image.fromarray(scene).resize((281, 224))),
                     "002": rng.integers(0, 255, (224, 256, 3)).astype(np.uint8)}}
    res = {"orig": {"001": {"reached": True}, "002": {"reached": True}, "003": {"reached": True},
                    "004": {"reached": False}},
           "run": {"001": {"reached": True}, "002": {"reached": True}, "003": {"reached": False},
                   "004": {"reached": False}}}
    for tag in ("orig", "run"):
        d = tmp_path / ("sweep_" + tag)
        d.mkdir()
        for k, a in shots[tag].items():
            Image.fromarray(a).save(d / (k + ".png"))
            res[tag][k]["shot"] = k + ".png"
        (d / "results.json").write_text(json.dumps(res[tag]))
    t = map_sweep.compare("orig", ["run"])
    assert set(t) == {"001", "002", "003"}
    assert t["001"]["run"][0] == "same" and t["002"]["run"][0] == "differs"
    assert t["003"]["run"] == ("not reached", None)


@pytest.mark.unit
def test_title_soak_flags_a_garbled_logo():
    """tools/title_soak.py: a scaled copy of the title (MiSTer shots are 281 wide) passes, a
    logo area of random pixels fails, a changed menu cursor below the logo is ignored."""
    import numpy as np
    from PIL import Image
    import title_soak
    rng = np.random.default_rng(1)
    base = np.zeros((224, 256, 3), np.uint8)
    base[30:110, 40:216] = 200                                   # a "logo"
    base[60:80, 60:200] = 40
    ref = Image.fromarray(base)
    assert title_soak.title_diff(ref.resize((281, 224)), ref) < 3
    cur = base.copy()
    cur[170:180, 80:90] = 255                                    # cursor moved
    assert title_soak.title_diff(Image.fromarray(cur), ref) < 3
    bad = base.copy()
    bad[30:110, 40:216] = rng.integers(0, 255, (80, 176, 3))
    assert title_soak.title_diff(Image.fromarray(bad), ref) > 10


@pytest.mark.unit
def test_vcd_header_matches_a_pops_proven_header():
    """tools/make_vcd.py: the header bytes of a VCD that boots under POPS (267,406 sectors)."""
    import make_vcd
    h = make_vcd.vcd_header(267406)
    assert len(h) == 0x100000
    assert h[:0x30].hex() == ("4100a000000000012000" "4100a100000000010000" "4100a200000000592731"
                              "41000100000000000200" + "00" * 8)
    assert h[0x400:0x410].hex() == "6b486e22000000008e1404008e140400"
    assert not any(h[0x410:]) and not any(h[0x30:0x400])
    assert make_vcd.vcd_header(239098)[20:30].hex() == "4100a200000000530973"   # this build: 53:09:73


@pytest.mark.unit
def test_map_savecard_picks_real_sweep_failures(tmp_path, monkeypatch):
    """tools/map_savecard.py --from-sweep: hangs, maps the emulator reached but the run did not,
    and stripe hits are kept; dialog-box-only hits (story text boxes) and clean maps are not."""
    import json
    import map_savecard
    import paths
    monkeypatch.setattr(paths, "SHOTS", tmp_path)
    base = {"001": {"reached": True}, "002": {"reached": True}, "003": {"reached": True},
            "004": {"reached": True}, "005": {"reached": True}, "006": {"reached": False}}
    run = {"001": {"reached": True, "fail": True},                                    # hang
           "002": {"reached": False},                                                 # not reached
           "003": {"reached": True, "corrupt": True, "stripes": "stripe_blocks=4 max_dx_dy=5.2"},
           "004": {"reached": True, "corrupt": True, "stripes": "stripe_blocks=0 max_dx_dy=0.0"},
           "005": {"reached": True},
           "006": {"reached": False}}                                                 # story-gated
    for tag, data in (("base", base), ("run", run)):
        (tmp_path / ("sweep_" + tag)).mkdir()
        (tmp_path / ("sweep_" + tag) / "results.json").write_text(json.dumps(data))
    assert map_savecard.sweep_failures("run", "base") == [1, 2, 3]
