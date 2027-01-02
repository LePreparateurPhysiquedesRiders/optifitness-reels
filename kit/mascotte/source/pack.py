#!/usr/bin/env python3
"""Range les rendus de la mascotte en planches WebP (une par exercice) + catalogue JSON."""
import os, json, glob, sys
from PIL import Image
SRC, DST = sys.argv[1], sys.argv[2]
H = int(sys.argv[3]) if len(sys.argv) > 3 else 560   # usage : pack.py OUT_DIR DST [H] [catalog.json]
os.makedirs(DST, exist_ok=True)
cat = json.load(open(sys.argv[4] if len(sys.argv) > 4 else "/root/lib/catalog.json"))
out = []
for e in cat:
    fs = sorted(glob.glob(f"{SRC}/{e['id']}/f_*.png"))
    if not fs: print("manque", e["id"]); continue
    ims = [Image.open(f).convert("RGBA") for f in fs]
    boxes = [im.split()[3].point(lambda v: 255 if v > 16 else 0).getbbox() for im in ims]
    b = (min(x[0] for x in boxes), min(x[1] for x in boxes), max(x[2] for x in boxes), max(x[3] for x in boxes))
    ims = [im.crop(b) for im in ims]
    s = min(1.0, H / ims[0].height) if ims[0].height > H else 1.0
    if ims[0].width * s > 900: s = 900 / ims[0].width
    ims = [im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS) for im in ims]
    w, h = ims[0].size
    cols = min(len(ims), 16200 // w)          # planche en grille : un WebP fait 16 383 px de large au maximum
    sheet = Image.new("RGBA", (w * cols, h * -(-len(ims) // cols)), (0, 0, 0, 0))
    for i, im in enumerate(ims): sheet.paste(im, (i % cols * w, i // cols * h))
    sheet.save(f"{DST}/{e['id']}.webp", quality=88, method=4)
    out.append({**e, "frames": len(ims), "cols": cols, "w": w, "h": h, "file": f"{e['id']}.webp"})
json.dump(out, open(f"{DST}/catalogue.json", "w"), ensure_ascii=False, indent=1)
print(len(out), "exercices rangés")
