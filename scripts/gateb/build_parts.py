"""Gate B — cut the independent part PNGs from the master + restore occluded areas.

Run after masks2.py.

Layer model
-----------
* ``cover`` : the pixels a part is drawn on (its alpha).
* ``paint`` : the pixels that really come from the master; every other pixel of
  ``cover`` is occluded by a part drawn in front and is restored by inpainting
  from the layer's own pixels.

Opaque base parts (background / hair_back / body / head / foreground) therefore
keep their full silhouette underneath the parts in front of them, which is what
makes the idle motion free of holes.  Only the strands (hair_side / hair_front)
and the eyes carry a real alpha edge.
"""
import json, os
import numpy as np, cv2
from PIL import Image
from scipy import ndimage as ndi

OUT_IMG = '/workspace/downloads/pkpilot0023-gate-b'
PARTS = 'public/parts'
os.makedirs(PARTS, exist_ok=True)

M1 = '/workspace/downloads/pkpilot0023-gate-b/master-candidate.png'
MASTER2 = 'assets/wo-0002/master/original.png'
PLATE = '/workspace/downloads/pkpilot0023-gate-b/bg-from-master.png'

im1 = np.asarray(Image.open(M1).convert('RGB'))
h1, w1 = im1.shape[:2]
mas = np.load('scripts/gateb/masks2.npz')
S = 1639 / 1122
H2, W2 = 2048, 1639
plate = np.asarray(Image.open(PLATE).convert('RGB'))


def grow(m, px):
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (px * 2 + 1, px * 2 + 1))
    return cv2.dilate(m.astype(np.uint8), k).astype(bool)


def shrink(m, px):
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (px * 2 + 1, px * 2 + 1))
    return cv2.erode(m.astype(np.uint8), k).astype(bool)


def fill_holes(m):
    ff = m.astype(np.uint8) * 255
    ff2 = ff.copy()
    cv2.floodFill(ff2, np.zeros((h1 + 2, w1 + 2), np.uint8), (0, 0), 255)
    return (ff | cv2.bitwise_not(ff2)) > 0


eyes = mas['eyes']
hands = mas['hands']
fg = mas['fg'] & ~shrink(hands, 2)          # the counter overlaps the hand edge by 2px
hair_front = mas['hair_front'] & ~eyes
hair_side = mas['hair_side'] & ~eyes
hair_soft = mas['hair_soft']

bgdiff = cv2.GaussianBlur(np.abs(im1.astype(np.float32) - plate.astype(np.float32)).mean(axis=2), (0, 0), 2.0)
likely_bg = bgdiff < 10.0

# ---------------------------------------------------------------- head
# the face is opaque underneath the fringe: the strands sit on skin, so the skin
# behind them is restored (inpaint) and stays visible when the fringe sways
face_cov = mas['face_zone'] & ~mas['fg']
head_hair = mas['hair_bin'] & ~hair_front & ~hair_side
_hh = fill_holes(mas['hair_bin'] & mas['head_zone']) | ((mas['hair_bin'] | ((im1[..., 2].astype(int) - im1[..., 1].astype(int) > 3) &
        (im1.max(axis=2) < 78))) & mas['head_zone'])
head_cover = (face_cov & ~mas['phones']) | _hh
head_paint = ((mas['face'] | (fill_holes(mas['face']) & face_cov)) & ~hair_front & ~hair_side & ~mas['eyes']) | head_hair

# ---------------------------------------------------------------- body (incl. hands, headphones)
body_paint = mas['body'] & ~(hair_front | hair_side | head_cover | fg | eyes)
body_paint = body_paint | hands
body_cover = (mas['torso_poly'] & ~mas['fg']) | hands     # full torso: opaque under hair/head/glass
body_cover = fill_holes(body_cover) | hands
body_cover = body_cover & ~fg                              # the counter is a part of its own
body_cover = body_cover | hands

# ---------------------------------------------------------------- hair back
hair_back_cover = fill_holes(mas['hair_back'])
hair_back_paint = mas['hair_bin'] & hair_back_cover

# ---------------------------------------------------------------- foreground
fg_cover = fg

# ---------------------------------------------------------------- eyes
eye_cover = eyes

imgs = {'open': im1}


def eye_patch(state):
    aligned = cv2.imread(f'scripts/gateb/face_{state}_aligned.png')[:, :, ::-1].astype(np.float32)
    a = cv2.resize(aligned, (310, 260), interpolation=cv2.INTER_AREA)
    face = im1[280:540, 430:740].astype(np.float32)
    diff = cv2.GaussianBlur((face - a).mean(axis=2), (0, 0), 14)
    out = im1.astype(np.float32).copy()
    out[280:540, 430:740] = np.clip(a + diff[..., None], 0, 255)
    return np.clip(out, 0, 255).astype(np.uint8)


imgs['half'] = eye_patch('half')
imgs['closed'] = eye_patch('closed')

