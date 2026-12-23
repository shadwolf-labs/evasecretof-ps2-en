"""Contact sheet of screenshots: sheet.py OUT.jpg A.png B.png ... (needs Pillow; run without -I)."""
import sys
from PIL import Image
fs = sys.argv[2:]
ims = [Image.open(f).convert("RGB").resize((400, 300)) for f in fs]
W = Image.new("RGB", (400 * 4, 300 * ((len(ims) + 3) // 4)))
for i, im in enumerate(ims):
    W.paste(im, ((i % 4) * 400, (i // 4) * 300))
W.save(sys.argv[1])
