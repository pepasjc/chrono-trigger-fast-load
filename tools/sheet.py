"""Contact sheet: python tools/sheet.py out.png in1.png in2.png ... (4 columns)"""
import sys
from PIL import Image
fs = sys.argv[2:]
ims = [Image.open(f).convert('RGB').resize((320, 240)) for f in fs]
s = Image.new('RGB', (320 * 4, 240 * ((len(ims) + 3) // 4)))
for i, im in enumerate(ims):
    s.paste(im, ((i % 4) * 320, (i // 4) * 240))
s.save(sys.argv[1])
