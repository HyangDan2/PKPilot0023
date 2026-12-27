#!/usr/bin/env python3
"""Build assets/characters/hyangdani/greet: the pictures and motion.json of the wave.

usage: build_hyangdani_greet.py      (run build_hyangdani.py first)
New art: both forearms and the smile. Upper arms, sleeves, eyes and mouth come from the idle parts,
so the outfit stays the same. The angles below bring them to the approved pose key.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

from build_hyangdani import H, OUT as IDLE, PAD, ROOT, SRC, W, key, picture, region, skin, turn

OUT = ROOT / 'assets/characters/hyangdani/greet'
ART = {layer: item for item in json.loads((SRC / 'art.json').read_text())['art']
       if item.get('set') in ('action', 'transient') and item['use'] == 'part' for layer in item['layers']}
IDLE_LAYERS = {layer['name']: layer for layer in json.loads((IDLE / 'manifest.json').read_text())['layers']}
SHOULDER = {'left': (657, 665), 'right': (985, 700)}
ELBOW = {'left': (588, 968), 'right': (1082, 975)}
# Turn of the upper arm and of the sleeve, in degrees, for each still of T1 and for T2.
# The right sleeve stays where it is in the idle, close to the body, in every pose (PO 2026-12-26).
TURN = {'t1_1': {'left': (1.5, 1.5), 'right': (-2, 0)}, 't1_2': {'left': (1.2, 1.2), 'right': (-3, 0)},
        't1_3': {'left': (1, 1), 'right': (-4, 0)}, 't1_4': {'left': (0.5, 0.5), 'right': (-4, 0)},
        't1_5': {'left': (0, 0), 'right': (-4, 0)}, 't1_6': {'left': (0, 0), 'right': (-4, 0)},
        't2': {'left': (0, 0), 'right': (-4, 0)}}
CUTS = 6
# Bits of the upper arm that were drawn onto a folded forearm. They belong inside the sleeve, not in front of it.
INSIDE = {('t1_2', 'right'): [(1056, 914), (1040, 942), (1031, 965), (1029, 985), (1033, 1008), (1041, 1030), (1055, 1080), (990, 1080), (990, 890), (1056, 890)],
          ('t1_5', 'left'): [(606, 904), (596, 912), (587, 924), (581, 941), (560, 941), (560, 890), (606, 890)],
          ('t1_5', 'right'): [(1069, 909), (1080, 920), (1087, 931), (1091, 943), (1097, 962), (1112, 962), (1112, 895), (1069, 895)]}
# Small corrections of a drawn forearm that missed the approved pose: turn about the elbow, size, move.
FIT = {'t1_1': {'left': (0, 1, (2, -12))},
       't1_3': {'right': (12, 0.9, (0, 0)), 'left': (0, 1, (-6, 0))},
       't1_5': {'right': (0, 0.92, (0, 0)), 'left': (0, 0.92, (-6, 0))},
       't2': {'left': (0, 0.96, (3, -13)), 'right': (0, 0.96, (-3, -13))}}
T1, T2 = 0.15, 2.2     # seconds: the six cuts share T1 equally, and T1R takes as long as T1. 0.6 was too slow; 0.3 and 0.23 were still slow (PO 2026-12-26)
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


def whole_arm(side):
    """The idle arm in one piece. The right one comes as the arm in the sleeve and the forearm before it."""
    arm = idle(f'arm_{side}')
    if side == 'right':
        arm.alpha_composite(idle('arm_right_front'))
    return arm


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


def upper(side, degrees, sleeve, bent=False):
    """The idle arm down to the hem of the sleeve. The forearm goes on from there."""
    arm = whole_arm(side)
    if side == 'right':     # Without the bent forearm of the idle pose: go on along the line of the upper arm.
        elbow = [(1130, 1200), (1125, 985), (1098, 952), (1064, 960)] if bent else [(1112, 1200)]
        arm = masked(arm, 1 - region([(1033, 840), (1120, 600), (W, 600), (W, 1200), *elbow], 0.8))
        # The forearm brings its own crease, so the one of the idle arm is painted over with the skin around it.
        crease = region([(1019, 930), (1115, 930), (1115, 1000), (1075, 1060), (1019, 1060)], 3)[..., None]
        own = np.array(arm).astype(np.float32)
        plain = nd.gaussian_filter(nd.grey_closing(own[..., :3], size=(21, 21, 1)), (3, 3, 0))
        own[..., :3] += (plain - own[..., :3]) * crease
        arm = Image.fromarray(own.clip(0, 255).round().astype(np.uint8), 'RGBA')
    arm = turn(arm, SHOULDER[side], degrees)
    if bent:     # The elbow still points down as in the idle, and its inner side shows below the sleeve.
        return masked(arm, np.clip((1075 - np.arange(H)) / 6, 0, 1)[:, None])
    inside = nd.binary_erosion(nd.binary_fill_holes(np.array(sleeve)[..., 3] > 60), iterations=3).astype(np.float32)
    return masked(arm, np.maximum(nd.gaussian_filter(inside, 0.8), np.clip((880 - np.arange(H)) / 3, 0, 1)[:, None]))


def worn(side, prefix):
    """The sleeve as it lies in one pose."""
    return turn(idle(f'sleeve_{side}'), SHOULDER[side], TURN[prefix][side][1])


LABELS = {'cuff_r': '오른소매', 'cuff_l': '왼소매', 'upper_r': '오른팔 위', 'upper_l': '왼팔 위', 'fore_r': '오른팔 아래', 'fore_l': '왼팔 아래',
          'fore_right': '오른팔 아래', 'fore_left': '왼팔 아래', 'elbow_r': '오른 팔꿈치', 'elbow_l': '왼 팔꿈치', 'eyes': '눈', 'mouth': '입'}


def label(name):
    return next(text for end, text in LABELS.items() if name.endswith(f'_{end}'))


def skeleton():
    """The joints of both arms in every picture, for the skeleton view. The rest keeps the ones of the idle loop."""
    points, bones = {}, []
    for prefix, pose in POSE_OF.items():
        for side in ('left', 'right'):
            elbow, wrist = BONES[side][pose]
            fore = f't2_fore_{side}' if prefix == 't2' else f'{prefix}_fore_{side[0]}'
            for layer, path in ((f'{prefix}_upper_{side[0]}', (SHOULDER[side], elbow)), (fore, (elbow, wrist, PALMS[side][pose]))):
                names = [f'{layer}_{i}' for i in range(len(path))]
                points.update({name: list(point) for name, point in zip(names, path)})
                bones.append({'layer': layer, 'path': names})
    return {'joints': points, 'bones': bones}


def add(name, image, z, pivot, state, parent, **extra):
    alpha = np.array(image)[..., 3] > 5
    ys, xs = np.where(alpha)
    x0, y0, x1, y1 = max(0, xs.min() - PAD), max(0, ys.min() - PAD), min(W, xs.max() + PAD), min(H, ys.max() + PAD)
    image.crop((x0, y0, x1, y1)).save(OUT / 'images' / f'{name}.png', optimize=True)
    parts.append({'name': name, 'label': label(name), 'src': f'images/{name}.png', 'rect': [int(x0), int(y0), int(x1 - x0), int(y1 - y0)],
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
        above = upper(side, TURN[prefix][side][0], worn(side, prefix), side == 'right' and prefix == 't1_1')
        if (prefix, side) in INSIDE:
            # It goes on a little under the forearm and moves with it, so no gap opens between them.
            rest = region(INSIDE[prefix, side], 0.8)
            add(f'{prefix}_elbow_{s}', masked(fore[side], nd.grey_dilation(rest, size=(17, 17))), base + 0.4, ELBOW[side], state, 'torso',
                limb=f'fore_{side}', **extra)
            fore[side] = masked(fore[side], 1 - rest)
        add(f'{prefix}_upper_{s}', above, base, c, state, 'torso', limb=f'upper_{side}', **extra)
        wrist = {'joints': [f'greet_wrist_{side}']} if state == 'T2' else {}
        if side == 'right' and prefix == 't1_1':
            fore[side] = blended(fore[side])
        name = f't2_fore_{side}' if state == 'T2' else f'{prefix}_fore_{s}'
        # A hanging forearm comes out from under the sleeve. A raised one lies in front of the sleeve as a whole:
        # any part of the sleeve drawn over it looks as if the arm goes through the cloth.
        # The right one is raised from the start, and beside the body until its hand passes the chest.
        z_fore = (base + 0.9 if low else 30) if side == 'right' else (base + 0.4 if low or prefix == 't1_3' else 30)
        add(name, fore[side], z_fore, ELBOW[side], state, 'torso', limb=f'fore_{side}', **wrist, **extra)


def blended(fore):
    """The first forearm was cut straight through the skin at the inner elbow. Fade that edge into the upper arm."""
    solid = np.array(fore)[..., 3] > 127
    inside = np.arange(W)[None] - np.where(solid.any(1), solid.argmax(1), 0)[:, None]
    rows = np.clip(np.minimum(np.arange(H) - 998, 1060 - np.arange(H)) / 8, 0, 1)[:, None]
    return masked(fore, 1 - rows * (1 - np.clip((inside - 3) / 9, 0, 1)))


def sleeves(prefix, state):
    """One picture of each sleeve for all of T1, so the sheer cloth never flickers between cuts."""
    for side in ('right', 'left'):
        s, c, base = side[0], SHOULDER[side], IDLE_LAYERS[f'arm_{side}']['z']
        image = worn(side, 't2') if state == 'T2' else idle(f'sleeve_{side}')
        add(f'{prefix}_cuff_{s}', image, base + 0.8, c, state, 'torso', limb=f'sleeve_{side}', flow=CUFF,
            replaces=f't1_cuff_{s}' if state == 'T2' else f'sleeve_{side}')


def limbs():
    """Every pose of T1: idle, the six cuts, T2."""
    found = {}
    names = [f't1_{cut}' for cut in range(1, CUTS + 1)] + ['t2']
    for side in ('left', 'right'):
        x, y = SHOULDER[side]
        for which, limb in enumerate(('upper', 'sleeve')):
            angles = [0] + [TURN[name][side][which] for name in names]
            poses = [[[x, y], [round(x - 300 * np.sin(np.radians(d)), 1), round(y + 300 * np.cos(np.radians(d)), 1)]] for d in angles]
            found[f'{limb}_{side}'] = {'poses': poses, 'anchor': 0, 'stretch': 0, 'from': f'arm_{side}'}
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
        PALMS[side][0] = palm(masked(whole_arm(side), x > 1120 if side == 'right' else x < 520), side, 0)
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
        'skeleton': skeleton(),
        'tracks': {
            't2_fore_left.rotate': left, 't2_fore_right.rotate': right,
            'joint.greet_wrist_left': later(wave(-12)), 'joint.greet_wrist_right': later(wave(12)),
            'torso.rotate': [[0, 0], [0.6, 2], [1.4, -1], [T2, 0]], 'torso.y': [[0, 0], [0.2, 6], [0.6, -10], [1, 2], [1.4, -7], [1.8, 3], [T2, 0]],
            'head.rotate': [[0, 0], [0.6, 4], [1.4, 1.5], [T2, 0]],
        },
    }
    (OUT / 'motion.json').write_text(json.dumps(motion, ensure_ascii=False, indent=2) + '\n')
    print(len(parts), 'parts', sum(f.stat().st_size for f in images.glob('*.png')) // 1024, 'KB')
