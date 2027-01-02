#!/usr/bin/env python3
"""Turn Chunhyang's v2 full-body green-screen art into assets/characters/chunhyang/idle/images.

usage: build_chunhyang.py            (needs pillow, numpy, scipy)
Reads  sources/chunhyang/art.json and the pictures it marks as part or both.
Writes assets/characters/chunhyang/idle/images/*.png and updates manifest.json rects in place.
Never overwrites sources/chunhyang/key_idle.png or key_idle_v2.png.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as nd

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'sources/chunhyang'
ART = {}
for item in sorted(json.loads((SRC / 'art.json').read_text())['art'], key=lambda i: i['use'] != 'reference'):
    if item.get('set', 'idle') != 'idle':
        continue
    fn = Path(item['file']).name
    if fn == 'key_idle_v2.png':
        ART['v2_ref'] = item
    elif fn == 'v2_torso.png':
        ART['torso'] = item
    elif fn == 'v2_arms.png':
        ART['arms'] = item
    elif fn.startswith('head_blank'):
        ART['11'] = item
    else:
        ART[fn.split('_')[0]] = item

OUT = ROOT / 'assets/characters/chunhyang/idle'
W, H = 1664, 2496
PAD = 6
HEM_SHADE = np.array([0.08, 0.10, 0.12], np.float32)

ALIGN = {
    '01': (0.62, 132, -288, 0.0),
    'torso': (1.02, 4, -92, 0.0),
    '14': (0.99, 0, 4, 0.0),
}


def load(name):
    item = ART[name]
    if item['use'] not in ('part', 'both'):
        raise SystemExit(f"{item['file']} is marked {item['use']} in art.json, so it cannot become an engine layer")
    image = Image.open(SRC / item['file']).convert('RGB')
    if 'crop' in item:
        x, y, w, h = item['crop']
        if image.size != (w, h):
            image = image.resize((w, h), Image.LANCZOS)
        full = Image.new('RGB', (W, H), (0, 255, 0))
        full.paste(image, (x, y))
        return np.array(full).astype(np.float32)
    if image.size != (W, H):
        image = image.resize((W, H), Image.LANCZOS)
    return np.array(image).astype(np.float32)


def key(rgb, sparkle=True):
    """Green screen to colour and alpha, removing the lower-right generator `sparkle` mark."""
    r, g, b = np.moveaxis(rgb, -1, 0)
    top = np.maximum(r, b)
    alpha = 1 - np.clip((g - top - 14) / 206, 0, 1)
    if sparkle:
        alpha[2200:, 1350:] = 0
    alpha[alpha < 0.06] = 0
    colour = rgb.copy()
    colour[..., 1] = np.minimum(g, top)
    solid = nd.binary_erosion(alpha > 0.96)
    if solid.any():
        near, (iy, ix) = nd.distance_transform_edt(~solid, return_indices=True)
        edge = np.clip((0.96 - alpha) / 0.5, 0, 1) * (near < 7)
        colour = colour + (colour[iy, ix] - colour) * edge[..., None]
    return colour, alpha


def place(part, scale, dx, dy, angle=0.0):
    if scale == 1.0 and dx == 0 and dy == 0 and angle == 0.0:
        return part
    colour, alpha = part
    ys, xs = np.where(alpha > 0.05)
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
    rgba = np.dstack([colour[y0:y1, x0:x1], alpha[y0:y1, x0:x1] * 255]).clip(0, 255).round().astype(np.uint8)
    nw = max(1, int(round((x1 - x0) * scale)))
    nh = max(1, int(round((y1 - y0) * scale)))
    resized = Image.fromarray(rgba, 'RGBA').resize((nw, nh), Image.LANCZOS)
    if angle != 0.0:
        resized = resized.rotate(angle, resample=Image.BICUBIC, expand=True)
        nw, nh = resized.size
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    nx0 = int(round(cx - nw / 2.0 + dx))
    ny0 = int(round(cy - nh / 2.0 + dy))
    canvas = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    canvas.paste(resized, (nx0, ny0))
    arr = np.array(canvas, dtype=np.float32)
    return arr[..., :3], arr[..., 3] / 255.0


def skin(part):
    colour, alpha = part
    r, g, b = np.moveaxis(colour, -1, 0)
    dark = np.clip((190 - r) / 60, 0, 1)
    out = colour.copy()
    out[..., 1] = g + (np.minimum(g, 0.45 * r + 0.55 * b) - g) * dark
    return out, alpha


def dark_cloth(part):
    colour, alpha = part
    r, g, b = np.moveaxis(colour, -1, 0)
    out = colour.copy()
    out[..., 1] = np.minimum(g, 0.55 * r + 0.45 * b + 6)
    return out, alpha


def region(points, blur=1.5):
    mask = Image.new('L', (W, H))
    ImageDraw.Draw(mask).polygon(points, fill=255)
    return np.array(mask.filter(ImageFilter.GaussianBlur(blur))).astype(np.float32) / 255.0


def ellipse(x, y, rx, ry, blur=2):
    mask = Image.new('L', (W, H))
    ImageDraw.Draw(mask).ellipse([x - rx, y - ry, x + rx, y + ry], fill=255)
    return np.array(mask.filter(ImageFilter.GaussianBlur(blur))).astype(np.float32) / 255.0


def face_diff(full_rgb, blank_rgb, roi_mask, inner_head_alpha, thr=10.0, span=16.0):
    diff = np.abs(full_rgb - blank_rgb).max(axis=-1)
    a = np.clip((diff - thr) / span, 0.0, 1.0)
    a = nd.gaussian_filter(nd.maximum_filter(a, 2), 0.6)
    return full_rgb, np.clip(a * roi_mask * inner_head_alpha, 0.0, 1.0)


def split_arms(part):
    col, alp = skin(part)
    labels, _ = nd.label(alp > 0.1)
    sizes = np.bincount(labels.ravel())
    out = {}
    for lbl in np.argsort(sizes[1:])[::-1][:2] + 1:
        near = nd.binary_dilation(labels == lbl, iterations=3)
        cx = np.where(near)[1].mean()
        out['left' if cx < 835 else 'right'] = (col, alp * near)
    return out['left'], out['right']


SLIT = [(999, 1190), (962, 1318), (956, 1350), (1016, 1350), (1012, 1270), (1005, 1215)]


def thighs(v2_ref_part, slit_points, hem=1346, top=1165):
    """Legs of a key picture, with the thighs carried on upwards under the skirt."""
    col, alp = skin(v2_ref_part)
    yy = np.arange(H, dtype=np.float32)[:, None]
    xx = np.arange(W, dtype=np.float32)[None, :]
    # Under the skirt the thighs go straight up from the first row that is free of its hem. No cloth may stay on
    # them, or it shows when a leg turns. The slit shows the thigh the reference really has there.
    ext_col, ext_alp = col.copy(), alp * ((xx >= 540) & (xx <= 1120))
    ext_col[top:hem], ext_alp[top:hem] = col[hem:hem + 3].mean(axis=0), ext_alp[hem:hem + 3].mean(axis=0)
    ext_alp[:top] = 0
    slit = region(slit_points, 1.5)
    slit = slit * np.clip((col[..., 0] - 170) / 30, 0, 1)
    ext_col = ext_col * (1 - slit[..., None]) + col * slit[..., None]

    return ext_col, ext_alp


def extract_v2_legs(v2_ref_part):
    """Extract sheer thigh-high stockings + ankle-strap heels cleanly from key_idle_v2.png (0px aligned)."""
    ext_col, ext_alp = thighs(v2_ref_part, SLIT)
    xx = np.arange(W, dtype=np.float32)[None, :]

    # Subtle skirt hem shadow on upper thighs
    shade = region([(560, 1280), (1120, 1280), (1120, 1375), (560, 1375)], 8.0)[..., None]
    ext_col = ext_col * (1.0 - shade * HEM_SHADE)

    left_mask = (xx < 835).astype(np.float32)
    right_mask = (xx >= 835).astype(np.float32)
    return (ext_col, ext_alp * left_mask), (ext_col, ext_alp * right_mask)


def build():
    raw_names = ['01', 'torso', 'arms', '11', '12a', '12b', '12c', '14']
    art = {}
    for name in raw_names:
        part = key(load(name))
        if name in ALIGN:
            part = place(part, *ALIGN[name])
        art[name] = part

    v2_ref_rgb = load('v2_ref')
    v2_ref_keyed = key(v2_ref_rgb)

    for name in ('01', '14'):
        art[name] = dark_cloth(art[name])
    for name in ('11', '12a', '12b', '12c'):
        art[name] = skin(art[name])

    # Torso: white short-sleeve blouse + ruby choker + glossy black leather mini skirt
    torso_col, torso_alp = art['torso']
    # Trim upper neck above choker top (y < 388) so head rotates cleanly above choker
    neck_cut = region([(700, 260), (960, 260), (960, 388), (700, 388)], 3.0)
    # Open the triangular right skirt slit (pale skin pixels inside x=935..1030, y=1140..1355)
    # so the actual moving leg_right / t2_legs shows cleanly through the slit!
    slit_zone = region([(996, 1160), (1004, 1160), (1035, 1345), (1035, 1360), (935, 1360), (945, 1335)], 1.5)
    t_r, t_g, t_b = np.moveaxis(torso_col, -1, 0)
    is_slit_skin = np.clip((t_r - 140.0) / 35.0, 0.0, 1.0) * np.clip((t_g - 110.0) / 35.0, 0.0, 1.0)
    slit_cut = slit_zone * is_slit_skin
    torso = torso_col, torso_alp * (1 - neck_cut) * (1 - slit_cut)

    # Head: feather neck bottom RIGHT ABOVE the black ruby choker (y=380..404) so choker stays 100% crisp!
    yy = np.arange(H, dtype=np.float32)[:, None]
    head_neck_fade = 1.0 - np.clip((yy - 380.0) / 24.0, 0.0, 1.0)
    head = art['11'][0], art['11'][1] * head_neck_fade

    # Back hair: exact Japanese hime-cut loose straight long hair matching key_idle_v2.png (NO ponytail dome!)
    ref_col, ref_alp = dark_cloth(v2_ref_keyed)
    ponytail_cut = region([
        (0, 0), (1200, 0), (1200, 95), (860, 95), (780, 125), (720, 190),
        (670, 275), (638, 400), (595, 515), (530, 660), (435, 920), (435, 1100), (0, 1100)
    ], 2.5)
    hb_col, hb_alp = art['01'][0], art['01'][1] * (1 - ponytail_cut)
    hb_r_col = np.roll(hb_col, 48, axis=1)
    hb_r_alp = np.roll(hb_alp, 48, axis=1) * region([(870, 250), (956, 250), (966, 520), (868, 520)], 2.5)
    hb_r_alp *= region([(860, 240), (952, 240), (956, 390), (962, 520), (860, 520)], 2.0)
    comb_alp = np.maximum(hb_alp, hb_r_alp)
    w_r = np.where(comb_alp > 1e-3, hb_r_alp * (1.0 - hb_alp * 0.6) / np.maximum(comb_alp, 1e-3), 0.0)
    hb_col = hb_col * (1.0 - w_r[..., None]) + hb_r_col * w_r[..., None]
    hb_alp = comb_alp

    # Overlay key_idle_v2.png's exact loose left-side hair (crown -> behind ear -> flowing down behind left arm)
    left_loose_mask = region([
        (680, 45), (820, 45), (780, 155), (748, 222), (712, 232), (702, 275),
        (710, 355), (748, 370), (748, 455), (650, 465), (585, 620), (685, 760),
        (695, 1020), (425, 1020), (425, 45)
    ], 2.0)
    ref_r, ref_g, ref_b = np.moveaxis(ref_col, -1, 0)
    # Dark hair only (exclude white blouse & pink skin)
    is_dark_hair = np.clip((150.0 - ref_r) / 35.0, 0.0, 1.0)
    # Left of ear, sleeve and arm there is nothing but hair: its shine is light too, and has to stay
    only_hair = region([
        (425, 45), (820, 45), (780, 155), (738, 214), (712, 224), (701, 275), (700, 350), (720, 412), (640, 448), (606, 480),
        (582, 580), (550, 668), (584, 700), (576, 781), (560, 843), (540, 888), (524, 921), (514, 958), (504, 1020), (425, 1020)
    ], 2.0)
    is_dark_hair = np.maximum(is_dark_hair, only_hair)
    ref_col = ref_col.copy()
    ref_col[..., 1] -= only_hair * np.clip(ref_g - (ref_r + ref_b) / 2, 0, None)          # no green cast
    # The tip between arm and waist is cut off by the arm in the reference. It shows as a black block when the arm moves
    stray = region([(661, 741), (704, 741), (704, 1036), (587, 1036), (624, 941), (644, 881)], 1.5)
    left_hair_alp = ref_alp * left_loose_mask * is_dark_hair * (1 - stray)
    final_hb_alp = np.maximum(hb_alp, left_hair_alp)
    w_ref = np.where(final_hb_alp > 1e-3, left_hair_alp / np.maximum(final_hb_alp, 1e-3), 0.0)
    # Drop the threads that are left of the arm's outline
    solid = nd.binary_dilation(nd.binary_opening(final_hb_alp > 0.4, iterations=3), iterations=5)
    final_hb_alp = np.where((np.arange(H)[:, None] > 700) & ~solid, 0.0, final_hb_alp)
    hair_col = hb_col * (1.0 - w_ref[..., None]) + ref_col * w_ref[..., None]
    # The outline of the sleeve and the arm stays behind on the hair. It shows as soon as the arm goes up
    pen = Image.new('L', (W, H))
    for trace in ([(731, 424), (722, 434), (706, 444), (679, 452), (649, 460), (634, 468), (626, 481), (616, 501), (606, 528), (601, 554), (592, 591), (582, 628), (574, 651), (566, 673), (569, 678), (596, 698)],
                  [(567, 676), (599, 678), (622, 686), (644, 697)],
                  [(599, 679), (596, 698), (592, 738), (587, 781), (579, 824), (574, 843), (554, 888), (542, 921), (532, 958), (525, 994)], [(722, 434), (721, 458)]):
        ImageDraw.Draw(pen).line(trace, fill=255, width=9, joint='curve')
    traced = np.array(pen) > 0
    near = nd.distance_transform_edt(traced | (final_hb_alp < 0.6), return_distances=False, return_indices=True)
    soft = nd.gaussian_filter(np.array(pen).astype(np.float32) / 255, 1)[..., None]
    hair_back = hair_col * (1 - soft) + nd.gaussian_filter(hair_col[tuple(near)], (2, 1, 0)) * soft, final_hb_alp

    # Front hair: Japanese hime-cut bangs with ear reveal & clean horizontal right side-lock
    ear_reveal = np.maximum.reduce([
        region([(708, 236), (722, 222), (738, 224), (750, 240), (758, 290), (762, 360), (748, 370), (710, 360), (702, 275)], 1.5),
        region([(748, 365), (802, 365), (802, 490), (748, 490)], 1.5),
        region([(895, 366), (1010, 364), (1010, 500), (895, 500)], 1.2),
    ])
    hair_front = art['14'][0], art['14'][1] * (1 - ear_reveal)

    # Arms & Legs
    arm_left, arm_right = split_arms(art['arms'])
    leg_left, leg_right = extract_v2_legs(v2_ref_keyed)

    # Clean diff extraction of eyes (open/half/closed) and mouth against pixel-locked head_blank_v2
    inner_head = nd.binary_erosion(head[1] > 0.5, iterations=3).astype(np.float32)
    inner_head = nd.gaussian_filter(inner_head, 0.8)
    eye_roi = region([(755, 200), (968, 215), (964, 308), (755, 298)], 3.0)
    mouth_roi = region([(828, 318), (898, 318), (898, 360), (828, 360)], 3.0)
    blank_rgb = art['11'][0]

    layers = {
        'hair_back': hair_back,
        'leg_left': leg_left,
        'leg_right': leg_right,
        'arm_left': arm_left,
        'arm_right': arm_right,
        'torso': torso,
        'head': head,
        'eyes_open': face_diff(art['12a'][0], blank_rgb, eye_roi, inner_head),
        'eyes_half': face_diff(art['12b'][0], blank_rgb, eye_roi, inner_head),
        'eyes_closed': face_diff(art['12c'][0], blank_rgb, eye_roi, inner_head),
        'mouth': face_diff(art['12a'][0], blank_rgb, mouth_roi, inner_head, thr=8.0, span=14.0),
        'hair_front': hair_front,
    }

    ground = ellipse(830, 2425, 290, 26, 22)
    layers['shadow'] = np.zeros((H, W, 3), np.float32) + (18, 10, 24), ground * 0.55

    declared = {layer for item in ART.values() for layer in item['layers']}
    if declared != layers.keys() - {'shadow'}:
        raise SystemExit(f'art.json and the build disagree on layers: {sorted(declared ^ (layers.keys() - {"shadow"}))}')

    images = OUT / 'images'
    images.mkdir(parents=True, exist_ok=True)
    # Remove obsolete kimono sleeve PNGs if present
    for old in images.glob('sleeve_*.png'):
        old.unlink()

    boxes = {}
    for name, (_, alpha) in layers.items():
        ys, xs = np.where(alpha > 0.02)
        boxes[name] = [max(0, int(xs.min()) - PAD), max(0, int(ys.min()) - PAD),
                       min(W, int(xs.max()) + PAD), min(H, int(ys.max()) + PAD)]
    states = [boxes[f'eyes_{state}'] for state in ('open', 'half', 'closed')]
    shared = [min(b[0] for b in states), min(b[1] for b in states),
              max(b[2] for b in states), max(b[3] for b in states)]

    rects = {}
    for name, (colour, alpha) in layers.items():
        x0, y0, x1, y1 = shared if name.startswith('eyes_') else boxes[name]
        rgba = np.dstack([colour, alpha * 255])[y0:y1, x0:x1]
        Image.fromarray(rgba.clip(0, 255).round().astype(np.uint8), 'RGBA').save(images / f'{name}.png', optimize=True)
        rects[name] = [x0, y0, x1 - x0, y1 - y0]

    # Save reference.png directly from the updated v2 key image
    ref_rgba = Image.fromarray(np.dstack([v2_ref_keyed[0], v2_ref_keyed[1] * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA')
    ref_rgba.resize((W // 2, H // 2), Image.LANCZOS).save(images / 'reference.png', optimize=True)
    return rects


if __name__ == '__main__':
    rects = build()
    path = OUT / 'manifest.json'
    if path.exists():
        manifest = json.loads(path.read_text())
        for layer in manifest['layers']:
            layer['rect'] = rects['eyes_open' if layer['name'] == 'eyes' else layer['name']]
        path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(rects, indent=2))
