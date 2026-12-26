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
# By number, such as 05 or 14b. A replaced picture stays listed as reference, so parts win.
ART = {Path(item['file']).name.split('_')[0]: item for item in sorted(
    json.loads((SRC / 'art.json').read_text())['art'], key=lambda item: item['use'] != 'reference')
    if item.get('set', 'idle') == 'idle'}
OUT = ROOT / 'assets/characters/hyangdani/idle'
W, H = 1664, 2496
PAD = 6
HEM_SHADE = np.array([0.08, 0.17, 0.17], np.float32)


def picture(item):
    """The art on the full canvas. A picture of one part of it says which part in crop."""
    image = Image.open(SRC / item['file']).convert('RGB')
    if 'crop' not in item:
        return np.array(image).astype(np.float32)
    x, y, w, h = item['crop']
    image = image.resize((w, h), Image.LANCZOS)
    # The generator's mark sits in the lower right corner. No part of a crop reaches there.
    ImageDraw.Draw(image).rectangle([w * 0.8, h * 0.87, w, h], fill=(0, 255, 0))
    full = Image.new('RGB', (W, H), (0, 255, 0))
    full.paste(image, (x, y))
    return np.array(full).astype(np.float32)


def load(name):
    item = ART[name]
    if item['use'] not in ('part', 'both'):
        raise SystemExit(f"{item['file']} is marked {item['use']} in art.json, so it cannot become an engine layer")
    return picture(item)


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


def sheer(part, opacity):
    """Sleeves are painted opaque. Let the arm show through, but keep bright lace and dark lines solid."""
    colour, alpha = part
    light = colour.mean(-1)
    detail = np.clip((np.abs(light - nd.gaussian_filter(light, 12)) - 10) / 30, 0, 1)
    return colour, alpha * (opacity + (1 - opacity) * detail)


def skin(part):
    """Dark skin outlines keep some green from the screen. Bring them back to brown."""
    colour, alpha = part
    r, g, b = np.moveaxis(colour, -1, 0)
    dark = np.clip((190 - r) / 60, 0, 1)
    out = colour.copy()
    out[..., 1] = g + (np.minimum(g, 0.45 * r + 0.55 * b) - g) * dark
    return out, alpha


def turn(image, centre, degrees):
    """Clockwise on screen, like the engine. Premultiplied, so soft edges keep their colour."""
    rgba = np.array(image).astype(np.float32)
    rgba[..., :3] *= rgba[..., 3:] / 255
    planes = [np.array(Image.fromarray(rgba[..., i]).rotate(-degrees, center=centre, resample=Image.BICUBIC)) for i in range(4)]
    alpha = planes[3].clip(0, 255)
    colour = np.stack(planes[:3], -1) / np.maximum(alpha, 1)[..., None] * 255
    return Image.fromarray(np.dstack([colour, alpha]).clip(0, 255).round().astype(np.uint8), 'RGBA')


