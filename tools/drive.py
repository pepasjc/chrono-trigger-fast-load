"""Interactive-ish driver: run a command list from a state, shoot, save.

  python tools/drive.py IN_STATE OUT_STATE "down:30 left:20 cross ..." [--image cue]
Token: btn:frames (hold) | btn (tap) | wait:N | shot
Writes shots/d_NN.png after each token whose name ends in '!' or every shot.
"""
import sys, os, argparse
sys.path.insert(0, os.path.dirname(__file__))
from emu import Game

ap = argparse.ArgumentParser()
ap.add_argument("inp"); ap.add_argument("out"); ap.add_argument("cmds")
import paths
ap.add_argument("--image", default=str(paths.IMAGE))
a = ap.parse_args()
g = Game(a.image)
g.restore(open(a.inp, "rb").read())
k = 0
for tok in a.cmds.split():
    if tok == "shot":
        g.shot(f"d_{k:02d}"); k += 1; continue
    name, _, n = tok.partition(":")
    if name == "wait":
        g.step(int(n))
    elif n:
        g.step(int(n), hold=tuple(name.split("+")))
    else:
        g.press(name, 4, 16)
g.shot(f"d_{k:02d}")
open(a.out, "wb").write(g.state())
print("frames", g.frame, "shots", k + 1)
