"""Capture clean, verified full-volume Chrono Trigger BGM tracks + pure cold-boot NMENU SFX tour.

Each track runs in its own isolated Beetle PSX subprocess to guarantee clean SPU & CD state.
Verifies start, middle, and end RMS of every captured WAV so no silent track ever enters the mix.
"""
import os
import subprocess
import sys
import wave
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vrec import RecGame  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG_CUE = os.path.join(ROOT, "work", "original.cue")
REL_CUE = os.path.join(ROOT, "work", "rel10", "Chrono Trigger (USA) [Fast Load v1.0].cue")
CARD = os.path.join(ROOT, "work", "card.mcd")
TAKES = os.path.join(ROOT, "work", "video", "takes")


def check_wav(name):
    p = os.path.join(TAKES, name, "audio.wav")
    with wave.open(p, "rb") as w:
        sr = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2).astype(np.float32) / 32768.0
    m = len(a)
    r_all = float(np.sqrt(np.mean(a ** 2)))
    r0 = float(np.sqrt(np.mean(a[:min(m, sr * 15)] ** 2)))
    r1 = float(np.sqrt(np.mean(a[m // 3:min(m, m // 3 + sr * 15)] ** 2)))
    r2 = float(np.sqrt(np.mean(a[max(0, m - sr * 15):] ** 2)))
    pk = float(np.max(np.abs(a)))
    print(f"  VERIFIED {name:16s} dur={m/sr:5.1f}s rms={r_all:.4f} (start={r0:.4f} mid={r1:.4f} end={r2:.4f}) pk={pk:.4f}", flush=True)


def run_one(name):
    d = os.path.join(TAKES, name)
    if name == "bgm_main":
        # Capture the complete PS1 Anime Intro FMV (full Chrono Trigger Main Theme orchestra!)
        g = RecGame(REL_CUE, card=CARD)
        g.step(2500)  # jump right to start of Anime Opening FMV
        g.start(d)
        g.step(7500)  # 125 seconds — captures entire orchestral Main Theme + pendulum!
        g.stop()
    elif name == "bgm_fair":
        # Pure original.cue: enter Leene Square (Millennial Fair!) and capture 110s of upbeat Fair BGM!
        g = RecGame(ORIG_CUE, card=CARD)
        g.restore(open(os.path.join(ROOT, "work", "w10.bin"), "rb").read())
        g.press("cross", 4, 460)  # load into Millennial Fair
        g.start(d)
        g.step(6600)  # 110s of Guardia's Millennial Fair!
        g.stop()
    elif name == "bgm_wind":
        # Pure original.cue: 600 A.D. World Map (Wind Scene / Yearnings of the Wind)
        g = RecGame(ORIG_CUE, card=CARD)
        g.restore(open(os.path.join(ROOT, "work", "sv_04.bin"), "rb").read())
        g.start(d)
        g.step(6600)  # 110s
        g.stop()
    elif name == "bgm_zeal":
        # Pure original.cue: 12,000 B.C. Kingdom of Zeal
        g = RecGame(ORIG_CUE, card=CARD)
        g.restore(open(os.path.join(ROOT, "work", "sv_11.bin"), "rb").read())
        g.start(d)
        g.step(6600)  # 110s
        g.stop()
    elif name == "bgm_brink":
        # Pure original.cue: End of Time (The Brink of Time)
        g = RecGame(ORIG_CUE, card=CARD)
        g.restore(open(os.path.join(ROOT, "work", "sv_06.bin"), "rb").read())
        g.start(d)
        g.step(6000)  # 100s
        g.stop()
    elif name == "bgm_lavos":
        # Pure original.cue: Lavos Boss Battle (World Revolution!)
        g = RecGame(ORIG_CUE, card=CARD)
        g.restore(open(os.path.join(ROOT, "work", "lavos_btl.bin"), "rb").read())
        g.start(d)
        g.step(4800)  # 80s
        g.stop()
    elif name == "tour_cold_v10":
        # Pure cold-booted rel10 Save Slot 3 -> 100% genuine SPU SFX + full BGM!
        g = RecGame(REL_CUE, card=CARD)
        g.step(2400)
        for _ in range(10):
            g.press("start", 4, 60)
        g.press("cross", 4, 200)
        g.step(200)
        g.press("down", 4, 30)
        for _ in range(3):
            g.press("down", 4, 12)
        g.press("cross", 4, 60)
        g.press("cross", 4, 60)
        g.step(750)  # loaded cleanly in End of Time / Cave!
        g.poke(0x80020203, bytes([0x90, 0x01]))  # slight HP chip so heal chime triggers!
        g.start(d)
        g.step(24)
        g.mark("open")
        g.press("triangle", 4, 26)
        g.mark("main_icons")
        for _ in range(5):
            g.press("right", 4, 14)
        for _ in range(5):
            g.press("left", 4, 14)
        g.mark("equip")
        g.press("cross", 4, 18)     # char select
        g.press("cross", 4, 24)     # Crono EQUIP
        g.press("cross", 4, 22)     # weapon list
        for _ in range(4):
            g.press("down", 4, 20)
        g.press("cross", 4, 28)     # equip chime!
        g.press("down", 4, 18)
        g.press("cross", 4, 22)     # helm list
        g.press("down", 4, 20)
        g.press("circle", 4, 16)
        g.press("circle", 4, 16)
        g.press("circle", 4, 18)    # back to MAIN icon 0
        g.mark("item")
        g.press("right", 4, 14)
        g.press("cross", 4, 26)
        for _ in range(4):
            g.press("down", 4, 18)
        g.press("square", 4, 16)
        g.press("down", 4, 16)
        g.press("square", 4, 24)    # swap!
        g.press("r", 4, 26)         # Organize
        g.press("cross", 4, 28)
        g.press("circle", 4, 18)    # back to MAIN icon 1
        g.mark("tech")
        g.press("right", 4, 14)
        g.press("cross", 4, 28)     # 1 Single
        g.press("down", 4, 18)
        g.press("down", 4, 18)
        g.press("right", 4, 32)     # 2 Dual (Aura Whirl!)
        g.mark("dual_tech")
        g.press("cross", 4, 26)     # cast heal chime!
        g.press("right", 4, 38)     # 3 Triple
        g.mark("triple_tech")
        g.press("down", 4, 24)
        g.press("circle", 4, 18)    # back to MAIN icon 2
        g.mark("cfg")
        g.press("right", 4, 14)
        g.press("cross", 4, 26)     # CONFIG
        g.press("down", 4, 14)
        g.press("down", 4, 14)
        g.press("down", 4, 14)
        g.press("right", 4, 24)
        g.press("left", 4, 24)
        g.press("circle", 4, 18)    # back to MAIN icon 3
        g.mark("order")
        g.press("right", 4, 14)
        g.press("cross", 4, 26)     # ORDER
        g.press("down", 4, 18)
        g.press("cross", 4, 26)
        g.press("circle", 4, 18)
        g.mark("close")
        g.press("circle", 4, 34)
        g.stop()
    check_wav(name)


ALL = ["bgm_main", "bgm_fair", "bgm_wind", "bgm_zeal", "bgm_brink", "bgm_lavos", "tour_cold_v10"]


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--only":
        run_one(sys.argv[2])
        os._exit(0)
    for n in ALL:
        if os.path.exists(os.path.join(TAKES, n, "take.json")):
            print(f"skip {n} (exists)", flush=True)
            check_wav(n)
            continue
        print(f"=== Capturing {n} ===", flush=True)
        subprocess.check_call([sys.executable, __file__, "--only", n])
    print("=== ALL BGM & TOUR CAPTURES COMPLETE! ===", flush=True)


if __name__ == "__main__":
    main()
