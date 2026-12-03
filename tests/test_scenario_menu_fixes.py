"""Layer 3 - scenario: v1.0 menu fixes (Beetle PSX, 2 MB): world-map menu stack safety,
Double Cure MP, KO'd casters, leader refresh after Order, no empty gear slot, equip swap with
a full inventory, MegaElixir and KO'd members. See tools/test_v10_fixes.py."""
import pytest

from conftest import assert_tool_ok, need_core


@pytest.mark.scenario
@pytest.mark.needs_core
def test_menu_fixes(built):
    need_core("mednafen_psx")
    assert_tool_ok(["tools/test_v10_fixes.py"], must=["SUMMARY: 8 passed, 0 failed"])
