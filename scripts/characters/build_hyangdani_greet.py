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

from build_hyangdani import H, OUT as IDLE, PAD, ROOT, SRC, W, fabric, key, picture, region, sheer, skin

OUT = ROOT / 'assets/characters/hyangdani/greet'
ART = {layer: item for item in json.loads((SRC / 'art.json').read_text())['art']
       if item.get('set') in ('action', 'transient') and item['use'] == 'part' for layer in item['layers']}
IDLE_LAYERS = {layer['name']: layer for layer in json.loads((IDLE / 'manifest.json').read_text())['layers']}
SHOULDER = {'left': (657, 665), 'right': (985, 700)}
ELBOW = {'left': (588, 968), 'right': (1082, 975)}
# Turn of the upper arm and of the sleeve, in degrees, for each still of T1 and for T2.
TURN = {'t1_1': {'left': (1.5, 1.5), 'right': (-2, -6)}, 't1_2': {'left': (1.2, 1.2), 'right': (-4.5, -8)},
        't1_3': {'left': (1, 1), 'right': (-7, -10)}, 't1_4': {'left': (0.5, 0.5), 'right': (-8, -11)},
        't1_5': {'left': (0, 0), 'right': (-9, -12)}, 't1_6': {'left': (0, 0), 'right': (-9.5, -12)},
        't2': {'left': (0, 0), 'right': (-10, -12)}}
CUTS = 6
# Small corrections of a drawn forearm that missed the approved pose: turn about the elbow, size, move.
FIT = {'t1_1': {'left': (0, 1, (2, -12))},
       't1_3': {'right': (12, 0.9, (0, 0)), 'left': (0, 1, (-6, 0))},
       't1_5': {'right': (0, 0.92, (0, 0)), 'left': (0, 0.92, (-6, 0))},
       't2': {'left': (0, 0.96, (3, -13)), 'right': (0, 0.96, (-3, -13))}}
T1, T2 = 0.15, 2.2     # seconds: the six cuts share T1 equally, and T1R takes as long as T1. 0.6 was too slow; 0.3 and 0.23 were still slow (PO 2026-12-26)
# Where each panel of the chiffon picture lies on the canvas: its corner, and canvas pixels per picture pixel.
CHIFFON = {name: ((round(x), round(y)), (0.4, 832 / 1662 / 1.25)) for name, (x, y) in
           {'t1_1': (404 + 600 - 90 / 1.25, 260 + 400 - 130 / 1.25),
            't1_2': (404 + 560 + (390 - 435) / 1.25, 260 + 380 - 130 / 1.25),
            't1_3': (404 + 402 + (740 - 762) / 1.25, 260 + 402 - 130 / 1.25)}.items()}
DRAPE = {'y': [900, 1305], 'amplitude': 7, 'period': 4.2, 'phase': 0, 'ripple': [0.004, 0.006], 'lag': 5, 'delay': 0.5}

CUFF = {'y': [900, 1000], 'amplitude': 2, 'period': 4.2, 'phase': 0, 'ripple': [0.004, 0.006], 'lag': 1.5, 'delay': 0.5}
# Elbow and wrist in the idle, in each cut as fitted, and in T2.
BONES = {'left': [((608, 995), (482, 1268)), ((600, 985), (537, 1246)), ((596, 988), (590, 1190)), ((582, 980), (654, 1110)),
                  ((586, 975), (715, 960)), ((582, 968), (685, 896)), ((588, 968), (742, 790)), ((591, 955), (706, 775))],
         'right': [((1060, 1072), (1150, 872)), ((1072, 1062), (1165, 858)), ((1075, 1032), (1105, 820)), ((1085, 1020), (1040, 850)),
                   ((1082, 985), (975, 797)), ((1082, 975), (977, 893)), ((1082, 975), (940, 793)), ((1079, 962), (968, 784))]}
POSE_OF = {**{f't1_{cut}': cut for cut in range(1, 7)}, 't2': 7}

# The middle of the hand in every pose. Limbs aim at it, so two pictures of a hand meet where they change.
PALMS = {'left': {}, 'right': {}}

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


