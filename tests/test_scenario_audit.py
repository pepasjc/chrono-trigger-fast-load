"""Layer 3 - scenario: RAM/VRAM audits of the built image (Beetle PSX, 2 MB).

static/archives/vram/sound/spots: overlay RAM collisions, archive tables, VRAM pool rects,
sound engine, Cathedral organ+doors, Lavos song self-heal, MENU.BIN fallback. 496-map sweep:
every map's VRAM and heap.
"""
import pytest

from conftest import assert_tool_ok, need_core


@pytest.mark.scenario
@pytest.mark.needs_core
def test_audit_static_archives_vram_sound_spots(built):
    need_core("mednafen_psx")
    assert_tool_ok(["tools/audit.py", "--static", "--archives", "--vram", "--sound", "--spots"],
                   must=["AUDIT SUMMARY: ALL PASSED"])


@pytest.mark.scenario
@pytest.mark.needs_core
def test_audit_all_496_maps_vram_and_heap(built):
    need_core("mednafen_psx")
    assert_tool_ok(["tools/audit.py", "--vram496", "--maps"], must=["AUDIT SUMMARY: ALL PASSED"])
