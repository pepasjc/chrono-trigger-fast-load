"""Layer 3 - scenario: tools/battle_sweep.py, one party (Crono/Lucca/Frog) in the Diablos fight:
every single tech, the dual and triple techs, battle items; the fight ends and the field comes
back clean. The 7-party cover sweep (--parties cover) and all 35 trios (--parties all) are
run by hand."""
import json

import pytest

from conftest import ROOT, assert_tool_ok, need_core


@pytest.mark.scenario
@pytest.mark.needs_core
def test_battle_techs_items_one_party(built):
    need_core("mednafen_psx")
    assert_tool_ok(["tools/battle_sweep.py", "--tag", "pytest", "--only", "0,2,4"],
                   must=["SUMMARY: 1 battles, 0 failed"], timeout=1800)
    res = json.loads((ROOT / "shots" / "battle_pytest" / "results.json").read_text())
    assert res[0]["casts"] >= 20, res[0]