LAYERS = [
    # name, cover, paint, z, alpha mode, inpaint radius
    ('background', None, None, 0, 'solid', 0),
    ('hair_back', hair_back_cover, hair_back_paint, 1, 'hair', 12),
    ('body', body_cover, body_paint, 2, 'solid', 10),
    ('head', head_cover, head_paint, 3, 'head', 6),
    ('hair_side', hair_side, hair_side, 5, 'hair', 3),
    ('hair_front', hair_front, hair_front, 6, 'hair', 3),
    ('foreground', fg_cover, fg_cover, 7, 'solid', 10),
]


def nearest_from(rgb, src):
    idx = ndi.distance_transform_edt(~src, return_distances=False, return_indices=True)
    return rgb[idx[0], idx[1]]


def alpha_for(cover, mode):
    blur = cv2.GaussianBlur(cover.astype(np.float32), (0, 0), 0.8)
    solid = shrink(cover, 1).astype(np.float32)
    a = np.maximum(blur, solid)
    if mode == 'head':
        a = np.maximum(a, np.where(cover, np.clip(hair_soft * 0.9, 0, 1), 0.0))
    if mode == 'hair':
        a = np.maximum(a, np.where(cover, np.clip(hair_soft * 0.9, 0, 1), 0.0))
    return np.clip(a, 0, 1)


def render(name, cover, paint, radius, mode, front_alpha=None):
    if mode == 'solid' and name == 'background':
        free = ~grow(mas['body_sil'] | fg | hair_side | hair_front | head_cover | hair_back_cover, 3)
        feath = cv2.GaussianBlur((~free).astype(np.float32), (0, 0), 3.0)[..., None]
        content = np.clip(plate * feath + im1 * (1 - feath), 0, 255).astype(np.uint8)
        a1 = np.ones((h1, w1), np.float32)
    else:
        if front_alpha is not None:
            paint = paint | (cover & (front_alpha < 0.9))
        holes = cover & ~paint
        content = im1.copy()
        if holes.any():
            # restore occluded areas from the layer's own pixels (Voronoi fill),
            # then soften the fill so no hard seams stay inside the part
            if name in ('body', 'hair_back', 'foreground'):
                # large occluded areas: diffuse fill reads as cloth / hair mass
                r = 24 if name == 'hair_back' else 16
                content = cv2.inpaint(im1, (holes.astype(np.uint8) * 255), r, cv2.INPAINT_TELEA)
                soft = cv2.GaussianBlur(content, (0, 0), 2.0)
                content[holes] = (0.6 * content[holes] + 0.4 * soft[holes]).astype(np.uint8)
            else:
                fill = nearest_from(im1, paint if paint.any() else cover)
                content[holes] = fill[holes]
                soft = cv2.GaussianBlur(content, (0, 0), 3.0)
                content[holes] = (0.45 * content[holes] + 0.55 * soft[holes]).astype(np.uint8)
        a1 = alpha_for(cover, mode)
    ys, xs = np.where(a1 > 0.02)
    if len(xs) == 0:
        raise SystemExit(f'empty layer {name}')
    x0, x1 = max(0, int(xs.min()) - 2), min(w1, int(xs.max()) + 3)
    y0, y1 = max(0, int(ys.min()) - 2), min(h1, int(ys.max()) + 3)
    rgb_c = content[y0:y1, x0:x1].astype(np.float32)
    a_c = a1[y0:y1, x0:x1]
    for _ in range(6):                      # colour bleed into transparent texels
        known = a_c > 0.02
        if known.all():
            break
        k = known.astype(np.float32)
        acc = np.zeros_like(rgb_c); wsum = np.zeros_like(k)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0:
                    continue
                acc += np.roll(np.roll(rgb_c, dy, 0), dx, 1) * (np.roll(np.roll(k, dy, 0), dx, 1))[..., None]
                wsum += np.roll(np.roll(k, dy, 0), dx, 1)
        new = (~known) & (wsum > 0)
        rgb_c[new] = acc[new] / wsum[new][..., None]
    rgba = np.dstack([np.clip(rgb_c, 0, 255), a_c * 255]).astype(np.uint8)
    big = cv2.resize(rgba, (int(round(rgba.shape[1] * S)), int(round(rgba.shape[0] * S))),
                     interpolation=cv2.INTER_LANCZOS4)
    Image.fromarray(big, 'RGBA').save(f'{PARTS}/{name}.png')
    rect = [int(round(x0 * S)), int(round(y0 * S)), big.shape[1], big.shape[0]]
    print(f'{name:12s} rect={rect} alpha>0.5={float((a_c>0.5).mean()):.2f}')
    return rect


manifest = {'meta': {'work_order': 'WO-0002', 'gate': 'B', 'master': 'master/original.png',
                     'master_size': [W2, H2], 'source': 'concept-dimensional-tavern-b.png',
                     'commit_author': 'HD2 <chunxiang2022@gmail.com>'},
            'stage': {'w': W2, 'h': H2}, 'layers': [], 'eyeStates': {},
            'crownY': 150 * S, 'pivots': {}}