def other_side(part):
    """The left sleeve in the mirror, moved to the right arm. Both arms wear the same one, in every action."""
    colour, alpha = (np.roll(layer[:, ::-1], (20, -22), (0, 1)) for layer in part)
    image = Image.fromarray(np.dstack([colour, alpha * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA')
    # Close to the body, where the PO placed it (2026-12-26). Every action keeps it there.
    out = np.roll(np.array(turn(image, (985, 700), -2)), -28, 1).astype(np.float32)
    return out[..., :3], out[..., 3] / 255


def key_image(layers, opaque):
    """The idle as she looks now, on green, for art requests and comparison. Cloth is sheer only over the body."""
    z = {layer['name']: layer['z'] for layer in json.loads((OUT / 'manifest.json').read_text())['layers']}
    names = sorted((name for name in layers if name != 'shadow' and not name.startswith('eyes_')), key=z.get)
    names.insert(next(i for i, name in enumerate(names) if z[name] > z['eyes']), 'eyes_open')
    seen, cover = np.full((H, W, 3), (214, 208, 232), np.float32), np.zeros((H, W), np.float32)
    for name in names:
        colour, alpha = layers[name]
        seen += (colour - seen) * alpha[..., None]
        cover = np.maximum(cover, opaque.get(name, alpha))
    return seen, cover


def build():
    art = {name: key(load(name)) for name in ['01', '02', '03', '04', '05', '06', '07', '08', '09', '12', '13', '14a']}
    master, half, closed = load('00'), load('10'), load('11')
    head, phones, torso = art['08'], art['09'], art['05']
    for name in ('06', '14a'):
        art[name] = fabric(art[name][0]), art[name][1]

    for name in ('01', '12', '13'):
        art[name] = hair(art[name][0]), art[name][1]

    # The back hair was painted long, but hers is pinned up. Behind the head and neck it stays as painted,
    # and the short hair at the nape comes from the master.
    behind = region([(560, 150), (1100, 150), (1000, 420), (950, 480), (925, 534), (914, 541), (900, 549), (880, 557), (858, 561), (850, 590), (900, 588), (908, 606),
                     (890, 620), (836, 610), (762, 600), (755, 560), (742, 520), (722, 470), (690, 400)], 1)
    nape = region([(838, 577), (851, 554), (880, 550), (900, 543), (914, 535), (922, 537), (938, 530), (942, 560), (942, 615),
                   (957, 649), (944, 647), (928, 628), (915, 610), (904, 596), (880, 583), (864, 592), (860, 602)], 0.8)
    nape *= 1 - ellipse(887, 618, 38, 47, 0.8)      # not the headphone cup in front of it
    colour, alpha = key(master)
    long = art['01'][1] * behind
    short = alpha * nape
    cover = short + long * (1 - short)
    art['01'] = (hair(colour) * short[..., None] + art['01'][0] * (long * (1 - short))[..., None]) / np.maximum(cover, 1e-3)[..., None], cover

    # The head's neck goes behind the collar, so the torso keeps no skin above it.
    # The line follows the lace edge and leaves the back flap of the collar standing.
    neck = region([(700, 400), (738, 546), (751, 548), (748, 557), (757, 563), (763, 566), (770, 570), (776, 576),
                   (785, 581), (790, 586), (799, 589), (804, 596), (811, 597), (817, 604), (823, 606), (829, 604),
                   (835, 600), (834, 592), (835, 584), (837, 577), (840, 566), (900, 400)], 0.8)
    # The torso came with a stub of the left arm, which would show when the arm swings.
    stub = region([(560, 590), (655, 590), (668, 700), (676, 760), (680, 900), (560, 900)])
    # Green showed through one bit of lace at the waist. The master has it clean.
    lace = ellipse(832, 960, 26, 20, 3)[..., None]
    # Torso and right arm both came with the outline of that shoulder, and it showed twice when the arm swung out in the greeting.
    # The arm behind draws it alone. The strap in front stays whole.
    shoulder = region([(964, 630), (974, 652), (988, 668), (997, 692), (1001, 718), (1002, 780), (1040, 780), (1040, 630)], 3)
    shoulder *= region([(900, 600), (900, 672), (950, 711), (1004, 752), (1014, 760), (1040, 760), (1040, 600)], 0.8)
    torso = torso[0] * (1 - lace) + master * lace, torso[1] * (1 - neck) * (1 - stub) * (1 - shoulder)
    # The arm came with skin from the chest, which hid the sheer panel beside the shoulder.
    chest = region([(694, 540), (800, 540), (800, 900), (671, 900), (675, 790), (680, 745)], 1.5)
    # The skirt came with its own waist, which hid the knot and the jewel under the bust.
    waist = region([(400, 800), (1300, 800), (1300, 985), (400, 985)], 4)
    # The hem throws a shadow on both thighs.
    hem = region([(560, 1100), (1200, 1100), (1200, 1530), (1045, 1556), (947, 1583), (887, 1583), (860, 1570),
                  (833, 1561), (773, 1572), (681, 1556), (560, 1530)], 2)[..., None]
    for name in ('02', '03', '04', '07'):
        art[name] = skin(art[name])
    art['02'] = art['02'][0], art['02'][1] * (1 - chest)
    art['06'] = art['06'][0], art['06'][1] * (1 - waist)
    for name in ('03', '04'):
        art[name] = art[name][0] * (1 - hem * HEM_SHADE), art[name][1]
    # Only the two round cups lie on the collar. The band has to pass behind the neck.
    cups = np.maximum.reduce([ellipse(755, 584.5, 39.5, 41, 0.8), ellipse(887, 618, 36, 46, 0.8),
                              region([(695, 518), (728, 526), (735, 550), (730, 612), (695, 612)], 0.8)])

    eyes = np.maximum(region([(756, 335), (868, 335), (884, 440), (850, 462), (760, 452)], 5),
                      region([(884, 392), (985, 392), (990, 512), (905, 512), (880, 470)], 5))
    mouth = region([(800, 474), (872, 474), (872, 524), (800, 524)], 4)
    # The raised forearm lies in front of the sleeve, the upper arm inside it. They part along the drawn crease,
    # and the arm behind goes on a little under the forearm, without the crease. Only the forearm bends at the elbow:
    # when the arm was one picture, the elbow moved the shoulder too and its outline showed twice.
    crease = [(1060, 966), (1045, 981), (1031, 1003), (1025, 1022), (1024, 1040), (1030, 1075), (1040, 1130)]
    front = region([*crease, (1300, 1130), (1300, 600), (1075, 600)], 0.8)
    front *= 1 - region([(1048, 938), (1071, 938), (1066, 954), (1059, 964), (1048, 970)], 0.6)      # a stray tick of the old outline
    under = region([*[(x + 14, y + 6) for x, y in crease], (1300, 1136), (1300, 600), (1089, 600)], 0.8)
    skin_only = nd.gaussian_filter(nd.grey_closing(art['07'][0], size=(21, 21, 1)), (3, 3, 0))
    fold = region([(1017, 940), (1090, 940), (1090, 1078), (1017, 1078)], 3)[..., None]
    upper = art['07'][0] + (skin_only - art['07'][0]) * fold
    # Upper arm and forearm part in a small notch, and the background showed through it below the hem of the sleeve.
    notch = region([(1046, 949), (1078, 949), (1074, 966), (1060, 980), (1046, 976)], 1.2)
    tone = np.median(upper[952:962, 1040:1050].reshape(-1, 3), 0)
    drawn = art['07'][1] * (1 - under)
    edge = np.clip(nd.gaussian_filter(notch, 1), 0, 1)[..., None]
    upper = upper + (tone - upper) * edge
    upper_alpha = np.maximum(drawn, notch)
    layers = {
        'hair_back': art['01'], 'headphone_band': phones, 'leg_left': art['03'], 'leg_right': art['04'],
        'arm_right': (upper, upper_alpha), 'arm_right_front': (art['07'][0], art['07'][1] * front),
        'head': head, 'torso': torso, 'skirt': art['06'],
        'arm_left': art['02'], 'sleeve_left': sheer(art['14a'], 0.72),
        'headphone_cups': (phones[0], phones[1] * cups),
        'eyes_open': face_art(master, head, eyes), 'eyes_half': face_art(half, head, eyes),
        'eyes_closed': face_art(closed, head, eyes), 'mouth': face_art(master, head, mouth),
        'hair_side': art['12'], 'hair_front': art['13'],
    }
    layers['sleeve_right'] = other_side(layers['sleeve_left'])
    # The left sleeve sits a little lower than it was painted. Its hem has to cover where the drawn forearms begin.
    layers['sleeve_left'] = tuple(np.roll(layer, 20, 0) for layer in layers['sleeve_left'])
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
    solid = art['14a'][0], art['14a'][1]
    colour, alpha = key_image(layers, {'sleeve_left': np.roll(solid[1], 20, 0), 'sleeve_right': other_side(solid)[1]})
    green = colour * alpha[..., None] + np.array([0, 255, 0], np.float32) * (1 - alpha[..., None])
    Image.fromarray(green.clip(0, 255).round().astype(np.uint8), 'RGB').save(SRC / 'key_idle.png', optimize=True)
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
