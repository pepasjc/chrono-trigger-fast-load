"""Layer 3 - scenario: tools/map_savecard.py on Beetle PSX: saves made through MENU.BIN with the
map id forced load back into those maps (a boss room and a town), so the hardware check cards
put the player where the sweep failed."""
import pytest

from conftest import ROOT, assert_tool_ok, need_core


@pytest.mark.scenario
@pytest.mark.needs_core
def test_map_savecard_loads_into_each_map(built):
    need_core("mednafen_psx")
    out = ROOT / "work" / "mapcheck_pytest.mcd"
    assert_tool_ok(["tools/map_savecard.py", "--maps", "0x0c5,0x001", "--out", str(out), "--verify"])
    assert out.stat().st_size == 131072
