#!/usr/bin/env python3
"""Turn the full-body green-screen art into assets/characters/hyangdani/idle/images.

usage: build_hyangdani.py            (needs pillow, numpy, scipy)
Reads  sources/hyangdani/art.json and the pictures it marks as part or both
Writes images/*.png and prints each layer's rect. manifest.json is updated in place.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as nd

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'sources/hyangdani'
ART = {Path(item['file']).name[:2]: item for item in json.loads((SRC / 'art.json').read_text())['art']}
OUT = ROOT / 'assets/characters/hyangdani/idle'
W, H = 1664, 2496
PAD = 6


def load(name):
    item = ART[name]
    if item['use'] not in ('part', 'both'):
        raise SystemExit(f"{item['file']} is marked {item['use']} in art.json, so it cannot become an engine layer")
    return np.array(Image.open(SRC / item['file']).convert('RGB')).astype(np.float32)


def key(rgb):
    """Green screen to colour and alpha."""
    r, g, b = np.moveaxis(rgb, -1, 0)
    top = np.maximum(r, b)
    alpha = 1 - np.clip((g - top - 14) / 206, 0, 1)
    # The generator's mark sits in the lower right corner, clear of every part.
    alpha[2300:, 1450:] = 0
    alpha[alpha < 0.06] = 0
    colour = rgb.copy()
    colour[..., 1] = np.minimum(g, top)
    # Soft edges take the colour of the nearest solid pixel, so no green or dark rim is left.
    solid = nd.binary_erosion(alpha > 0.97)
    near, (iy, ix) = nd.distance_transform_edt(~solid, return_indices=True)
    edge = np.clip((0.97 - alpha) / 0.5, 0, 1) * (near < 7)
    return colour + (colour[iy, ix] - colour) * edge[..., None], alpha


def fabric(colour):
    """Sheer cloth was painted with the green behind it. Pull it back to lavender."""
    r, g, b = np.moveaxis(colour, -1, 0)
    tint = np.clip(g - (0.55 * r + 0.45 * b) + 10, 0, None)
    out = colour.copy()
    out[..., 1] = g - tint
    out[..., 0] = np.minimum(255, r + tint * 0.5)
    return out


def hair(colour):
    """Silver strands keep a little green on their thin edges. The blue lights stay as they are."""
    r, g, b = np.moveaxis(colour, -1, 0)
    out = colour.copy()
    out[..., 1] = np.where(b < r + 45, np.minimum(g, (r + b) / 2), g)
    return out


def region(points, blur=1.5):
    mask = Image.new('L', (W, H))
    ImageDraw.Draw(mask).polygon(points, fill=255)
    return np.array(mask.filter(ImageFilter.GaussianBlur(blur))).astype(np.float32) / 255


def ellipse(x, y, rx, ry, blur=2):
    mask = Image.new('L', (W, H))
    ImageDraw.Draw(mask).ellipse([x - rx, y - ry, x + rx, y + ry], fill=255)
    return np.array(mask.filter(ImageFilter.GaussianBlur(blur))).astype(np.float32) / 255


def face_art(full, head, mask):
    """What the finished face has on top of the blank head, inside a region."""
    colour, alpha = head
    differs = np.clip((np.abs(full - colour).max(-1) - 8) / 14, 0, 1)
    differs = nd.gaussian_filter(nd.maximum_filter(differs, 3), 0.8)
    return full, np.clip(differs * mask * alpha, 0, 1)


def back_cloth(sleeve):
    """The left sleeve was cut around the arm. Weave the missing cloth between its two halves."""
    colour, alpha = sleeve
    out, cover = np.zeros_like(colour), np.zeros_like(alpha)
    for y in range(985, 1300):
        xs = np.flatnonzero(alpha[y] > 0.9)
        if len(xs) < 2:
            continue
        gaps = np.diff(xs)
        i = int(gaps.argmax())
        if gaps[i] < 6:
            continue
        x0, x1 = xs[i], xs[i + 1]
        # Step over the dark outline at both cut edges.
        left = np.median(colour[y, max(0, x0 - 26):x0 - 9], 0)
        right = np.median(colour[y, x1 + 9:x1 + 26], 0)
        t = np.linspace(0, 1, x1 - x0 + 24)[:, None]
        out[y, x0 - 12:x1 + 12] = left + (right - left) * t
        cover[y, x0 - 12:x1 + 12] = 1
    solid = cover > 0
    weight = nd.gaussian_filter(solid.astype(np.float32), 5)
    for c in range(3):
        out[..., c] = nd.gaussian_filter(out[..., c], 5) / np.maximum(weight, 1e-3)
    return out, nd.gaussian_filter(solid.astype(np.float32), 1.2)


def build():
    art = {name: key(load(name)) for name in ['01', '02', '03', '04', '05', '06', '07', '08', '09', '12', '13', '14', '15']}
    master, half, closed = load('00'), load('10'), load('11')
    head, phones, torso = art['08'], art['09'], art['05']
    for name in ('06', '14', '15'):
        art[name] = fabric(art[name][0]), art[name][1]

    for name in ('01', '12', '13'):
        art[name] = hair(art[name][0]), art[name][1]

    # The head's neck goes behind the collar, so the torso keeps no skin above it.
    neck = region([(700, 400), (741, 549), (768, 575), (800, 600), (826, 614), (850, 582), (900, 400)])
    # The torso came with a stub of the left arm, which would show when the arm swings.
    stub = region([(560, 590), (655, 590), (668, 700), (676, 760), (680, 900), (560, 900)])
    torso = torso[0], torso[1] * (1 - neck) * (1 - stub)
    cups = np.maximum(ellipse(753, 585, 50, 56), ellipse(887, 618, 36, 46))

    eyes = np.maximum(region([(756, 335), (868, 335), (884, 440), (850, 462), (760, 452)], 5),
                      region([(884, 392), (985, 392), (990, 512), (905, 512), (880, 470)], 5))
    mouth = region([(800, 474), (872, 474), (872, 524), (800, 524)], 4)
    layers = {
        'hair_back': art['01'], 'headphone_band': phones, 'leg_left': art['03'], 'leg_right': art['04'],
        'arm_right': art['07'], 'sleeve_right': art['15'], 'head': head, 'torso': torso, 'skirt': art['06'],
        'sleeve_left_back': back_cloth(art['14']), 'arm_left': art['02'], 'sleeve_left': art['14'],
        'headphone_cups': (phones[0], phones[1] * cups),
        'eyes_open': face_art(master, head, eyes), 'eyes_half': face_art(half, head, eyes),
        'eyes_closed': face_art(closed, head, eyes), 'mouth': face_art(master, head, mouth),
        'hair_side': art['12'], 'hair_front': art['13'],
    }
    ground = ellipse(826, 2412, 300, 26, 22)
    layers['shadow'] = np.zeros((H, W, 3), np.float32) + (16, 8, 30), ground * 0.55
    declared = {layer for item in ART.values() for layer in item['layers']}
    if declared != layers.keys() - {'shadow'}:
        raise SystemExit(f'art.json and the build disagree on layers: {sorted(declared ^ (layers.keys() - {"shadow"}))}')
    images = OUT / 'images'
    images.mkdir(parents=True, exist_ok=True)
    boxes = {}
    for name, (_, alpha) in layers.items():
        ys, xs = np.where(alpha > 0.02)
        boxes[name] = [max(0, xs.min() - PAD), max(0, ys.min() - PAD), min(W, xs.max() + PAD), min(H, ys.max() + PAD)]
    states = [boxes[f'eyes_{state}'] for state in ('open', 'half', 'closed')]
    shared = [min(b[0] for b in states), min(b[1] for b in states), max(b[2] for b in states), max(b[3] for b in states)]
    rects = {}
    for name, (colour, alpha) in layers.items():
        x0, y0, x1, y1 = map(int, shared if name.startswith('eyes_') else boxes[name])
        rgba = np.dstack([colour, alpha * 255])[y0:y1, x0:x1]
        Image.fromarray(rgba.clip(0, 255).round().astype(np.uint8), 'RGBA').save(images / f'{name}.png', optimize=True)
        rects[name] = [x0, y0, x1 - x0, y1 - y0]
    colour, alpha = key(master)
    rgba = Image.fromarray(np.dstack([colour, alpha * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA')
    rgba.resize((W // 2, H // 2), Image.LANCZOS).save(images / 'reference.png', optimize=True)
    return rects


if __name__ == '__main__':
    rects = build()
    path = OUT / 'manifest.json'
    if path.exists():
        manifest = json.loads(path.read_text())
        for layer in manifest['layers']:
            layer['rect'] = rects['eyes_open' if layer['name'] == 'eyes' else layer['name']]
        path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(rects))
