"""Project test setup. The fixtures (dump, built, emu, golden, project) and the layers
(unit / build / scenario) come from pepa's pytest plugin: see pepa-tools docs/testing.md.

tools/ is put on sys.path so tests can import this project's tools like the scripts do
(`import paths`, `import build`).
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import paths  # noqa: E402


def need_core_only(*cores):
    """Skip unless every libretro core exists (for routes that boot fresh without memory cards)."""
    from pepa.core import config
    for c in cores:
        p = config.core_path(c)
        if not os.path.exists(p):
            pytest.skip(f"libretro core {c} missing ({p}): run `uv run pepa doctor psx`")


def need_core(*cores):
    """Skip unless every libretro core (and the memory cards the routes boot from) exists."""
    need_core_only(*cores)
    for card in (paths.CARD_CATH, paths.CARD_FULL):
        if not card.is_file():
            pytest.skip(f"test memory card missing: {card} (local game data, not in the repo)")


@pytest.fixture(scope="session")
def dump_jp():
    if not paths.IMAGE_JP_BIN.is_file():
        pytest.skip(f"Japan dump missing: {paths.IMAGE_JP_BIN}")
    return paths.IMAGE_JP_BIN


@pytest.fixture(scope="session")
def built_jp(dump_jp):
    if not paths.OUT_JP_BIN.is_file() or not paths.OUT_JP.is_file():
        r = subprocess.run(
            [sys.executable, "tools/build.py", "--src", str(dump_jp), "--out", str(paths.OUT_JP_BIN)],
            cwd=ROOT, capture_output=True, text=True,
        )
        assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    return paths.OUT_JP_BIN


def run_tool(args, timeout=3600, env=None):
    """Run a tools/ script in its own process (cores keep state across loads) -> (rc, output)."""
    e = dict(os.environ)
    e.pop("CORE", None)
    e.update(env or {})
    r = subprocess.run([sys.executable, *map(str, args)], cwd=ROOT, capture_output=True,
                       text=True, timeout=timeout, env=e)
    return r.returncode, r.stdout + r.stderr


def assert_tool_ok(args, timeout=3600, env=None, must=()):
    rc, out = run_tool(args, timeout, env)
    tail = "\n".join(out.splitlines()[-40:])
    assert rc == 0, f"{' '.join(map(str, args))} exited {rc}:\n{tail}"
    for text in must:
        assert text in out, f"expected {text!r} in the output:\n{tail}"
    return out
