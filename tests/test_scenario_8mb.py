"""Layer 3 - scenario: SwanStation with the 8 MB RAM expansion. 8MB badge, RAM8 cache,
NMENU, warm room/battle timings; 8-map NMENU sweep including Mt. Denadoro."""
import pytest

from conftest import assert_tool_ok, need_core


@pytest.mark.scenario
@pytest.mark.needs_core
def test_regress_8mb(built):
    need_core("swanstation")
    assert_tool_ok(["tools/regress.py", "--8mb"], must=["8MB REGRESS SUMMARY: ALL PASSED"])


@pytest.mark.scenario
@pytest.mark.needs_core
def test_8mb_multi_map_nmenu_sweep(built):
    need_core("swanstation")
    assert_tool_ok(["tools/prerelease_check.py", "--ext8"], must=["EXT-8MB SUMMARY: ALL PASSED"])