def chiffon(name, bare):
    """The forearm dressed in the chiffon that slides down as it rises. Drawn over the bare one, in the same place."""
    item, (corner, size) = ART[f'{name}_chiffon'], CHIFFON[name]
    x, y, w, h = item['region'][f'{name}_chiffon']
    art = Image.open(SRC / item['file']).convert('RGB').crop((x, y, x + w, y + h)).resize((round(w * size[0]), round(h * size[1])), Image.LANCZOS)
    full = Image.new('RGB', (W, H), (0, 255, 0))
    full.paste(art, tuple(corner))
    colour, alpha = key(np.array(full).astype(np.float32))
    own = np.array(bare).astype(np.float32)
    arm = own[..., 3:] / 255
    # Skin the cloth does not touch keeps its own clean outline.
    changed = (np.abs(colour - own[..., :3]).max(-1) > 25) & (arm[..., 0] > 0.95)
    covered = nd.gaussian_filter(changed.astype(np.float32), 4) > 0.4
    covered = nd.distance_transform_edt(nd.distance_transform_edt(~covered) < 40) > 34      # close the pale folds between
    covered = nd.gaussian_filter(covered.astype(np.float32), 1)[..., None]
    skinned = own[..., :3] + (colour - own[..., :3]) * covered
    # Beside the arm the cloth is sheer; what shows through it over the arm is painted already.
    cloth, veil = sheer((fabric(colour), alpha), 0.62)
    veil = veil[..., None] * (1 - arm)
    drawn = arm + veil
    dressed = (skinned * arm + cloth * veil) / np.maximum(drawn, 1e-3)
    return Image.fromarray(np.dstack([dressed, drawn * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA')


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
    near = np.clip((ELBOW[side][1] + 20 - np.arange(H)) / 6, 0, 1)[:, None]      # not along the forearm, which moves on its own
    return masked(arm, np.maximum(rows, nd.binary_erosion(f, iterations=12) * near))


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


def palm(image, side, pose):
    """The middle of the hand: everything drawn farther from the elbow than the wrist."""
    (x0, y0), (x1, y1) = BONES[side][pose]
    y, x = np.mgrid[:H, :W]
    hand = (np.array(image)[..., 3] > 127) & (np.hypot(x - x0, y - y0) > np.hypot(x1 - x0, y1 - y0) * 1.04) & ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0) > 0)
    return [round(float(x[hand].mean()), 1), round(float(y[hand].mean()), 1)]


def arms(prefix, fore, state, **extra):
    z = {name: layer['z'] for name, layer in IDLE_LAYERS.items()}
    low = prefix in ('t1_1', 't1_2')      # the hands are still below the hair and beside the body
    for side, base in (('right', z['arm_right']), ('left', z['arm_left'])):
        s, c = side[0], SHOULDER[side]
        PALMS[side][POSE_OF[prefix]] = palm(fore[side], side, POSE_OF[prefix])
        add(f'{prefix}_upper_{s}', upper(side, TURN[prefix][side][0], fore[side]), base, c, state, 'torso', limb=f'upper_{side}', **extra)
        wrist = {'joints': [f'greet_wrist_{side}']} if state == 'T2' else {}
        name = f't2_fore_{side}' if state == 'T2' else f'{prefix}_fore_{s}'
        # A hanging forearm comes out from under the sleeve. A folded one lies in front of the sleeve as a whole:
        # any part of the sleeve drawn over it looks as if the arm goes through the cloth.
        behind = low or (side == 'left' and prefix == 't1_3')
        add(name, fore[side], base + 0.4 if behind else 30, ELBOW[side], state, 'torso', limb=f'fore_{side}', **wrist, **extra)


def sleeves(prefix, state):
    """One picture of each sleeve for all of T1, so the sheer cloth never flickers between cuts."""
    for side in ('right', 'left'):
        s, c, base = side[0], SHOULDER[side], IDLE_LAYERS[f'arm_{side}']['z']
        cloth = TURN['t2'][side][1] if state == 'T2' else 0
        for name, source, z, flow in (('drape', 'sleeve_left_back', base - 0.5, DRAPE), ('cuff', 'sleeve_left', base + 0.8, CUFF)):
            old = {'replaces': f't1_{name}_{s}'} if state == 'T2' else {'replaces': source} if side == 'left' else {}
            add(f'{prefix}_{name}_{s}', sleeve(source, side, cloth), z, c, state, 'torso', limb=f'sleeve_{side}', flow=flow, **old)


def limbs():
    """Every pose of T1: idle, the six cuts, T2."""
    found = {}
    names = [f't1_{cut}' for cut in range(1, CUTS + 1)] + ['t2']
    for side in ('left', 'right'):
        x, y = SHOULDER[side]
        for which, limb in enumerate(('upper', 'sleeve')):
            angles = [0] + [TURN[name][side][which] for name in names]
            tips = [[round(x - 300 * np.sin(np.radians(d)), 1), round(y + 300 * np.cos(np.radians(d)), 1)] for d in angles]
            found[f'{limb}_{side}'] = {'poses': [[[x, y], tip] for tip in tips], 'anchor': 0, 'stretch': 0, 'from': f'arm_{side}'}
        found[f'fore_{side}'] = {'poses': [[list(bone[0]), PALMS[side][i]] for i, bone in enumerate(BONES[side])], 'anchor': 0.9, 'stretch': 0.5, 'from': f'arm_{side}'}
    return found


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


def wave(size, count=8):
    """Four little waves, fading out, at rest at both ends of T2."""
    step = 0.24
    keys = [[round(step * (i + 1), 2), size * (1 if i % 2 == 0 else -1) * {count - 1: 0.4, count - 2: 0.7}.get(i, 1)] for i in range(count)]
    return [[0, 0], *keys, [T2, 0]]


def later(keys, seconds=0.03):
    """The hand follows the forearm a moment later."""
    return [keys[0], *[[round(t + seconds, 2), v] for t, v in keys[1:-1]], keys[-1]]


if __name__ == '__main__':
    images = OUT / 'images'
    images.mkdir(parents=True, exist_ok=True)
    for old in images.glob('*.png'):
        old.unlink()
    happy = smile()
    sleeves('t1', 'T1')
    for cut in range(1, CUTS + 1):
        fore = forearms(f't1_{cut}')
        if cut <= 3:
            fore['right'] = chiffon(f't1_{cut}', fore['right'])
        for side, how in FIT.get(f't1_{cut}', {}).items():
            fore[side] = fit(fore[side], side, *how)
        arms(f't1_{cut}', fore, 'T1', cut=cut)
        face(f't1_{cut}', 'T1', *((idle('eyes', 'images/eyes_half.png'), idle('mouth')) if cut <= 2 else happy), cut=cut)
    sleeves('t2', 'T2')
    fore = {side: fit(forearms(f't2_fore_{side}')[side], side, *FIT['t2'][side]) for side in ('left', 'right')}
    arms('t2', fore, 'T2')
    face('t2', 'T2', *happy)
    for side in PALMS:
        x = np.arange(W)[None] * np.ones((H, 1))      # the idle picture is the whole arm: keep only the side of the hand
        PALMS[side][0] = palm(masked(idle(f'arm_{side}'), x > 1120 if side == 'right' else x < 520), side, 0)
    assert PALMS['right'][0][0] > 1150
    left, right = wave(-4), wave(4)
    motion = {
        'format': 'pkp-action/1', 'id': 'greet', 'characterId': 'hyangdani', 'label': '손 인사',
        'description': '두 손을 가슴 앞에서 흔들며 활짝 웃는 인사', 'duration': round(2 * T1 + T2, 3),
        'states': {'T1': T1, 'T2': T2, 'T1R': T1},
        'returnFrom': 4,     # the hands do not close at the chest again on the way down (PO 2026-12-26)
        'keep': [name for name in IDLE_LAYERS if not name.startswith(('arm_', 'sleeve_')) and name not in ('eyes', 'mouth')],
        'joints': {'greet_wrist_left': {'pivot': [708, 780], 'toward': [30, -110], 'soft': 30, 'limit': 15},
                   'greet_wrist_right': {'pivot': [966, 790], 'toward': [-20, -110], 'soft': 30, 'limit': 15}},
        'limbs': limbs(),
        'parts': parts,
        'tracks': {
            't2_fore_left.rotate': left, 't2_fore_right.rotate': right,
            'joint.greet_wrist_left': later(wave(-12)), 'joint.greet_wrist_right': later(wave(12)),
            'torso.rotate': [[0, 0], [0.6, 2], [1.4, -1], [T2, 0]], 'torso.y': [[0, 0], [0.2, 6], [0.6, -10], [1, 2], [1.4, -7], [1.8, 3], [T2, 0]],
            'head.rotate': [[0, 0], [0.6, 4], [1.4, 1.5], [T2, 0]],
        },
    }
    (OUT / 'motion.json').write_text(json.dumps(motion, ensure_ascii=False, indent=2) + '\n')
    print(len(parts), 'parts', sum(f.stat().st_size for f in images.glob('*.png')) // 1024, 'KB')
