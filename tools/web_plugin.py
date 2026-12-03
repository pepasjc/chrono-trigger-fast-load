"""Web patcher plugin for Chrono Trigger (USA & Japan) Fast Load Patch v1.0.

Runs the exact same build pipeline as tools/build.py inside the visitor's browser
(Pyodide) with zero server uploads and zero copyrighted game assets in the bundle.

    uv run python -m pepa.web.host web_plugin "disc/Final Fantasy Chronicles - Chrono Trigger (USA).bin" --path tools --out work/web_out.bin
    uv run python -m pepa.web.host web_plugin "disc/Chrono Trigger (Japan).bin" --path tools --out work/web_out_jp.bin
    uv run python -m pepa.web.make web/web.toml
"""
import build as project_build
from pepa.disc.overlay import Overlay
from pepa.web.plugin import ImageResult, identify_known, install_zopfli

TITLE = "Chrono Trigger (USA / Japan) — Fast Load Patch v1.0"
OUT_NAMES = {
    "us": "Chrono Trigger (USA) [Fast Load v1.0]",
    "jp": "Chrono Trigger (Japan) [Fast Load v1.0]",
}
OUT_NAME = OUT_NAMES["us"]

# Redump verified dumps: USA (SLUS-01363) and Japan (SLPS-02430)
SIZES = {
    547470336: "Final Fantasy Chronicles - Chrono Trigger (USA) [SLUS-01363]",
    610367520: "Chrono Trigger (Japan) [SLPS-02430]",
}
KNOWN = {
    "7cc5ae691eeb92584d74db45be4d971bc6bb3366": {
        "name": "Final Fantasy Chronicles - Chrono Trigger (USA) [SLUS-01363]",
        "region": "us",
    },
    "af9a47c3aaf72581c1d57eb23b52b7124e47d429": {
        "name": "Chrono Trigger (Japan) [SLPS-02430]",
        "region": "jp",
    },
}

# Reference SHA-1s of the patched disc images (must match CLI `python tools/build.py` byte-for-byte)
EXPECTED_SHA1S = {
    "us": "344694cbd2f65303d758eed423f83bb6fdafbbac",
    "jp": "0cfaeddc82036b31d76a43a8c0253735fe8a2b64",
}
EXPECTED_SHA1 = EXPECTED_SHA1S["us"]
EXPECTED_SHA1_JP = EXPECTED_SHA1S["jp"]


def use_js(name, obj):
    if name == "zopfli":
        install_zopfli(obj)


def identify(path, progress):
    return identify_known(path, KNOWN, progress, sizes=SIZES)


def build(ctx, progress, log):
    region = ctx["identify"]["region"]
    ov = Overlay(ctx["main"])
    project_build.run_build(
        ctx["main"],
        overlay=ov,
        write_sidecars=False,
        progress=progress,
        log=log,
    )
    return ImageResult.from_overlay(ov, OUT_NAMES[region], cue=True)


def expected(ctx, info):
    return EXPECTED_SHA1S[ctx["identify"]["region"]]
