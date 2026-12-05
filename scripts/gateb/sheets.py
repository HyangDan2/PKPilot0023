"""Gate B — deliverable sheets: parts grid and original-vs-composite comparison."""
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = '/workspace/downloads/pkpilot0023-gate-b'
S = 1639 / 1122
man = json.load(open('public/parts/manifest.json'))
master = Image.open('assets/wo-0002/master/original.png').convert('RGB')

# ---------------------------------------------------------------- parts grid
order = ['background', 'hair_back', 'body', 'head', 'hair_side', 'hair_front', 'eyes_open', 'foreground']
cell_w, thumb_h, pad, label_h = 430, 540, 16, 46
cols = 4
rows = 2
W = cols * (cell_w + pad) + pad
H = rows * (thumb_h + label_h + pad) + pad + 54


def checker(w, h, size=18, a=(58, 52, 66), b=(44, 39, 52)):
    tile = np.zeros((h, w, 3), np.uint8)
    yy, xx = np.mgrid[0:h, 0:w]
    m = (((yy // size) + (xx // size)) % 2).astype(bool)
    tile[:] = a
    tile[m] = b
    return Image.fromarray(tile)


sheet = Image.new('RGB', (W, H), (16, 13, 22))
d = ImageDraw.Draw(sheet)
d.text((pad, 16), 'PKPilot0023 · WO-0002 Gate B — parts (checkerboard = transparent)', fill=(232, 227, 242))
try:
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 17)
    font_b = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 19)
except Exception:
    font = font_b = ImageFont.load_default()

for i, name in enumerate(order):
    im = Image.open(f'public/parts/{name}.png').convert('RGBA')
    scale = min((cell_w - 12) / im.width, (thumb_h - 12) / im.height)
    tw, th = max(1, int(im.width * scale)), max(1, int(im.height * scale))
    th_im = im.resize((tw, th), Image.LANCZOS)
    cx = pad + (i % cols) * (cell_w + pad)
    cy = 54 + pad + (i // cols) * (thumb_h + label_h + pad)
    bg = checker(cell_w, thumb_h)
    bg.paste(th_im, ((cell_w - tw) // 2, (thumb_h - th) // 2), th_im)
    sheet.paste(bg, (cx, cy))
    d.text((cx + 4, cy + thumb_h + 4), name.replace('_', '_') + '.png', font=font_b, fill=(236, 230, 246))
    d.text((cx + 4, cy + thumb_h + 27), f'{im.width}×{im.height}px · alpha {np.asarray(im)[..., 3].mean() / 255:.0%}',
           font=font, fill=(150, 143, 166))
sheet.save(f'{OUT}/parts-grid.png')
print('parts-grid.png', sheet.size)

# ---------------------------------------------------------------- original vs composite
comp = Image.open(f'{OUT}/check-composite-pil.png').convert('RGB').resize(master.size, Image.LANCZOS)
tw = 760
th = int(tw * master.height / master.width)
a = master.resize((tw, th), Image.LANCZOS)
b = comp.resize((tw, th), Image.LANCZOS)
diff = Image.fromarray(np.clip(np.abs(np.asarray(a).astype(np.int16) - np.asarray(b).astype(np.int16)).mean(axis=2) * 6, 0, 255).astype(np.uint8)).convert('RGB')
W2 = tw * 3 + 4 * 18
H2 = th + 92
sheet2 = Image.new('RGB', (W2, H2), (16, 13, 22))
d2 = ImageDraw.Draw(sheet2)
d2.text((18, 22), 'PKPilot0023 · WO-0002 Gate B — Original vs Composite (1639×2048 master)', fill=(232, 227, 242), font=font_b)
d2.text((18, 50), 'parts are cut from one master, so the still composite must land on the original; difference is ×6 amplified', fill=(150, 143, 166), font=font)
for i, (img, label) in enumerate([(a, 'Original (master)'), (b, 'Composite (8 parts)'), (diff, 'Difference ×6')]):
    x = 18 + i * (tw + 18)
    sheet2.paste(img, (x, 78))
    d2.text((x + 4, 78 + th + 4), label, fill=(236, 230, 246), font=font)
sheet2.save(f'{OUT}/original-vs-composite.png')
print('original-vs-composite.png', sheet2.size)
