"""Project paths. Every tool imports these instead of building its own."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DISC = ROOT / "disc"          # original dump (not committed)
BUILD = ROOT / "build"        # patched output
WORK = ROOT / "work"          # scratch, memory cards for tests, savestates
RELEASE = ROOT / "release"
SHOTS = ROOT / "shots"        # emulator screenshots

SYSTEM = "psx"
IMAGE = DISC / "Final Fantasy Chronicles - Chrono Trigger (USA).cue"       # Redump SLUS-01363
IMAGE_BIN = DISC / "Final Fantasy Chronicles - Chrono Trigger (USA).bin"   # 547,470,336 bytes, SHA-1 7cc5ae691eeb92584d74db45be4d971bc6bb3366
OUT_BIN = BUILD / "chrono_fastload.bin"
OUT = BUILD / "chrono_fastload.cue"
SYMS = OUT_BIN.with_suffix(".syms.json")   # hook symbols written by build.py

IMAGE_JP = DISC / "Chrono Trigger (Japan).cue"                             # Redump SLPS-02430
IMAGE_JP_BIN = DISC / "Chrono Trigger (Japan).bin"                         # 610,367,520 bytes, SHA-1 af9a47c3aaf72581c1d57eb23b52b7124e47d429
OUT_JP_BIN = BUILD / "chrono_fastload_jp.bin"
OUT_JP = BUILD / "chrono_fastload_jp.cue"
SYMS_JP = OUT_JP_BIN.with_suffix(".syms.json")

# Memory cards the emulator tests boot from (local game data, not committed)
CARD_CATH = WORK / "mister_v03.mcd"   # 600 A.D. save next to the Cathedral
CARD_FULL = WORK / "card.mcd"         # late-game save, full party
SWAN8_OPT = WORK / "swan8.opt"        # SwanStation core options with 8 MB RAM
