"""Build all disc-independent precompiled MIPS binaries & static branding overlays
into tools/prebuilt/ so both tools/build.py and the browser web patcher run with
zero compiler (gcc) or OS font (PIL) dependencies and zero copyrighted game assets.

Run this whenever C/assembly sources (hooks/, nmenu/, ram8/) or Card 1/2 text change:
    python tools/build_prebuilt.py
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bootcards  # noqa: E402
import hooks_build  # noqa: E402

OUT = os.path.join(HERE, "prebuilt")


def build_region(region):
    out_dir = hooks_build.prebuilt_dir(region)
    rc = hooks_build.REGION_CFG[region]
    os.makedirs(out_dir, exist_ok=True)
    tag = f"[{region.upper()}]"

    # 1. Hooks blob (with zeroed dz_cfg & sdz_cfg in .data, patched at build time)
    blob, syms, dead = hooks_build.compile_blob({}, defines=("INTERLEAVE",), dz=(), sdz=(), region=region)
    assert syms["dz_cfg"] >= rc["blob_at"] and syms["dz_cfg"] + hooks_build.NDZ * hooks_build.DZ_SIZE <= rc["blob_at"] + len(blob), "dz_cfg not inside blob .data!"
    assert syms["sdz_cfg"] >= rc["blob_at"] and syms["sdz_cfg"] + rc["nsdz"] * 4 <= rc["blob_at"] + len(blob), "sdz_cfg not inside blob .data!"
    open(os.path.join(out_dir, "hooks_blob.bin"), "wb").write(blob)
    meta = {
        "syms": {k: f"{v:08x}" for k, v in sorted(syms.items())},
        "dead": [[f"{addr:08x}", raw.hex()] for addr, raw in dead],
    }
    open(os.path.join(out_dir, "hooks_meta.json"), "w").write(json.dumps(meta, indent=1) + "\n")
    print(f"{tag} hooks_blob.bin:  {len(blob):6d} B (free {rc['blob_end'] - syms['__blob_end']} B, dead {sum(len(r) for _, r in dead)} B)")

    # 2. Resident NMENU pure MIPS code (zero game data; tables appended at __nmenu_tables)
    nmenu_code = hooks_build.compile_nmenu_code(region=region)
    open(os.path.join(out_dir, "nmenu_code.bin"), "wb").write(nmenu_code)
    print(f"{tag} nmenu_code.bin:  {len(nmenu_code):6d} B")

    # 3. Boot Card 1 (PEPA SOFT HOUSE 1-bit monochrome logo + stub)
    c1 = bootcards.build_card1(region=region)
    open(os.path.join(out_dir, "card1.bin"), "wb").write(c1)
    print(f"{tag} card1.bin:       {len(c1):6d} B")

    # 4. Boot Card 2 bare-metal display stub
    c2_stub = bootcards.build_card2_stub(region=region)
    open(os.path.join(out_dir, "card2_stub.bin"), "wb").write(c2_stub)
    print(f"{tag} card2_stub.bin:  {len(c2_stub):6d} B")


def main():
    os.makedirs(OUT, exist_ok=True)
    for region in ("us", "jp"):
        build_region(region)

    # Shared across regions: 8 MB RAM Mega-Cache module (ram8.bin) + Card 2 static overlay
    ram8 = hooks_build.compile_ram8()
    open(os.path.join(OUT, "ram8.bin"), "wb").write(ram8)
    print(f"[ALL] ram8.bin:       {len(ram8):6d} B")

    ov_c15, pmap, opaque_ov = bootcards.render_card2_overlay()
    np.savez_compressed(os.path.join(OUT, "card2_overlay.npz"),
                        ov_c15=ov_c15, pmap=pmap, opaque_ov=opaque_ov)
    ov_sz = os.path.getsize(os.path.join(OUT, "card2_overlay.npz"))
    print(f"[ALL] card2_overlay:  {ov_sz:6d} B (compressed npz, 0 game art)")


if __name__ == "__main__":
    main()
