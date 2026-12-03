"""Layer 2 - build: the real build from your own dump (skips when disc/ has no dump).

  * the output's SHA-1 is the recorded one (tests/expected.json "build.out_sha1")
  * every sector the build changed has valid EDC/ECC
  * the web patcher (same pipeline in Pyodide) gives the same bytes
  * the release xdelta, applied to the dump, gives the same bytes
"""
import hashlib
import os
import subprocess
import sys

import pytest

import paths

DUMP_SHA1 = "7cc5ae691eeb92584d74db45be4d971bc6bb3366"
DUMP_JP_SHA1 = "af9a47c3aaf72581c1d57eb23b52b7124e47d429"


def _sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def _verify_changed_sectors(src, out):
    from pepa.disc import sector
    assert os.path.getsize(out) % 2352 == 0
    bad, changed = [], 0
    with open(src, "rb") as a, open(out, "rb") as b:
        lba = 0
        while True:
            sb = b.read(2352 * 512)
            if not sb:
                break
            sa = a.read(len(sb))
            for k in range(0, len(sb), 2352):
                s = sb[k:k + 2352]
                if s != sa[k:k + 2352]:
                    changed += 1
                    if sector.verify_sector(s, lba):
                        bad.append(lba)
                lba += 1
    assert changed > 0
    assert not bad, f"changed sectors with bad EDC/ECC/header: {bad[:20]}"


@pytest.mark.build
def test_dump_is_the_redump_image(dump):
    assert os.path.getsize(dump) == 547470336
    assert _sha1(dump) == DUMP_SHA1, "disc/original.bin is not the Redump Chrono Trigger (USA) image"


@pytest.mark.build
def test_output_sha1_is_the_recorded_one(built, golden):
    golden.hash("build.out_sha1", paths.OUT_BIN)


@pytest.mark.build
def test_changed_sectors_have_valid_edc_ecc(built, dump):
    _verify_changed_sectors(dump, paths.OUT_BIN)


@pytest.mark.build
def test_web_patcher_gives_the_same_image(built, dump, tmp_path):
    out = tmp_path / "web_out.bin"
    r = subprocess.run([sys.executable, "-m", "pepa.web.host", "web_plugin", str(dump), "--path", "tools",
                        "--out", str(out)], cwd=paths.ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert _sha1(out) == _sha1(paths.OUT_BIN), "web patcher output differs from tools/build.py"


@pytest.mark.build
def test_patch_reproduces_the_build(built, dump, tmp_path):
    from pepa.release import xdelta
    if not xdelta.find(required=False):
        pytest.skip("xdelta3 not installed: run `pepa doctor`")
    xdelta.make_patch(str(dump), str(paths.OUT_BIN), str(tmp_path / "check.xdelta"))


@pytest.mark.build
def test_jp_dump_is_the_redump_image(dump_jp):
    assert os.path.getsize(dump_jp) == 610367520
    assert _sha1(dump_jp) == DUMP_JP_SHA1, "Japan disc image is not the Redump Chrono Trigger (Japan) SLPS-02430 dump"


@pytest.mark.build
def test_jp_output_sha1_is_the_recorded_one(built_jp, golden):
    golden.hash("build.jp_out_sha1", paths.OUT_JP_BIN)


@pytest.mark.build
def test_jp_changed_sectors_have_valid_edc_ecc(built_jp, dump_jp):
    _verify_changed_sectors(dump_jp, paths.OUT_JP_BIN)


@pytest.mark.build
def test_jp_web_patcher_gives_the_same_image(built_jp, dump_jp, tmp_path):
    out = tmp_path / "web_out_jp.bin"
    r = subprocess.run([sys.executable, "-m", "pepa.web.host", "web_plugin", str(dump_jp), "--path", "tools",
                        "--out", str(out)], cwd=paths.ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert _sha1(out) == _sha1(paths.OUT_JP_BIN), "Japan web patcher output differs from tools/build.py"
