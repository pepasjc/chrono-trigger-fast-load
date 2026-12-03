"""Layer 3 - scenario: cache signature fault injection (tools/test_cache_sig.py).

A word the old 1-in-64 sampling never read is corrupted in a cached copy; the signature must
catch it and the data must come back from the disc: the resident NMENU (2 MB, Beetle) and the
RAM8 KOK overlay cache (8 MB, SwanStation)."""
import pytest

from conftest import assert_tool_ok, need_core


@pytest.mark.scenario
@pytest.mark.needs_core
def test_nmenu_corruption_is_detected(built):
    need_core("mednafen_psx")
    assert_tool_ok(["tools/test_cache_sig.py"], must=["[PASS] nmenu_cache"])


@pytest.mark.scenario
@pytest.mark.needs_core
def test_ram8_overlay_corruption_is_detected(built):
    need_core("swanstation")
    assert_tool_ok(["tools/test_cache_sig.py", "--8mb"], must=["SUMMARY: all passed"])
