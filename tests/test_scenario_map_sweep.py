"""Layer 3 - scenario: tools/map_sweep.py on Beetle PSX over a spread of maps (towns, dungeons,
a world map): every map loads, the game stays alive, RES_PACK stays intact. The full 504-map
sweep (emulator baseline + MiSTer overnight) is run by hand: see the tool's docstring."""
import json

import pytest

from conftest import ROOT, assert_tool_ok, need_core


@pytest.mark.scenario
@pytest.mark.needs_core
def test_map_sweep_sample(built):
    need_core("mednafen_psx")
    out = ROOT / "shots" / "sweep_pytest"
    if (out / "results.json").exists():
        (out / "results.json").unlink()
    assert_tool_ok(["tools/map_sweep.py", "emu", "--tag", "pytest",
                    "--maps", "0x001,0x005,0x01b,0x062,0x094,0x0c0,0x140,0x1d0,0x1f1"])
    res = json.loads((out / "results.json").read_text())
    bad = {k: r for k, r in res.items() if not r.get("reached") or r.get("fail")}
    assert not bad, bad
