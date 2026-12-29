#!/usr/bin/env python3
"""Build assets/characters/chunhyang/greet: images and motion.json for Chunhyang's shy graceful greet.

usage: build_chunhyang_greet.py      (run build_chunhyang.py first)
Reuses Idle torso, head, hair, eyes, mouth, upper arms, and kimono sleeves so the outfit & face stay 100% consistent.
Adds T2 raised forearms/hands (left shyly covering mouth, right gracefully waving with silver bracelet)
and gracefully gathered legs/boots, plus gentle left-right body sway with feet planted.
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

from build_chunhyang import H, OUT as IDLE, PAD, ROOT, SRC, W, key, region, skin

OUT = ROOT / 'assets/characters/chunhyang/greet'
IDLE_LAYERS = {layer['name']: layer for layer in json.loads((IDLE / 'manifest.json').read_text())['layers']}

SHOULDER = {'left': (655, 520), 'right': (1010, 525)}
ELBOW = {'left': (675, 840), 'right': (1095, 845)}

T1, T2 = 0.18, 2.40
CUTS = 6

# Upper arm & sleeve subtle rotation angles (degrees) from T1 cut 1..6 to T2
TURN = {
    't1_1': {'left': (-1.5, -1.5), 'right': (1.0, 1.0)},
    't1_2': {'left': (-3.0, -3.0), 'right': (2.0, 2.0)},
    't1_3': {'left': (-4.5, -4.5), 'right': (3.0, 3.0)},
    't1_4': {'left': (-6.0, -6.0), 'right': (3.5, 3.5)},
    't1_5': {'left': (-7.0, -7.0), 'right': (4.0, 4.0)},
    't1_6': {'left': (-7.5, -7.5), 'right': (4.0, 4.0)},
    't2':   {'left': (-7.5, -7.5), 'right': (4.0, 4.0)},
}

# Forearm limb bone trajectories (elbow -> palm) from pose 0 (Idle) -> poses 1..6 (T1 cuts) -> pose 7 (T2)
FORE_BONES = {
    'left': [
        ((565, 920), (430, 1270)),   # 0: Idle
        ((580, 912), (528, 1242)),   # 1: Cut 1
        ((605, 895), (650, 1142)),   # 2: Cut 2
        ((638, 868), (755, 975)),    # 3: Cut 3
        ((658, 848), (805, 650)),    # 4: Cut 4
        ((670, 842), (832, 465)),    # 5: Cut 5
        ((675, 840), (846, 395)),    # 6: Cut 6
        ((675, 840), (848, 390)),    # 7: T2 (covering mouth)
    ],
    'right': [
        ((1100, 920), (1240, 1265)),  # 0: Idle
        ((1104, 912), (1268, 1205)),  # 1: Cut 1
        ((1108, 898), (1308, 1095)),  # 2: Cut 2
        ((1110, 882), (1328, 945)),   # 3: Cut 3
        ((1106, 868), (1316, 780)),   # 4: Cut 4
        ((1100, 856), (1288, 635)),   # 5: Cut 5
        ((1095, 848), (1268, 520)),   # 6: Cut 6
        ((1095, 845), (1262, 505)),   # 7: T2 (graceful open wave)
    ],
}

SLEEVE_FLOW_L = {'y': [720, 1120], 'amplitude': 3, 'period': 4.4, 'phase': 0.1, 'ripple': [0.004, 0.005], 'lag': 3, 'delay': 0.45}
SLEEVE_FLOW_R = {'y': [720, 1120], 'amplitude': 3, 'period': 4.4, 'phase': 0.9, 'ripple': [0.004, 0.005], 'lag': 3, 'delay': 0.45}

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
    """Load and split t2_forearms.png into viewer-left (mouth-cover) and viewer-right (wave) forearms, aligned to key_idle."""
    rgb = np.array(Image.open(SRC / 'gemini-greet/t2_forearms.png').convert('RGB'), dtype=np.float32)
    col, alp = skin(key(rgb))
    labels, _ = nd.label(alp > 0.1)
    sizes = np.bincount(labels.ravel())
    found = {}
    for lbl in np.argsort(sizes[1:])[::-1][:2] + 1:
        if sizes[lbl] > 5000:
            near = nd.binary_dilation(labels == lbl, iterations=3)
            img = Image.fromarray(np.dstack([col, alp * near * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA')
            # Align key_greet ruby (888, 778) -> key_idle ruby (900, 783) (+12, +5)
            img = shift_rgba(img, 12, 5)
            cx = np.where(near)[1].mean()
            found['left' if cx < 950 else 'right'] = img
    return found


def load_gathered_legs():
    """Extract gracefully gathered legs & wrap long boots directly from key_greet.png with smooth upper-thigh overlap."""
    rgb = np.array(Image.open(SRC / 'key_greet.png').convert('RGB'), dtype=np.float32)
    col, alp = skin(key(rgb))
    # Keep lower legs & boots cleanly below shorts hem (y >= 1235), extending top 35px upward behind torso shorts
    yy = np.arange(H, dtype=np.float32)[:, None]
    hem_mask = np.clip((yy - 1232.0) / 10.0, 0.0, 1.0)
    # Remove any left/right sleeve tip that dips below y=1232 (outside x=585..1110)
    xx = np.arange(W, dtype=np.float32)[None, :]
    x_mask = ((xx >= 585) & (xx <= 1110)).astype(np.float32)
    leg_alp = alp * hem_mask * x_mask
    # Extend top thigh row (y=1248) upward 36px behind shorts hem so torso sway never reveals a gap
    ext_col = col.copy()
    ext_alp = leg_alp.copy()
    for y in range(1208, 1248):
        ext_col[y] = col[1248]
        ext_alp[y] = leg_alp[1248] * np.clip((y - 1208) / 8.0, 0.0, 1.0)
    img = Image.fromarray(np.dstack([ext_col, ext_alp * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA')
    # Align horizontally (+12px) and floor height (-5px) to match key_idle.png
    return shift_rgba(img, 12, -5)


def upper_arm(side, deg):
    """Upper portion of Idle bare arm (above elbow y=900) rotated around shoulder."""
    arm = idle_img(f'arm_{side}')
    cut = np.clip((900 - np.arange(H, dtype=np.float32)) / 12.0, 0.0, 1.0)[:, None]
    return turn_rgba(masked(arm, cut), SHOULDER[side], deg)


def idle_forearm(side):
    """Lower portion of Idle bare arm (below elbow y=870) for T1 cuts 1..3."""
    arm = idle_img(f'arm_{side}')
    cut = np.clip((np.arange(H, dtype=np.float32) - 870) / 14.0, 0.0, 1.0)[:, None]
    return masked(arm, cut)


def limbs_spec():
    found = {}
    names = [f't1_{c}' for c in range(1, CUTS + 1)] + ['t2']
    for side in ('left', 'right'):
        x, y = SHOULDER[side]
        for idx, kind in enumerate(('upper', 'sleeve')):
            angles = [0.0] + [TURN[n][side][idx] for n in names]
            poses = [[[x, y], [round(x - 300 * math.sin(math.radians(d)), 1), round(y + 300 * math.cos(math.radians(d)), 1)]] for d in angles]
            found[f'{kind}_{side}'] = {'poses': poses, 'anchor': 0, 'stretch': 0, 'from': f'arm_{side}'}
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

    # Sleeves (constant per state so cloth never flickers between T1 cuts)
    for st, prefix, deg_key in (('T1', 't1', None), ('T2', 't2', 't2')):
        for side, flow, zb, zf in (
            ('left', SLEEVE_FLOW_L, 5, 10),
            ('right', SLEEVE_FLOW_R, 5.5, 7.5),
        ):
            s = side[0]
            deg = TURN[deg_key][side][1] if deg_key else 0.0
            sb = turn_rgba(idle_img(f'sleeve_{side}_back'), SHOULDER[side], deg)
            sf = turn_rgba(idle_img(f'sleeve_{side}_front'), SHOULDER[side], deg)
            add(f'{prefix}_sleeve_{s}_back', f'{"왼" if side=="left" else "오른"}소매 뒤', sb, zb, SHOULDER[side], st, 'torso',
                limb=f'sleeve_{side}', flow=flow, replaces=f't1_sleeve_{s}_back' if st == 'T2' else f'sleeve_{side}_back')
            add(f'{prefix}_sleeve_{s}_front', f'{"왼" if side=="left" else "오른"}소매 앞', sf, zf, SHOULDER[side], st, 'torso',
                limb=f'sleeve_{side}', flow=flow, replaces=f't1_sleeve_{s}_front' if st == 'T2' else f'sleeve_{side}_front')

    # T1 6 cuts (0.18s): upper arms + forearms + legs transition
    for cut in range(1, CUTS + 1):
        prefix = f't1_{cut}'
        for side, z_up in (('left', 6), ('right', 6.5)):
            s = side[0]
            up = upper_arm(side, TURN[prefix][side][0])
            add(f'{prefix}_upper_{s}', f'{"왼" if side=="left" else "오른"}팔 위', up, z_up, SHOULDER[side], 'T1', 'torso',
                limb=f'upper_{side}', cut=cut)
            # Cuts 1..3 use hanging Idle forearm rotated smoothly by limb; Cuts 4..6 switch to raised greet forearm
            if cut <= 3:
                f_img = idle_forearm(side)
                z_f = 6.2 if side == 'left' else 6.7
            else:
                f_img = t2_fore[side]
                z_f = 28 if side == 'left' else 26
            add(f'{prefix}_fore_{s}', f'{"왼" if side=="left" else "오른"}팔 아래', f_img, z_f, ELBOW[side], 'T1', 'torso',
                limb=f'fore_{side}', cut=cut)
        # Legs gather smoothly at cut 4..6
        leg_src = idle_legs_img if cut <= 3 else t2_legs_img
        add(f'{prefix}_legs', '다리', leg_src, 3.5, (835, 2410), 'T1', None, cut=cut)

    # T2 (2.40s): upper arms + raised forearms/hands + gathered legs
    for side, z_up, z_f in (('left', 6, 28), ('right', 6.5, 26)):
        s = side[0]
        add(f't2_upper_{s}', f'{"왼" if side=="left" else "오른"}팔 위', upper_arm(side, TURN['t2'][side][0]),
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
                'pivot': [1238, 600],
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
    print(f'Built chunhyang/greet: {len(parts)} parts, {sum(f.stat().st_size for f in images.glob("*.png")) // 1024} KB')
