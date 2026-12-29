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

from build_chunhyang import H, OUT as IDLE, PAD, ROOT, SRC, W, key, skin

OUT = ROOT / 'assets/characters/chunhyang/greet'
IDLE_LAYERS = {layer['name']: layer for layer in json.loads((IDLE / 'manifest.json').read_text())['layers']}

SHOULDER = {'left': (655, 520), 'right': (1010, 525)}
ELBOW = {'left': (695, 845), 'right': (1065, 840)}

T1, T2 = 0.36, 2.40
CUTS = 12

_TURN_KEY = {
    'left':  [0.0, -2.0, -4.5, -7.0, -9.5, -12.0, -14.0, -14.0],
    'right': [0.0, -1.0, -2.0, -3.0, -4.0, -5.0,  -5.5,  -5.5],
}

def _interp_list(vals, n_cuts):
    xs = np.linspace(0, len(vals) - 2, n_cuts + 1)
    idx = np.arange(len(vals) - 1)
    interp = np.interp(xs, idx, vals[:-1])
    return [round(float(v), 2) for v in interp] + [float(vals[-1])]

_TURN_L = _interp_list(_TURN_KEY['left'], CUTS)
_TURN_R = _interp_list(_TURN_KEY['right'], CUTS)
TURN = {f't1_{c}': {'left': _TURN_L[c], 'right': _TURN_R[c]} for c in range(1, CUTS + 1)}
TURN['t2'] = {'left': _TURN_L[-1], 'right': _TURN_R[-1]}

_FORE_KEY = {
    'left': [
        ((565, 920), (430, 1270)),
        ((585, 912), (528, 1242)),
        ((615, 895), (650, 1142)),
        ((648, 868), (755, 975)),
        ((672, 852), (805, 650)),
        ((686, 846), (832, 465)),
        ((695, 845), (846, 395)),
        ((695, 845), (848, 390)),
    ],
    'right': [
        ((1100, 920), (1240, 1265)),
        ((1095, 912), (1258, 1205)),
        ((1090, 898), (1285, 1095)),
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


def turn_rgba(image, centre, degrees):
    if abs(degrees) < 1e-4:
        return image
    rgba = np.array(image).astype(np.float32)
    rgba[..., :3] *= rgba[..., 3:] / 255.0
    planes = [np.array(Image.fromarray(rgba[..., i]).rotate(-degrees, center=centre, resample=Image.BICUBIC)) for i in range(4)]
    alpha = planes[3].clip(0, 255)
    colour = np.stack(planes[:3], -1) / np.maximum(alpha, 1.0)[..., None] * 255.0
    return Image.fromarray(np.dstack([colour, alpha]).clip(0, 255).round().astype(np.uint8), 'RGBA')


def shift_rgba(image, dx, dy):
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    out.paste(image, (int(round(dx)), int(round(dy))))
    return out


def masked(image, mask):
    rgba = np.array(image).astype(np.float32)
    rgba[..., 3] *= mask
    return Image.fromarray(rgba.clip(0, 255).round().astype(np.uint8), 'RGBA')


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
    col, alp = skin(key(rgb))
    yy = np.arange(H, dtype=np.float32)[:, None]
    xx = np.arange(W, dtype=np.float32)[None, :]
    hem_y = np.where(xx < 920, 1326.0, 1300.0)
    hem_mask = np.clip((yy - hem_y) / 8.0, 0.0, 1.0)
    x_mask = ((xx >= 580) & (xx <= 1110)).astype(np.float32)
    leg_alp = alp * hem_mask * x_mask
    ext_col = col.copy()
    ext_alp = leg_alp.copy()
    for x in range(600, 1080):
        col_mask = leg_alp[1300:1360, x]
        if col_mask.max() > 0.5:
            y_top = 1300 + int(np.argmax(col_mask > 0.5))
            for y in range(max(1250, y_top - 40), y_top):
                ext_col[y, x] = col[y_top + 2, x]
                ext_alp[y, x] = leg_alp[y_top + 2, x] * np.clip((y - (y_top - 40)) / 8.0, 0.0, 1.0)
    img = Image.fromarray(np.dstack([ext_col, ext_alp * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA')
    return shift_rgba(img, 0, -4)


def upper_arm(side, deg):
    arm = idle_img(f'arm_{side}')
    cut = np.clip((790 - np.arange(H, dtype=np.float32)) / 24.0, 0.0, 1.0)[:, None]
    return turn_rgba(masked(arm, cut), SHOULDER[side], deg)


def idle_forearm(side):
    arm = idle_img(f'arm_{side}')
    cut = np.clip((np.arange(H, dtype=np.float32) - 855) / 14.0, 0.0, 1.0)[:, None]
    return masked(arm, cut)


def limbs_spec():
    found = {}
    names = [f't1_{c}' for c in range(1, CUTS + 1)] + ['t2']
    for side in ('left', 'right'):
        x, y = SHOULDER[side]
        angles = [0.0] + [TURN[n][side] for n in names]
        poses = [[[x, y], [round(x - 300 * math.sin(math.radians(d)), 1), round(y + 300 * math.cos(math.radians(d)), 1)]] for d in angles]
        found[f'upper_{side}'] = {'poses': poses, 'anchor': 0, 'stretch': 0, 'from': f'arm_{side}'}
        found[f'fore_{side}'] = {
            'poses': [[list(b[0]), list(b[1])] for b in FORE_BONES[side]],
            'anchor': 0.85,
            'stretch': 0.35,
            'from': f'arm_{side}',
        }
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
    idle_legs_img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    idle_legs_img.alpha_composite(idle_img('leg_left'))
    idle_legs_img.alpha_composite(idle_img('leg_right'))

    for cut in range(1, CUTS + 1):
        prefix = f't1_{cut}'
        for side, z_up in (('left', 6), ('right', 6.5)):
            s = side[0]
            up = upper_arm(side, TURN[prefix][side])
            add(f'{prefix}_upper_{s}', f'{"왼" if side=="left" else "오른"}팔 위', up, z_up, SHOULDER[side], 'T1', 'torso',
                limb=f'upper_{side}', cut=cut)
            if cut <= CUTS // 2:
                f_img = idle_forearm(side)
                z_f = 6.2 if side == 'left' else 6.7
            else:
                f_img = t2_fore[side]
                z_f = 28 if side == 'left' else 26
            add(f'{prefix}_fore_{s}', f'{"왼" if side=="left" else "오른"}팔 아래', f_img, z_f, ELBOW[side], 'T1', 'torso',
                limb=f'fore_{side}', cut=cut)
        leg_src = idle_legs_img if cut <= CUTS // 2 else t2_legs_img
        add(f'{prefix}_legs', '다리', leg_src, 3.5, (835, 2410), 'T1', None, cut=cut)

    for side, z_up, z_f in (('left', 6, 28), ('right', 6.5, 26)):
        s = side[0]
        add(f't2_upper_{s}', f'{"왼" if side=="left" else "오른"}팔 위', upper_arm(side, TURN['t2'][side]),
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
    (OUT / 'motion.json').write_text(json.dumps(motion, ensure_ascii=False, indent=2) + '\n')
    print(f'Built chunhyang/greet (v2): {len(parts)} parts, {sum(f.stat().st_size for f in images.glob("*.png")) // 1024} KB')
