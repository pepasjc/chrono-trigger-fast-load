"""PS2 POPStarter image (.VCD) and OPL Apps entry from a single-track PS1 .bin.

    uv run python tools/make_vcd.py --opl L: [--title "Chrono Trigger FL"]

VCD = a 1 MiB header + the raw 2352-byte sectors unchanged. Header (layout of cue2pops, checked
byte for byte against a VCD that boots under POPS): 10-byte TOC entries A0 (first track 1, disc
type 0x20), A1 (last track 1), A2 (lead-out MSF = sectors + 150, BCD), track 1 at 00:02:00;
0x400 magic 6B 48 6E 22, 0x408 and 0x40C the sector count.
OPL lists the game only with an Apps entry: APPS/<title>/title.cfg + a copy of POPSTARTER.ELF
named XX.<ID>.<title>.ELF (pepa-tools docs/systems/ps1.md). Generic: belongs in pepa-tools.
"""
import argparse
import hashlib
import os
import shutil
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

GAME_ID = "SLUS_013.63"
HEADER = 0x100000
RAW = 2352


def bcd(n):
    return ((n // 10) << 4) | (n % 10)


def msf(lba):
    m, rem = divmod(lba, 75 * 60)
    s, f = divmod(rem, 75)
    return bytes([bcd(m), bcd(s), bcd(f)])


def vcd_header(sectors):
    h = bytearray(HEADER)
    h[0:10] = bytes([0x41, 0, 0xA0, 0, 0, 0, 0, 0x01, 0x20, 0])
    h[10:20] = bytes([0x41, 0, 0xA1, 0, 0, 0, 0, 0x01, 0, 0])
    h[20:30] = bytes([0x41, 0, 0xA2, 0, 0, 0, 0]) + msf(sectors + 150)
    h[30:40] = bytes([0x41, 0, 0x01, 0, 0, 0, 0, 0x00, 0x02, 0x00])
    h[0x400:0x404] = bytes([0x6B, 0x48, 0x6E, 0x22])
    struct.pack_into("<II", h, 0x408, sectors, sectors)
    return bytes(h)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--opl", required=True, help="OPL drive root, e.g. L:")
    ap.add_argument("--bin", default=str(paths.OUT_BIN))
    ap.add_argument("--title", default="Chrono Trigger FL")
    a = ap.parse_args()
    size = os.path.getsize(a.bin)
    if size % RAW:
        sys.exit("%s: %d bytes is not whole 2352-byte sectors" % (a.bin, size))
    sectors = size // RAW
    root = a.opl.rstrip("/\\") + "/"
    vcd = os.path.join(root, "POPS", "%s.%s.VCD" % (GAME_ID, a.title))
    h = hashlib.sha1()
    with open(a.bin, "rb") as src, open(vcd, "wb") as dst:
        dst.write(vcd_header(sectors))
        while True:
            buf = src.read(16 << 20)
            if not buf:
                break
            h.update(buf)
            dst.write(buf)
    app = os.path.join(root, "APPS", a.title)
    os.makedirs(app, exist_ok=True)
    elf = "XX.%s.%s.ELF" % (GAME_ID, a.title)
    shutil.copyfile(os.path.join(root, "POPS", "POPSTARTER.ELF"), os.path.join(app, elf))
    with open(os.path.join(app, "title.cfg"), "w", newline="\n") as f:
        f.write("title=%s\nboot=%s\n" % (a.title, elf))
    print("%s: %d sectors, image SHA-1 %s" % (vcd, sectors, h.hexdigest()))
    print("%s/title.cfg -> %s" % (app, elf))


if __name__ == "__main__":
    main()
