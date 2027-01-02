#!/usr/bin/env python3
"""Build assets/characters/chunhyang/greet for the v2 outfit (white short-sleeve blouse + leather mini skirt).

usage: build_chunhyang_greet.py      (run build_chunhyang.py first)
Reuses Idle torso (white blouse, ruby choker, leather mini skirt), head, hair, eyes, mouth, and upper arms.
Adds T2 raised forearms/hands (left shyly covering mouth, right waving with chain bracelet)
and gracefully gathered thigh-high stocking legs/heels from key_greet_v2.png, plus gentle left-right body sway.
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

from build_chunhyang import H, OUT as IDLE, PAD, ROOT, SRC, W, key, skin, SLIT, thighs

OUT = ROOT / 'assets/characters/chunhyang/greet'
IDLE_LAYERS = {layer['name']: layer for layer in json.loads((IDLE / 'manifest.json').read_text())['layers']}

SHOULDER = {'left': (655, 520), 'right': (1010, 525)}
ELBOW = {'left': (695, 845), 'right': (1065, 840)}

T1, T2 = 0.36, 2.40
CUTS = 12

_FORE_KEY = {
    'left': [
        ((592, 920), (430, 1270)),
        ((602, 910), (528, 1242)),
        ((622, 893), (650, 1142)),
        ((648, 868), (755, 975)),
        ((672, 852), (805, 650)),
        ((686, 846), (832, 465)),
        ((695, 845), (846, 395)),
        ((695, 845), (848, 390)),
    ],
    'right': [
        ((1087, 920), (1240, 1265)),
        ((1087, 911), (1258, 1205)),
        ((1086, 897), (1285, 1095)),
        ((1084, 882), (1298, 945)),
        ((1078, 868), (1288, 780)),
        ((1072, 856), (1262, 635)),
        ((1066, 844), (1235, 505)),
        ((1065, 840), (1230, 490)),
    ],
}

def _interp_bones(bones, n_cuts):
    arr = np.array(bones[:-1], dtype=float)  # (7, 2, 2)
    xs = np.linspace(0, len(arr) - 1, n_cuts + 1)
    idx = np.arange(len(arr))
    out = []
    for x in xs:
        p0 = [round(float(np.interp(x, idx, arr[:, 0, 0])), 1), round(float(np.interp(x, idx, arr[:, 0, 1])), 1)]
        p1 = [round(float(np.interp(x, idx, arr[:, 1, 0])), 1), round(float(np.interp(x, idx, arr[:, 1, 1])), 1)]
        out.append((tuple(p0), tuple(p1)))
    out.append(bones[-1])
    return out

FORE_BONES = {side: _interp_bones(bones, CUTS) for side, bones in _FORE_KEY.items()}

parts = []


def idle_img(name):
    layer = IDLE_LAYERS[name]
    full = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    full.alpha_composite(Image.open(IDLE / layer['src']).convert('RGBA'), tuple(layer['rect'][:2]))
    return full


def shift_rgba(image, dx, dy):
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    out.paste(image, (int(round(dx)), int(round(dy))))
    return out


def masked(image, mask):
    rgba = np.array(image).astype(np.float32)
    rgba[..., 3] *= mask
    return Image.fromarray(rgba.clip(0, 255).round().astype(np.uint8), 'RGBA')


def align_legs(parts):
    # Match the gathered thighs to the idle skirt in source pixels.
    # Move the ankle pivot with the art, easing in through the closing cuts.
    for part in parts:
        if part['name'].endswith('_legs'):
            dx = round(19 * min(1, part.get('cut', 7) / 7))
            part['rect'][0] += dx
            part['pivot'][0] += dx


def add(name, label_text, image, z, pivot, state, parent, **extra):
    alpha = np.array(image)[..., 3] > 5
    ys, xs = np.where(alpha)
    x0, y0, x1, y1 = max(0, int(xs.min()) - PAD), max(0, int(ys.min()) - PAD), min(W, int(xs.max()) + PAD), min(H, int(ys.max()) + PAD)
    image.crop((x0, y0, x1, y1)).save(OUT / 'images' / f'{name}.png', optimize=True)
    entry = {
        'name': name,
        'label': label_text,
        'src': f'images/{name}.png',
        'rect': [x0, y0, x1 - x0, y1 - y0],
        'z': z,
        'pivot': list(pivot),
        'state': state,
        'breath': 1,
        **extra,
    }
    if parent is not None:
        entry['parent'] = parent
    parts.append(entry)


def load_t2_forearms():
    rgb = np.array(Image.open(SRC / 'gemini-greet/v2_t2_forearms.png').convert('RGB'), dtype=np.float32)
    col, alp = skin(key(rgb))
    labels, _ = nd.label(alp > 0.1)
    sizes = np.bincount(labels.ravel())
    found = {}
    for lbl in np.argsort(sizes[1:])[::-1][:2] + 1:
        if sizes[lbl] > 5000:
            near = nd.binary_dilation(labels == lbl, iterations=3)
            img = Image.fromarray(np.dstack([col, alp * near * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA')
            cx = np.where(near)[1].mean()
            found['left' if cx < 950 else 'right'] = img
    return found


def load_gathered_legs():
    rgb = np.array(Image.open(SRC / 'key_greet_v2.png').convert('RGB'), dtype=np.float32)
    col, alp = thighs(key(rgb), SLIT)
    img = Image.fromarray(np.dstack([col, alp * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA')
    return shift_rgba(img, 0, -4)


def lay(image, bone, target, along, across):
    """Put a bone of the picture on another one. along and across are the scales on and beside the bone."""
    (p, q), (u, v) = np.array(bone, float), np.array(target, float)
    e, f = (q - p) / np.hypot(*(q - p)), (v - u) / np.hypot(*(v - u))
    back = np.outer(e, f) / along + np.outer([-e[1], e[0]], [-f[1], f[0]]) / across
    off = p - back @ u
    rgba = np.array(image).astype(np.float32)
    rgba[..., :3] *= rgba[..., 3:] / 255.0
    way = (*back[0], off[0], *back[1], off[1])
    planes = [np.array(Image.fromarray(rgba[..., i]).transform((W, H), Image.AFFINE, way, Image.BICUBIC)) for i in range(4)]
    alpha = planes[3].clip(0, 255)
    colour = np.stack(planes[:3], -1) / np.maximum(alpha, 1.0)[..., None] * 255.0
    return Image.fromarray(np.dstack([colour, alpha]).clip(0, 255).round().astype(np.uint8), 'RGBA')


def half_arm(side, fore, short=0, round_to=43):
    """The idle arm above or below the elbow. Both halves end round there, the upper one inside the forearm."""
    a, b = np.array(SHOULDER[side], float), np.array(FORE_BONES[side][0][0], float)
    way = (b - a) / np.hypot(*(b - a))
    yy, xx = np.mgrid[:H, :W]
    past = (xx - b[0]) * way[0] + (yy - b[1]) * way[1]
    back = 0 if fore else short
    size = 44 if fore else round_to
    knob = np.clip(size - np.hypot(xx - b[0] + back * way[0], yy - b[1] + back * way[1]), 0, 1)
    past = past if fore or not short else past + back + size * 0.6
    if fore:
        knob = np.clip((size - np.hypot(xx - b[0], yy - b[1])) / 14, 0, 1)      # blends into the upper arm
    return masked(idle_img(f'arm_{side}'), np.maximum(np.clip((past if fore else -past) + 0.5, 0, 1), knob))


def closing_legs(part):
    """The idle legs on the way to the gathered ones, so the feet do not jump there."""
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    for side, hip, dx, turn in (('left', (740, 1230), 18, 0), ('right', (960, 1230), -42, 2.4)):
        a, length_ = math.radians(turn * part), 1000
        bone = [hip, (hip[0], hip[1] + length_)]
        goal = [(hip[0] + dx * part, hip[1]), (hip[0] + dx * part - length_ * math.sin(a), hip[1] + length_ * math.cos(a))]
        out.alpha_composite(lay(idle_img(f'leg_{side}'), bone, goal, 1, 1))
    return out


def upper_pose(side, n):
    x, y = FORE_BONES[side][n][0]
    return [list(SHOULDER[side]), [x + ((28 if side == 'right' else 15) if n < 0 or n > CUTS // 2 else 0), y]]


def length(bone):
    return math.hypot(bone[1][0] - bone[0][0], bone[1][1] - bone[0][1])


def limbs_spec():
    found = {}
    for side in ('left', 'right'):
        found[f'upper_{side}'] = {'poses': [upper_pose(side, n) for n in [*range(CUTS + 1), -1]], 'anchor': 0, 'stretch': 0, 'from': f'arm_{side}'}
        found[f'fore_{side}'] = {'poses': [[list(b[0]), list(b[1])] for b in FORE_BONES[side]], 'anchor': 0, 'stretch': 0, 'from': f'arm_{side}'}
    return found


def make_wave(amp, cycles=2.5, steps=24):
    keys = []
    for i in range(steps + 1):
        t = round(T2 * i / steps, 3)
        env = math.sin(min(1.0, t / 0.28) * math.pi / 2) * math.sin(min(1.0, (T2 - t) / 0.28) * math.pi / 2)
        val = round(amp * math.sin(t * 2 * math.pi * (cycles / T2)) * env, 2)
        keys.append([t, val])
    keys[0][1] = 0
    keys[-1][1] = 0
    return keys


def make_delayed_wave(amp, lag=0.06, cycles=2.5, steps=24):
    keys = []
    for i in range(steps + 1):
        t = round(T2 * i / steps, 3)
        env = math.sin(min(1.0, t / 0.28) * math.pi / 2) * math.sin(min(1.0, (T2 - t) / 0.28) * math.pi / 2)
        val = round(amp * math.sin(max(0.0, t - lag) * 2 * math.pi * (cycles / T2)) * env, 2)
        keys.append([t, val])
    keys[0][1] = 0
    keys[-1][1] = 0
    return keys


def make_sway(amp, base=0.0, lag=0.0, cycles=1.25, steps=24):
    keys = []
    for i in range(steps + 1):
        t = round(T2 * i / steps, 3)
        env = math.sin(min(1.0, t / 0.30) * math.pi / 2) * math.sin(min(1.0, (T2 - t) / 0.30) * math.pi / 2)
        val = round((base + amp * math.sin(max(0.0, t - lag) * 2 * math.pi * (cycles / T2))) * env, 2)
        keys.append([t, val])
    keys[0][1] = 0
    keys[-1][1] = 0
    return keys


if __name__ == '__main__':
    images = OUT / 'images'
    images.mkdir(parents=True, exist_ok=True)
    for old in images.glob('*.png'):
        old.unlink()

    t2_fore = load_t2_forearms()
    t2_legs_img = load_gathered_legs()
    for cut in range(1, CUTS + 1):
        prefix = f't1_{cut}'
        for side, z_up in (('left', 6), ('right', 6.5)):
            s = side[0]
            pose, rest = upper_pose(side, cut), upper_pose(side, 0)
            up = lay(half_arm(side, False) if cut <= CUTS // 2 else half_arm(side, False, {7: 6, 8: 12, 9: 22}.get(cut, 34), 30 if cut < 10 else 25), rest, pose, length(pose) / length(rest), 1 if cut <= CUTS // 2 else 0.84)
            add(f'{prefix}_upper_{s}', f'{"왼" if side=="left" else "오른"}팔 위', up, z_up, SHOULDER[side], 'T1', 'torso',
                limb=f'upper_{side}', cut=cut)
            bone, own = FORE_BONES[side][cut], FORE_BONES[side][0 if cut <= CUTS // 2 else -1]
            near = length(bone) / length(own)      # below 1 the forearm points at the viewer
            f_img = lay(half_arm(side, True) if cut <= CUTS // 2 else t2_fore[side], own, bone, near ** 0.75, near ** 0.2)
            if cut <= 2:
                z_f = 6.2 if side == 'left' else 6.7
            else:
                z_f = 28 if side == 'left' else 26
            add(f'{prefix}_fore_{s}', f'{"왼" if side=="left" else "오른"}팔 아래', f_img, z_f, ELBOW[side], 'T1', 'torso',
                limb=f'fore_{side}', cut=cut)
        leg_src = closing_legs(cut / (CUTS // 2) * 0.85) if cut <= CUTS // 2 else t2_legs_img
        add(f'{prefix}_legs', '다리', leg_src, 3.5, (835, 2410), 'T1', None, cut=cut)

    for side, z_up, z_f in (('left', 6, 28), ('right', 6.5, 26)):
        s = side[0]
        add(f't2_upper_{s}', f'{"왼" if side=="left" else "오른"}팔 위', 
            lay(half_arm(side, False, 34, 25), upper_pose(side, 0), upper_pose(side, -1), length(upper_pose(side, -1)) / length(upper_pose(side, 0)), 0.84),
            z_up, SHOULDER[side], 'T2', 'torso', limb=f'upper_{side}')
        extra = {'joints': ['greet_wrist_right']} if side == 'right' else {}
        add(f't2_fore_{side}', f'{"왼" if side=="left" else "오른"}팔 아래', t2_fore[side],
            z_f, ELBOW[side], 'T2', 'torso', limb=f'fore_{side}', **extra)
    add('t2_legs', '모은 다리', t2_legs_img, 3.5, (835, 2410), 'T2', None)

    motion = {
        'format': 'pkp-action/1',
        'id': 'greet',
        'characterId': 'chunhyang',
        'label': '수줍은 인사',
        'description': '입을 살짝 가리고 오른손으로 우아하게 흔들며 다리를 모으고 좌우로 부드럽게 스웨이하는 인사',
        'duration': round(2 * T1 + T2, 3),
        'states': {'T1': T1, 'T2': T2, 'T1R': T1},
        'keep': ['shadow', 'torso', 'head', 'hair_back', 'eyes', 'mouth', 'hair_front'],
        'joints': {
            'greet_wrist_right': {
                'pivot': [1200, 585],
                'toward': [30, -140],
                'soft': 30,
                'limit': 16,
            }
        },
        'limbs': limbs_spec(),
        'parts': parts,
        'tracks': {
            't2_fore_left.rotate': make_sway(2.2, base=0.0, lag=0.12),
            't2_fore_right.rotate': make_wave(7.5, cycles=2.5),
            'joint.greet_wrist_right': make_delayed_wave(14.0, lag=0.06, cycles=2.5),
            'torso.x': make_sway(12.0, base=0.0, lag=0.0),
            'torso.y': make_sway(2.5, base=5.0, lag=0.0),
            'torso.rotate': make_sway(2.0, base=-1.2, lag=0.0),
            'head.rotate': make_sway(2.4, base=-4.5, lag=0.18),
            't2_legs.rotate': make_sway(0.55, base=0.0, lag=0.0),
        },
    }
    align_legs(parts)
    (OUT / 'motion.json').write_text(json.dumps(motion, ensure_ascii=False, indent=2) + '\n')
    print(f'Built chunhyang/greet (v2): {len(parts)} parts, {sum(f.stat().st_size for f in images.glob("*.png")) // 1024} KB')
