#!/usr/bin/env python3
"""Turn Chunhyang's full-body green-screen art into assets/characters/chunhyang/idle/images.

usage: build_chunhyang.py            (needs pillow, numpy, scipy)
Reads  sources/chunhyang/art.json and the pictures it marks as part or both.
Writes assets/characters/chunhyang/idle/images/*.png and updates manifest.json rects in place.
Never overwrites sources/chunhyang/key_idle.png.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as nd

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'sources/chunhyang'
ART = {
    ('00' if item['file'] == 'key_idle.png'
     else '11' if Path(item['file']).name.startswith('head_blank')
     else Path(item['file']).name.split('_')[0]): item
    for item in sorted(
        json.loads((SRC / 'art.json').read_text())['art'],
        key=lambda item: item['use'] != 'reference',
    )
    if item.get('set', 'idle') == 'idle'
}
OUT = ROOT / 'assets/characters/chunhyang/idle'
W, H = 1664, 2496
PAD = 6
HEM_SHADE = np.array([0.09, 0.14, 0.16], np.float32)

# Reproducible uniform scale + translation (+ optional rotation) registration onto key_idle.png (1664x2496)
# Measured directly against sources/chunhyang/key_idle.png without non-uniform warping.
ALIGN = {
    '01': (0.62, 132, -288, 0.0),
    '02': (0.97, -12, 4, 0.0),
    '03': (0.96, 8, 168, 0.0),
    '04': (0.50, 52, -248, 0.0),
    '05': (0.44, 72, -162, 0.0),
    '06': (0.93, -4, -16, 0.0),
    '07': (0.90, -14, -58, 0.0),
    '08': (0.98, -2, -30, 0.0),
    '09': (0.64, 152, -295, 0.0),
    '10': (0.62, -104, -332, 4.0),
    '14': (0.99, 0, 4, 0.0),
}


def load(name):
    item = ART[name]
    if item['use'] not in ('part', 'both'):
        raise SystemExit(f"{item['file']} is marked {item['use']} in art.json, so it cannot become an engine layer")
    image = Image.open(SRC / item['file']).convert('RGB')
    if 'crop' not in item:
        return np.array(image).astype(np.float32)
    x, y, w, h = item['crop']
    if image.size != (w, h):
        image = image.resize((w, h), Image.LANCZOS)
    full = Image.new('RGB', (W, H), (0, 255, 0))
    full.paste(image, (x, y))
    return np.array(full).astype(np.float32)


def key(rgb):
    """Green screen to colour and alpha, normalized for slight background green variation."""
    r, g, b = np.moveaxis(rgb, -1, 0)
    top = np.maximum(r, b)
    alpha = 1 - np.clip((g - top - 14) / 206, 0, 1)
    alpha[alpha < 0.06] = 0
    colour = rgb.copy()
    colour[..., 1] = np.minimum(g, top)
    # Soft edges take the colour of the nearest solid pixel, removing any green/dark rim.
    solid = nd.binary_erosion(alpha > 0.96)
    if solid.any():
        near, (iy, ix) = nd.distance_transform_edt(~solid, return_indices=True)
        edge = np.clip((0.96 - alpha) / 0.5, 0, 1) * (near < 7)
        colour = colour + (colour[iy, ix] - colour) * edge[..., None]
    return colour, alpha


def place(part, scale, dx, dy, angle=0.0):
    """Uniformly scale/rotate around foreground bbox centre and translate onto the 1664x2496 canvas."""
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
    """Remove residual green tint from dark skin outlines."""
    colour, alpha = part
    r, g, b = np.moveaxis(colour, -1, 0)
    dark = np.clip((190 - r) / 60, 0, 1)
    out = colour.copy()
    out[..., 1] = g + (np.minimum(g, 0.45 * r + 0.55 * b) - g) * dark
    return out, alpha


def despill_eyes(part):
    """Remove green/yellow chroma halo from red eyeliner and dark eyelashes while keeping white sclera clean."""
    colour, alpha = part
    r, g, b = np.moveaxis(colour, -1, 0)
    # Only despill where pixel is not pure neutral white sclera (i.e., dark lashes, red iris/eyeliner, or semi-transparent rim)
    not_white = np.clip((225 - np.minimum(r, b)) / 40, 0, 1)
    rim = np.clip((0.98 - alpha) / 0.35, 0, 1)
    strength = np.maximum(not_white, rim)
    target_g = np.minimum(g, 0.42 * r + 0.58 * b)
    out = colour.copy()
    out[..., 1] = g + (target_g - g) * strength
    return out, alpha


def dark_cloth(part):
    """Keep black/ruby cloth edges free of green spill."""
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
    """Extract ONLY pixels that differ from the pixel-locked blush-preserving blank face (no square skin crop)."""
    diff = np.abs(full_rgb - blank_rgb).max(axis=-1)
    a = np.clip((diff - thr) / span, 0.0, 1.0)
    a = nd.gaussian_filter(nd.maximum_filter(a, 2), 0.6)
    return full_rgb, np.clip(a * roi_mask * inner_head_alpha, 0.0, 1.0)


def build():
    raw_names = ['01', '02', '03', '04', '05', '06', '07', '08', '09', '10', '11', '12a', '12b', '12c', '14']
    art = {}
    for name in raw_names:
        part = key(load(name))
        if name in ALIGN:
            part = place(part, *ALIGN[name])
        art[name] = part

    master = np.array(Image.open(SRC / 'key_idle.png').convert('RGB')).astype(np.float32)

    for name in ('01', '04', '05', '09', '10', '14'):
        art[name] = dark_cloth(art[name])
    for name in ('02', '03', '06', '07', '11', '12a', '12b', '12c'):
        art[name] = skin(art[name])

    # Trim lower thigh stubs from torso (legs sit cleanly behind shorts hem)
    thigh_stub = region([(560, 1268), (1140, 1268), (1140, 1450), (560, 1450)], 2.0)
    # Trim upper neck above chin from torso so head's neck rotates cleanly
    neck_cut = region([(700, 260), (960, 260), (960, 405), (700, 405)], 4.0)
    # Softly remove outer right shoulder outline on torso so arm_right draws it cleanly once
    right_sh_cut = region([(1012, 440), (1080, 440), (1080, 540), (1022, 540)], 3.0)
    torso = art['08'][0], art['08'][1] * (1 - thigh_stub) * (1 - neck_cut) * (1 - right_sh_cut)

    # Build hair_back matching key_idle.png's exact loose Japanese hime-cut silhouette (NO ponytail dome!).
    # 1. Start from 01_hair_back (provides complete hidden hair behind head/neck/shoulders),
    #    trimmed strictly inside key_idle.png's sleek Japanese hime-cut loose-hair silhouette
    #    (no ponytail dome at top, no stray flared strand sticking out to the left).
    ref_col, ref_alp = dark_cloth(key(master))
    ponytail_cut = region([
        (0, 0), (1200, 0), (1200, 95), (860, 95), (780, 125), (720, 190),
        (670, 275), (638, 400), (595, 515), (530, 660), (435, 920), (435, 1100), (0, 1100)
    ], 2.5)
    hb_col, hb_alp = art['01'][0], art['01'][1] * (1 - ponytail_cut)

    # 2. Fill viewer-right nape hair behind right earring/neck using 01_hair_back's glossy hair texture
    hb_r_col = np.roll(hb_col, 48, axis=1)
    hb_r_alp = np.roll(hb_alp, 48, axis=1) * region(
        [(870, 250), (956, 250), (966, 520), (868, 520)], 2.5
    )
    right_outer = region([(860, 240), (952, 240), (956, 390), (962, 520), (860, 520)], 2.0)
    hb_r_alp *= right_outer
    comb_alp = np.maximum(hb_alp, hb_r_alp)
    w_r = np.where(comb_alp > 1e-3, hb_r_alp * (1.0 - hb_alp * 0.6) / np.maximum(comb_alp, 1e-3), 0.0)
    hb_col = hb_col * (1.0 - w_r[..., None]) + hb_r_col * w_r[..., None]
    hb_alp = comb_alp

    # 3. Overlay key_idle.png's exact loose straight left-side hair (crown -> behind ear -> behind left shoulder/sleeve)
    #    so the outer contour is 0px-exact Japanese hime-cut loose hair (not a ponytail).
    left_loose_mask = region([
        (680, 45), (820, 45), (780, 155), (748, 222), (712, 232), (702, 275),
        (710, 355), (748, 370), (748, 455), (650, 465), (595, 595), (565, 680),
        (540, 880), (425, 975), (425, 45)
    ], 2.0)
    # Exclude skin pixels (ear, neck, shoulder) from the left-side reference hair overlay
    ref_r, ref_g, ref_b = np.moveaxis(ref_col, -1, 0)
    is_dark_hair = np.clip((185.0 - ref_r) / 40.0, 0.0, 1.0)
    left_hair_alp = ref_alp * left_loose_mask * is_dark_hair
    final_hb_alp = np.maximum(hb_alp, left_hair_alp)
    w_ref = np.where(final_hb_alp > 1e-3, left_hair_alp / np.maximum(final_hb_alp, 1e-3), 0.0)
    hair_back = hb_col * (1.0 - w_ref[..., None]) + ref_col * w_ref[..., None], final_hb_alp

    # Feather the bottom clavicle edge of head's neck smoothly onto torso skin (no outline rim)
    yy = np.arange(H, dtype=np.float32)[:, None]
    head_neck_fade = 1.0 - np.clip((yy - 418.0) / 38.0, 0.0, 1.0)
    head = art['11'][0], art['11'][1] * head_neck_fade

    # Trim dark inner lining triangle below the front red rim on 09_sleeve_left_front
    # so arm_left emerges cleanly between sleeve_left_back and sleeve_left_front.
    left_inner_cut = region([
        (405, 1020), (515, 960), (605, 1030), (630, 1290), (400, 1290)
    ], 1.5)
    sleeve_left_front = art['09'][0], art['09'][1] * (1 - left_inner_cut)

    # Sleeve right front sits at z=7.5 (in front of arm_right, tucked naturally behind torso z=8)
    sleeve_right_front = art['10']

    # Reveal ONLY the viewer-left ear & silver earring along the rounded ear contour, keeping upper hair 100% solid.
    # Also trim the stray viewer-right lower spike below the horizontal hime-cut edge (y > 366) to match key_idle.png.
    ear_reveal = np.maximum.reduce([
        region([(708, 236), (722, 222), (738, 224), (750, 240), (758, 290), (762, 360), (748, 370), (710, 360), (702, 275)], 1.5),
        region([(748, 365), (802, 365), (802, 490), (748, 490)], 1.5),
        region([(895, 366), (1010, 364), (1010, 500), (895, 500)], 1.2),
    ])
    hair_front = art['14'][0], art['14'][1] * (1 - ear_reveal)

    # Subtle hem shadow on upper thighs
    hem = region([(580, 1180), (1120, 1180), (1120, 1295), (580, 1295)], 6.0)[..., None]
    leg_left = art['02'][0] * (1 - hem * HEM_SHADE), art['02'][1]
    leg_right = art['03'][0] * (1 - hem * HEM_SHADE), art['03'][1]

    # Clean diff extraction of eyes (open/half/closed) and mouth against pixel-locked head_blank_v2
    # Erode head alpha by 3px so zero cheek-edge green pixels can ever enter the eye layers.
    inner_head = nd.binary_erosion(head[1] > 0.5, iterations=3).astype(np.float32)
    inner_head = nd.gaussian_filter(inner_head, 0.8)
    eye_roi = region([(755, 200), (968, 215), (964, 308), (755, 298)], 3.0)
    mouth_roi = region([(828, 318), (898, 318), (898, 360), (828, 360)], 3.0)
    blank_rgb = art['11'][0]

    layers = {
        'hair_back': hair_back,
        'leg_left': leg_left,
        'leg_right': leg_right,
        'sleeve_left_back': art['04'],
        'sleeve_right_back': art['05'],
        'arm_left': art['06'],
        'arm_right': art['07'],
        'torso': torso,
        'sleeve_left_front': sleeve_left_front,
        'sleeve_right_front': sleeve_right_front,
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

    # Save reference.png directly from the PO-approved key_idle.png (with clean alpha)
    ref_col, ref_alp = key(master)
    ref_rgba = Image.fromarray(np.dstack([ref_col, ref_alp * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA')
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
