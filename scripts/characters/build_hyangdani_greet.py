#!/usr/bin/env python3
"""Build assets/characters/hyangdani/greet: the pictures and motion.json of the wave.

usage: build_hyangdani_greet.py      (run build_hyangdani.py first)
New art: both forearms and the smile. Upper arms, sleeves, eyes and mouth come from the idle parts,
so the outfit stays the same. The angles below bring them to the approved pose key.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage as nd

from build_hyangdani import H, OUT as IDLE, PAD, ROOT, SRC, W, key, picture, region, skin

OUT = ROOT / 'assets/characters/hyangdani/greet'
ART = {layer: item for item in json.loads((SRC / 'art.json').read_text())['art']
       if item.get('set') in ('action', 'transient') and item['use'] == 'part' for layer in item['layers']}
IDLE_LAYERS = {layer['name']: layer for layer in json.loads((IDLE / 'manifest.json').read_text())['layers']}
SHOULDER = {'left': (657, 665), 'right': (985, 700)}
ELBOW = {'left': (588, 968), 'right': (1082, 975)}
# Turn of the upper arm and of the sleeve, in degrees, for each still of T1 and for T2.
TURN = {'t1_1': {'left': (1.5, 1.5), 'right': (-2, -6)}, 't1_2': {'left': (1, 1), 'right': (-7, -10)},
        't1_3': {'left': (0, 0), 'right': (-9, -12)}, 't2': {'left': (0, 0), 'right': (-10, -12)}}
# Small corrections of a drawn forearm that missed the approved pose: turn about the elbow, size, move.
FIT = {'t1_2': {'right': (12, 0.9, (0, 0)), 'left': (0, 1, (-6, 0))},
       't1_3': {'right': (0, 0.92, (0, 0)), 'left': (0, 0.92, (-6, 0))}}
DRAPE = {'y': [900, 1305], 'amplitude': 7, 'period': 4.2, 'phase': 0, 'ripple': [0.004, 0.006], 'lag': 5, 'delay': 0.5}

parts = []


def idle(name, src=None):
    layer = IDLE_LAYERS[name]
    full = Image.new('RGBA', (W, H))
    full.alpha_composite(Image.open(IDLE / (src or layer['src'])).convert('RGBA'), tuple(layer['rect'][:2]))
    return full


def turn(image, centre, degrees):
    """Clockwise on screen, like the engine. Premultiplied, so soft edges keep their colour."""
    rgba = np.array(image).astype(np.float32)
    rgba[..., :3] *= rgba[..., 3:] / 255
    planes = [np.array(Image.fromarray(rgba[..., i]).rotate(-degrees, center=centre, resample=Image.BICUBIC)) for i in range(4)]
    alpha = planes[3].clip(0, 255)
    colour = np.stack(planes[:3], -1) / np.maximum(alpha, 1)[..., None] * 255
    return Image.fromarray(np.dstack([colour, alpha]).clip(0, 255).round().astype(np.uint8), 'RGBA')


def masked(image, mask):
    rgba = np.array(image).astype(np.float32)
    rgba[..., 3] *= mask
    return Image.fromarray(rgba.round().astype(np.uint8), 'RGBA')


def forearms(name):
    """Skin on green, split into the left and the right one."""
    colour, alpha = skin(key(picture(ART[name])))
    labels, _ = nd.label(alpha > 0.1)
    sizes = np.bincount(labels.ravel())
    found = {}
    for label in np.argsort(sizes[1:])[::-1][:2] + 1:
        if sizes[label] > 5000:
            near = nd.binary_dilation(labels == label, iterations=3)
            image = Image.fromarray(np.dstack([colour, alpha * near * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA')
            x = np.where(near)[1].mean()
            found['left' if x < 835 else 'right'] = image
    return found


def fit(image, side, degrees, size, move):
    x, y = ELBOW[side]
    image = turn(image, (x, y), degrees)
    small = image.resize((round(W * size), round(H * size)), Image.LANCZOS)
    full = Image.new('RGBA', (W, H))
    full.paste(small, (round(x * (1 - size) + move[0]), round(y * (1 - size) + move[1])))
    return full


def upper(side, degrees, fore):
    """The idle arm down to where the forearm takes over, so no stump shows beside the elbow."""
    arm = idle(f'arm_{side}')
    if side == 'right':     # Without the bent forearm of the idle pose: go on along the line of the upper arm.
        arm = masked(arm, 1 - region([(1033, 840), (1120, 600), (W, 600), (W, 1200), (1112, 1200)], 0.8))
    arm = turn(arm, SHOULDER[side], degrees)
    a, f = np.array(arm)[..., 3] > 127, nd.binary_fill_holes(np.array(fore)[..., 3] > 127)
    outer = (lambda row: np.where(row)[0][0]) if side == 'left' else (lambda row: -np.where(row)[0][-1])
    top = SHOULDER[side][1] + 120
    meet = next((y for y in range(top, ELBOW[side][1] + 30) if a[y].any() and f[y].any() and outer(f[y]) <= outer(a[y])), ELBOW[side][1])
    rows = np.clip((meet + 2 - np.arange(H)) / 3, 0, 1)[:, None]
    return masked(arm, np.maximum(rows, nd.binary_erosion(f, iterations=3)))


def sleeve(name, side, degrees):
    image = idle(name)
    if side == 'right':     # the left sleeve in the mirror: the idle right one is shaped for a bent arm
        flipped, image = ImageOps.mirror(image), Image.new('RGBA', (W, H))
        image.paste(flipped, (SHOULDER['right'][0] - (W - SHOULDER['left'][0]), SHOULDER['right'][1] - SHOULDER['left'][1] - 15))
    return turn(image, SHOULDER[side], degrees)


def add(name, image, z, pivot, state, parent, **extra):
    alpha = np.array(image)[..., 3] > 5
    ys, xs = np.where(alpha)
    x0, y0, x1, y1 = max(0, xs.min() - PAD), max(0, ys.min() - PAD), min(W, xs.max() + PAD), min(H, ys.max() + PAD)
    image.crop((x0, y0, x1, y1)).save(OUT / 'images' / f'{name}.png', optimize=True)
    parts.append({'name': name, 'src': f'images/{name}.png', 'rect': [int(x0), int(y0), int(x1 - x0), int(y1 - y0)],
                  'z': z, 'pivot': list(pivot), 'parent': parent, 'state': state, 'breath': 1, **extra})


def arms(prefix, fore, state, **extra):
    z = {name: layer['z'] for name, layer in IDLE_LAYERS.items()}
    hang = {'t1_1': ('left', 'right'), 't1_2': ('left',)}.get(prefix, ())     # low arm: the sleeve lies over the elbow
    flow = {'flow': DRAPE} if state == 'T2' else {}
    for side, base in (('right', z['arm_right']), ('left', z['arm_left'])):
        arm, cloth = TURN[prefix][side]
        s, c = side[0], SHOULDER[side]
        add(f'{prefix}_drape_{s}', sleeve('sleeve_left_back', side, cloth), base - 0.5, c, state, 'torso', **flow, **extra)
        add(f'{prefix}_upper_{s}', upper(side, arm, fore[side]), base, c, state, 'torso', **extra)
        add(f'{prefix}_cuff_{s}', sleeve('sleeve_left', side, cloth), base + 0.8, c, state, 'torso', **extra)
        wrist = {'joints': [f'greet_wrist_{side}']} if state == 'T2' else {}
        name = f't2_fore_{side}' if state == 'T2' else f'{prefix}_fore_{s}'
        add(name, fore[side], base + 0.4 if side in hang else 30, ELBOW[side], state, f'{prefix}_upper_{s}', **wrist, **extra)


def face(prefix, state, eyes, mouth, **extra):
    add(f'{prefix}_eyes', eyes, IDLE_LAYERS['eyes']['z'], (870, 440), state, 'head', **extra)
    add(f'{prefix}_mouth', mouth, IDLE_LAYERS['mouth']['z'], (838, 500), state, 'head', **extra)


def smile():
    colour = picture(ART['t2_eyes'])
    head = np.array(idle('head'))[..., 3] / 255
    eyes = np.maximum(region([(752, 335), (868, 335), (884, 440), (850, 480), (756, 480)], 5),
                      region([(884, 392), (985, 392), (990, 512), (900, 512), (885, 470)], 5))
    mouth = region([(797, 468), (884, 468), (884, 548), (797, 548)], 4)
    return [Image.fromarray(np.dstack([colour, m * head * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA') for m in (eyes, mouth)]


def wave(size, count=5):
    """Two and a half little waves in a second, at rest at both ends."""
    step = 0.17
    keys = [[round(step * (i + 1), 2), size * (1 if i % 2 == 0 else -1) * (0.7 if i == count - 1 else 1)] for i in range(count)]
    return [[0, 0], *keys, [1, 0]]


def later(keys, seconds=0.03):
    """The hand follows the forearm a moment later."""
    return [keys[0], *[[round(t + seconds, 2), v] for t, v in keys[1:-1]], keys[-1]]


if __name__ == '__main__':
    images = OUT / 'images'
    images.mkdir(parents=True, exist_ok=True)
    for old in images.glob('*.png'):
        old.unlink()
    happy = smile()
    for cut in (1, 2, 3):
        fore = forearms(f't1_{cut}')
        for side, how in FIT.get(f't1_{cut}', {}).items():
            fore[side] = fit(fore[side], side, *how)
        arms(f't1_{cut}', fore, 'T1', cut=cut)
        face(f't1_{cut}', 'T1', *((idle('eyes', 'images/eyes_half.png'), idle('mouth')) if cut == 1 else happy), cut=cut)
    arms('t2', {'left': forearms('t2_fore_left')['left'], 'right': forearms('t2_fore_right')['right']}, 'T2')
    face('t2', 'T2', *happy)
    left, right = wave(-4), wave(4)
    motion = {
        'format': 'pkp-action/1', 'id': 'greet', 'characterId': 'hyangdani', 'label': '손 인사',
        'description': '두 손을 가슴 앞에서 흔들며 활짝 웃는 인사', 'duration': 1.4,
        'states': {'T1': 0.2, 'T2': 1, 'T1R': 0.2},
        'keep': [name for name in IDLE_LAYERS if not name.startswith(('arm_', 'sleeve_')) and name not in ('eyes', 'mouth')],
        'joints': {'greet_wrist_left': {'pivot': [708, 780], 'toward': [30, -110], 'soft': 30, 'limit': 15},
                   'greet_wrist_right': {'pivot': [966, 790], 'toward': [-20, -110], 'soft': 30, 'limit': 15}},
        'parts': parts,
        'tracks': {
            't2_fore_left.rotate': left, 't2_fore_right.rotate': right,
            'joint.greet_wrist_left': later(wave(-12)), 'joint.greet_wrist_right': later(wave(12)),
            'torso.rotate': [[0, 0], [0.5, 2], [1, 0]], 'torso.y': [[0, 0], [0.16, 6], [0.5, -10], [0.72, 4], [1, 0]],
            'head.rotate': [[0, 0], [0.45, 4], [1, 0]],
        },
    }
    (OUT / 'motion.json').write_text(json.dumps(motion, ensure_ascii=False, indent=2) + '\n')
    print(len(parts), 'parts', sum(f.stat().st_size for f in images.glob('*.png')) // 1024, 'KB')
