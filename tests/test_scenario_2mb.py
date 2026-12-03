"""Layer 3 - scenario: Beetle PSX, 2 MB. Title badge, NMENU on towns and world map, 8-map
CLUT/tile sweep, multi-battle cache stress, MENU.BIN save round trip; Extras mode and the
late-game full-party save."""
import pytest

from conftest import assert_tool_ok, need_core


@pytest.mark.scenario
@pytest.mark.needs_core
def test_regress_2mb(built):
    need_core("mednafen_psx")
    out = assert_tool_ok(["tools/regress.py", "--2mb"], must=["2MB REGRESS SUMMARY: ALL PASSED"])
    if "SKIP" in out:
        print([l for l in out.splitlines() if "SKIP" in l])


@pytest.mark.scenario
@pytest.mark.needs_core
def test_extras_mode_and_full_party_save(built):
    need_core("mednafen_psx")
    assert_tool_ok(["tools/prerelease_check.py", "--ext2"], must=["EXT-2MB SUMMARY: ALL PASSED"])
