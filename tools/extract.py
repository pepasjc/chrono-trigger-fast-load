"""Dump every non-movie file of a disc image into work/files/."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from disc import Disc
d = Disc(sys.argv[1])
os.makedirs('work/files', exist_ok=True)
for line in open('work/files.txt').read().splitlines()[1:]:
    p = line.split()[-1].strip('/')
    if p.endswith('.STR') or p.startswith('IMAI/MAP'):
        continue
    open('work/files/' + p.replace('/', '_'), 'wb').write(d.read_file(p))
