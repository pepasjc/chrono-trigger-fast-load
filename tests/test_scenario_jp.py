"""Layer 3 - scenario: Chrono Trigger (Japan, SLPS-02430) Fast Load Patch on Beetle PSX (2 MB)
and SwanStation (8 MB). Skips cleanly when disc/Chrono Trigger (Japan).bin is absent."""
import pytest

from conftest import assert_tool_ok, need_core_only


@pytest.mark.scenario
@pytest.mark.needs_core
def test_jp_2mb_boot_bedroom_nmenu_and_fallback(built_jp):
    need_core_only("mednafen_psx")
    assert_tool_ok(["tools/test_jp.py", "--2mb"], must=["JP-2MB SUMMARY: ALL PASSED"])


@pytest.mark.scenario
@pytest.mark.needs_core
def test_jp_8mb_ram8_and_bedroom(built_jp):
    need_core_only("swanstation")
    assert_tool_ok(["tools/test_jp.py", "--8mb"], must=["JP-8MB SUMMARY: ALL PASSED"])