alphas = {}
for name, cover, paint, z, mode, radius in LAYERS:
    if name in ('background',):
        continue
    alphas[name] = alpha_for(cover, mode)
alphas['eyes'] = alpha_for(eye_cover, 'solid')

for name, cover, paint, z, mode, radius in LAYERS:
    if name == 'background':
        rect = render(name, cover, paint, radius, mode)
    else:
        above = [alphas[n] for n, c, p, zz, m, r in LAYERS if zz > z]
        if z < 4:
            above.append(alphas['eyes'])
        fa = np.max(np.stack(above), axis=0) if above else np.zeros((h1, w1), np.float32)
        rect = render(name, cover, paint, radius, mode, fa)
    manifest['layers'].append({'name': name, 'src': f'parts/{name}.png', 'rect': rect,
                               'z': z, 'sway': {'hair_side': 1.0, 'hair_front': 0.75,
                                                'hair_back': 0.45, 'head': 0.08}.get(name, 0.0)})

# eyes -------------------------------------------------------------------
eye_alpha = alpha_for(eye_cover, 'solid')
ys, xs = np.where(eye_alpha > 0.02)
x0, x1 = int(xs.min()) - 22, int(xs.max()) + 22
y0, y1 = int(ys.min()) - 16, int(ys.max()) + 16
eye_rect = None
for state in ('open', 'half', 'closed'):
    rgb_c = imgs[state][y0:y1, x0:x1].astype(np.float32)
    a_c = eye_alpha[y0:y1, x0:x1]
    rgba = np.dstack([rgb_c, a_c * 255]).astype(np.uint8)
    big = cv2.resize(rgba, (int(round(rgba.shape[1] * S)), int(round(rgba.shape[0] * S))),
                     interpolation=cv2.INTER_LANCZOS4)
    Image.fromarray(big, 'RGBA').save(f'{PARTS}/eyes_{state}.png')
    eye_rect = [int(round(x0 * S)), int(round(y0 * S)), big.shape[1], big.shape[0]]
manifest['layers'].append({'name': 'eyes', 'src': 'parts/eyes_open.png', 'rect': eye_rect,
                           'z': 4, 'sway': 0.0,
                           'states': {s: f'parts/eyes_{s}.png' for s in ('open', 'half', 'closed')}})
manifest['eyeStates'] = {'open': 'eyes_open', 'half': 'eyes_half', 'closed': 'eyes_closed'}
manifest['layers'].sort(key=lambda l: l['z'])
manifest['pivots'] = {'neck': [int(560 * S), int(600 * S)],
                      'chest': [int(560 * S), int(820 * S)],
                      'crown': [int(560 * S), int(150 * S)]}

with open(f'{PARTS}/manifest.json', 'w') as f:
    json.dump(manifest, f, indent=1, ensure_ascii=False)

# ---------------------------------------------------------------- PIL composite check
canvas = np.zeros((h1, w1, 4), np.float32)


def composite(state='open'):
    cv = np.zeros((h1, w1, 4), np.float32)
    for layer in manifest['layers']:
        src = layer['states'][state] if layer['name'] == 'eyes' else layer['src']
        p = np.asarray(Image.open(f'{PARTS}/{os.path.basename(src)}')).astype(np.float32) / 255.0
        sm = cv2.resize(p, (int(round(p.shape[1] / S)), int(round(p.shape[0] / S))),
                        interpolation=cv2.INTER_AREA)
        rx, ry = int(round(layer['rect'][0] / S)), int(round(layer['rect'][1] / S))
        h, w = sm.shape[:2]
        roi = cv[ry:ry + h, rx:rx + w]
        al = sm[..., 3:4]
        roi[..., :3] = roi[..., :3] * (1 - al) + sm[..., :3] * al
        roi[..., 3:4] = roi[..., 3:4] * (1 - al) + al
    return np.clip(cv[..., :3] * 255, 0, 255).astype(np.uint8)


comp = composite('open')
Image.fromarray(comp).save(f'{OUT_IMG}/check-composite-pil.png')
diff = np.abs(comp.astype(np.int16) - im1.astype(np.int16)).mean(axis=2)
charm = cv2.dilate((mas['body_sil'] | fg).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
print('mean diff inside figure:', round(float(diff[charm].mean()), 2),
      'outside:', round(float(diff[~charm].mean()), 2),
      'p99 inside:', round(float(np.percentile(diff[charm], 99)), 1))
hm = np.clip(diff * 5, 0, 255).astype(np.uint8)
Image.fromarray(cv2.applyColorMap(hm, cv2.COLORMAP_JET)[:, :, ::-1]).save(f'{OUT_IMG}/check-diff-heat.png')
for st in ('half', 'closed'):
    Image.fromarray(composite(st)).save(f'{OUT_IMG}/check-composite-{st}.png')
print('done')
