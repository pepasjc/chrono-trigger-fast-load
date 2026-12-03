"""Headless emulator harness for Chrono Trigger (SLUS-01363) on pepa.emu.libretro.

    from emu import Game
    g = Game(paths.OUT, card=paths.CARD_CATH)    # Beetle PSX (mednafen_psx), 2 MB
    CORE=swanstation python tools/regress.py --8mb   # SwanStation with 8 MB RAM

Cores, BIOS and the cores folder come from pepa config (`uv run pepa doctor psx`).
CORE picks another core by name; SwanStation always runs with the 8 MB RAM expansion.
Run each image in its own process: cores keep state across loads.
"""
import os

from pepa.emu.libretro import Emu, BTN  # noqa: F401  (BTN re-exported for scripts)

import paths

ROOT = str(paths.ROOT)


class Game:
    def __init__(self, image, card=None):
        os.chdir(ROOT)
        os.makedirs("work/emu", exist_ok=True)
        os.makedirs("shots", exist_ok=True)
        core = os.environ.get("CORE")
        ram8 = core == "swanstation"
        self.emu = Emu(core, system=None if core else "psx", ram8=ram8, log=False)
        self.emu.load(str(image))
        if card:
            self.emu.load_card(str(card))
        self._ram_mask = (self.emu.mem_size(self.emu.ram_id) or 0x200000) - 1
        self.frame = 0

    # --- RAM ---
    def ram(self, addr, n): return self.emu.ram(addr, n)
    def poke(self, addr, data): self.emu.poke(addr, data)
    def u8(self, a): return self.emu.u8(a)
    def u16(self, a): return self.emu.u16(a)
    def u32(self, a): return self.emu.u32(a)

    # --- time / input ---
    def step(self, n=1, hold=()):
        self.emu.held = {BTN[b] if isinstance(b, str) else b for b in hold}
        for _ in range(n):
            self.emu.run()
            self.frame += 1

    def press(self, btn, hold_frames=4, after=20):
        self.step(hold_frames, hold=(btn,))
        self.step(after)

    def shot(self, name):
        self.emu.image().save(os.path.join(ROOT, "shots", name + ".png"))

    def state(self): return self.emu.state()
    def restore(self, blob): self.emu.restore(blob)
