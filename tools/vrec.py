"""60 fps lossless video + 44.1 kHz stereo WAV recorder built on tools/emu.py (Beetle PSX / SwanStation).

Writes FFV1 lossless MKV segments (splitting if native resolution changes) + audio.wav + take.json
matching the exact structure used in C:\\playground\\xvsf\\work\\trailer\\scripts\\rec.py.
"""
import ctypes as C
import json
import os
import subprocess
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from emu import Game, BTN  # noqa: E402


class RecGame(Game):
    def __init__(self, image, card=None):
        super().__init__(image, card=card)
        self.rec = None
        self._abuf = []

        def batch(d, n):
            if self.rec is not None and n:
                self._abuf.append(C.string_at(C.c_void_p(d), n * 4))
            return n

        self._acb = C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)(batch)
        self.emu.core.retro_set_audio_sample_batch(self._acb)

    def start(self, out_dir):
        os.makedirs(out_dir, exist_ok=True)
        self.rec = dict(dir=out_dir, segs=[], proc=None, size=None, n=0, marks={})
        self._abuf = []
        self._wav = wave.open(os.path.join(out_dir, "audio.wav"), "wb")
        self._wav.setnchannels(2)
        self._wav.setsampwidth(2)
        self._wav.setframerate(44100)

    def mark(self, name):
        if self.rec is not None:
            self.rec["marks"][name] = self.rec["n"]
            print(f"  mark {name} = {self.rec['n']}", flush=True)

    def _newseg(self, w, h):
        r = self.rec
        if r["proc"]:
            r["proc"].stdin.close()
            r["proc"].wait()
        fn = "seg%03d_%dx%d.mkv" % (len(r["segs"]), w, h)
        r["proc"] = subprocess.Popen(
            [
                "ffmpeg", "-loglevel", "error", "-y",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "60",
                "-i", "-", "-c:v", "ffv1", "-level", "3", "-threads", "4",
                os.path.join(r["dir"], fn),
            ],
            stdin=subprocess.PIPE,
        )
        r["segs"].append(dict(file=fn, w=w, h=h, start=r["n"], n=0))
        r["size"] = (w, h)

    def _capture(self):
        r = self.rec
        if self.emu.frame is None:
            self._abuf = []
            return
        im = self.emu.image()
        a = np.asarray(im, dtype=np.uint8)
        h, w = a.shape[:2]
        if (w, h) != r["size"]:
            self._newseg(w, h)
        r["proc"].stdin.write(a.tobytes())
        r["segs"][-1]["n"] += 1
        r["n"] += 1
        if self._abuf:
            self._wav.writeframes(b"".join(self._abuf))
            self._abuf = []

    def stop(self):
        r = self.rec
        if not r:
            return
        if r["proc"]:
            r["proc"].stdin.close()
            r["proc"].wait()
        self._wav.close()
        meta = dict(segs=r["segs"], frames=r["n"], marks=r["marks"])
        with open(os.path.join(r["dir"], "take.json"), "w") as f:
            json.dump(meta, f, indent=1)
        print("take", r["dir"], r["n"], "frames", [(s["w"], s["h"], s["n"]) for s in r["segs"]], flush=True)
        self.rec = None

    def step(self, n=1, hold=()):
        self.emu.held = {BTN[b] if isinstance(b, str) else b for b in hold}
        for _ in range(n):
            self.emu.run()
            self.frame += 1
            if self.rec is not None:
                self._capture()
