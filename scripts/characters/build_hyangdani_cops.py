#!/usr/bin/env python3
"""Build the HD2Cops poses of Hyangdani: assets/characters/hyangdani/cops-*, each a looping motion of its own.

usage: build_hyangdani_cops.py
The art is sources/hyangdani/gemini-cops (kept on the Mac). Positions, cuts and timing are the ones of the game HD2Cops.
"""
import json
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as nd

from build_hyangdani import ROOT, SRC

ART = SRC / 'gemini-cops'
OUT = ROOT / 'assets/characters/hyangdani'
W, H = SIZE = 1664, 2496
K = 1664 / 1110      # the polygons of the front cut were drawn on a 1110 px wide picture
PLAN = {layer: item for item in json.loads((SRC / 'art.json').read_text())['art']
        if item['file'].startswith('gemini-cops/') and item['use'] != 'reference' for layer in item['layers']}
yy, xx = np.mgrid[:H, :W]


# ---------- pictures ----------
def art(layer):
    """The received picture this layer is made of, on the character canvas."""
    if layer not in PLAN:
        raise SystemExit(f'{layer}: art.json names no part for it')
    return Image.open(SRC / PLAN[layer]['file']).convert('RGB')


def biggest(alpha):
    labels, count = nd.label(alpha > 0.5)
    main = 1 + np.argmax(nd.sum(alpha > 0.5, labels, range(1, count + 1)))
    return alpha * nd.binary_dilation(labels == main, iterations=3)


def cut(layer):
    """A whole figure without its green."""
    a = np.asarray(art(layer).resize(SIZE, 3)).astype(float)
    alpha = biggest(np.clip((62 - (a[..., 1] - np.maximum(a[..., 0], a[..., 2]))) / 14, 0, 1))
    a[..., 1] = np.minimum(a[..., 1], (a[..., 0] + a[..., 2]) / 2 + 3)
    return a, alpha


def piece(layer):
    """One received part of the crouching pose. Cloth may let some green through."""
    a = np.asarray(art(layer).resize(SIZE, 3)).astype(float)
    most = np.maximum(a[..., 0], a[..., 2])
    alpha = np.clip((150 - (a[..., 1] - most)) / 110, 0, 1)
    alpha[2280:, 1440:] = 0      # the maker's mark
    a[..., 1] = np.minimum(a[..., 1], most + 4 * (alpha > 0.98))
    return a, alpha


def stack(order):
    c, total = np.zeros((H, W, 3)), np.zeros((H, W, 1))
    for (a, alpha), mask in order:
        m = (alpha * mask)[..., None]
        c, total = c * (1 - m) + a * m, total * (1 - m) + m
    return c / np.maximum(total, 1e-3), total[..., 0]


def polygon(points, k=1.0, blur=0.0):
    image = Image.new('L', (W * 2, H * 2))
    ImageDraw.Draw(image).polygon([(x * k * 2, y * k * 2) for x, y in points], fill=255)
    image = image.resize(SIZE, Image.BOX)
    return np.asarray(image.filter(ImageFilter.GaussianBlur(blur)) if blur else image) / 255


def placed(layer, box, fit):
    """A part received larger than life, put back where the key picture has it."""
    a = np.asarray(art(layer)).astype(float)
    most = np.maximum(a[..., 0], a[..., 2])
    alpha = biggest(np.clip((95 - (a[..., 1] - most)) / 70, 0, 1))
    a[..., 1] = np.minimum(a[..., 1], most + 3)
    solid = nd.binary_erosion(alpha > 0.97, iterations=2)
    near = nd.distance_transform_edt(~solid, return_indices=True)[1]
    a = np.where(((alpha > 0) & ~solid)[..., None], a[near[0], near[1]], a)      # no green in the rim
    size, dx, dy = fit
    step = a.shape[1] / ((box[2] - box[0]) * size)
    ready = np.dstack([a * alpha[..., None], alpha * 255])
    blur = max(0, step / 2 - 0.5) * 0.8
    move = (step, 0, -(box[0] + dx) * step, 0, step, -(box[1] + dy) * step)
    v = np.dstack([np.asarray(Image.fromarray(nd.gaussian_filter(ready[..., c], blur).astype('float32'))
                              .transform(SIZE, Image.AFFINE, move, Image.BICUBIC)) for c in range(4)])
    alpha = v[..., 3] / 255
    return (v[..., :3] / np.maximum(alpha, 1e-3)[..., None]).clip(0, 255), alpha.clip(0, 1)


# ---------- files ----------
def pose(name, label, order, description, duration, layers, tracks):
    """layers: (name, (colour, alpha), pivot, parent), from back to front."""
    folder = OUT / name
    (folder / 'images').mkdir(parents=True, exist_ok=True)
    for old in (folder / 'images').glob('*.png'):
        old.unlink()
    made = []
    for z, (layer, (colour, alpha), pivot, parent) in enumerate(layers):
        ys, xs = np.where(alpha > 0.004)
        x0, y0 = max(0, xs.min() - 2), max(0, ys.min() - 2)
        x1, y1 = min(W, xs.max() + 3), min(H, ys.max() + 3)
        # Colour runs on past the edge, or a dark or green line shows when the picture is made smaller.
        near = nd.distance_transform_edt(alpha < 0.5, return_indices=True)[1]
        colour = np.where((alpha < 0.02)[..., None], colour[near[0], near[1]], colour)
        image = Image.fromarray(np.dstack([colour, alpha * 255]).round().clip(0, 255).astype('uint8')).crop((x0, y0, x1, y1))
        image.save(folder / f'images/{layer}.png', optimize=True)
        src = f'images/{layer}.png'
        made.append({'name': layer, 'src': src, 'rect': [int(v) for v in (x0, y0, x1 - x0, y1 - y0)], 'z': z, 'sway': 0, 'phase': 0,
                     'faceAnchor': False, 'motion': {'breath': 0 if 'shadow' in layer else 1, 'hair': 0}, 'pivot': list(pivot), **({'parent': parent} if parent else {})})
    made.sort(key=lambda item: 'parent' in item)      # parents are listed first; z keeps the order they are drawn in
    first = made[0]
    eyes = {state: first['src'] for state in ('open', 'half', 'closed')}      # these poses do not blink
    first['states'] = eyes
    top, waist = BREATH[name] if name in BREATH else (330, 1000)
    manifest = {
        'schemaVersion': 1, 'characterId': 'hyangdani', 'capabilities': ['breath', 'blink', 'hair', 'puppet'],
        'stage': {'w': W, 'h': H}, 'crownY': top, 'pivots': {}, 'eyeStates': eyes, 'reference': first['src'], 'motion': 'motion.json',
        'layers': made,
        'rig': {'breath': {'originY': top, 'span': waist - top, 'anchor': [round(top + 0.45 * (waist - top)), waist], 'centerX': 835,
                           'chestWidth': 0.004, 'chestLift': 2.6, 'headLift': 3.2, 'period': 3.6},
                'hair': {'span': 900, 'amplitude': 0, 'phasePerPixel': 0.004},
                'blink': {'start': 60, 'durations': [0.06, 0.075, 0.055], 'doubleChance': 0, 'doubleInterval': [0.15, 0.06],
                          'interval': [60, 1], 'longChance': 0, 'longDelay': 0},
                'puppet': {'joints': {}}},
        'inspector': {'w': 2400, 'h': 1600, 'scale': 0.5, 'center': [1200, 800], 'slots': {item['name']: [1200, 800] for item in made}},
    }
    motion = {'format': 'pkp-action/1', 'id': name, 'characterId': 'hyangdani', 'label': label, 'group': 'HD2Cops', 'order': order,
              'description': description, 'duration': duration, 'loop': True, 'tracks': tracks}
    (folder / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + '\n')
    (folder / 'motion.json').write_text(json.dumps(motion, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(name, len(made), 'layers', sum(f.stat().st_size for f in (folder / 'images').glob('*.png')) // 1024, 'KB')


def shadow(alpha):
    """Soft shadows on the floor, one under each foot, or one under a crouching body."""
    floor = np.where(alpha.max(1) > 0.5)[0].max()
    labels, count = nd.label((alpha > 0.5) & (yy > floor - 330))
    out = np.zeros((H, W))
    for i in range(1, count + 1):
        ys, xs = np.where(labels == i)
        if len(ys) < 6000 or ys.max() < floor - 320:
            continue
        low = xs[ys > ys.max() - 70]
        x, y, rx = (low.min() + low.max()) / 2, ys.max() - 14, (low.max() - low.min()) / 2 + 60
        out = np.maximum(out, 0.42 * np.exp(-2.2 * (((xx - x) / rx) ** 2 + ((yy - y) / (12 + 0.13 * rx)) ** 2)))
    out[out < 0.012] = 0
    return np.full((H, W, 3), (24., 16., 48.)), out


BREATH = {'cops-cover': (1010, 1900), 'cops-reload': (1010, 1900)}
FEET = (850, 2330)


def still(name, layer, label, order, description, image=None):
    """One whole picture that breathes and shifts its weight a little."""
    image = image or cut(layer)
    pose(name, label, order, description, 3.6, [('shadow', shadow(image[1]), FEET, None), (layer, image, FEET, None)],
         {f'{layer}.rotate': [[0, 0], [0.9, 0.22], [2.7, -0.22], [3.6, 0]]})


def smooth(a, b, t):
    u = min(1, max(0, (t - a) / (b - a)))
    return u * u * (3 - 2 * u)


def thin(points, tolerance):
    """The fewest straight pieces that stay within the tolerance."""
    if len(points) < 3:
        return points
    (t0, a), (t1, b) = points[0], points[-1]
    gaps = [abs(v - (a + (b - a) * (t - t0) / (t1 - t0))) for t, v in points]
    worst = int(np.argmax(gaps))
    if gaps[worst] <= tolerance:
        return [points[0], points[-1]]
    return thin(points[:worst + 1], tolerance)[:-1] + thin(points[worst:], tolerance)


def curve(f, end, tolerance=0.1, rest=None):
    """Samples f until `end`; after that it stays at the first value until `rest`, so the loop closes."""
    points = [(round(i / 60, 4), float(f(i / 60))) for i in range(int(round(end * 60)) + 1)]
    points[-1] = (points[-1][0], points[0][1])
    keys = [[t, round(v, 3), 'linear'] for t, v in thin(points, tolerance)]
    return keys + ([[rest, keys[0][1]]] if rest else [])


# ---------- crouching: cover and reload ----------
def cover_parts():
    q = {name: piece(f'cover_{name}') for name in ('torso', 'skirt', 'leg_front', 'leg_back', 'arm_right', 'arm_left', 'rifle', 'mag', 'head')}
    soft = lambda *points: polygon(points, blur=1.5)
    hem = soft((1019, 2091), (1100, 1985), (1112, 2230), (1003, 2230), (1010, 2150), (1025, 2096))
    disc = (((xx - 853) / 88) ** 2 + ((yy - 1796) / 97) ** 2 < 1)
    finger = soft((996, 1887), (1008, 1887), (1013, 1880), (1024, 1879), (1029, 1888), (1037, 1888), (1042, 1900), (1050, 1926), (1056, 1921),
                  (1066, 1921), (1080, 1948), (1080, 1968), (988, 1968), (991, 1900))
    tip = (yy < 1850) & (xx > 980)
    stub = soft((1000, 1612), (1010, 1635), (1015, 1660), (1012, 1690), (1001, 1713), (986, 1727), (974, 1735), (967, 1760), (967, 1850), (1130, 1850), (1130, 1590))
    seam = np.where(yy < 1640, np.clip((690 - xx) / 60, 0, 1), 1)
    grip = (yy > 1700) * (xx > 640) * (1 - disc)
    return q, hem, stub, seam, grip, finger, tip


def build_cover(parts):
    q, hem, stub, seam, grip, finger, tip = parts
    order = [('skirt', hem), ('leg_back', 1), ('leg_front', 1), ('skirt', tip * (1 - hem)), ('arm_left', 1), ('torso', 1 - stub), ('skirt', (1 - hem) * ~tip),
             ('arm_right', seam), ('mag', 1), ('rifle', 1), ('arm_right', grip), ('arm_left', finger), ('head', 1)]
    return stack([(q[name], mask) for name, mask in order])


SHOULDER, MAG = (930, 1535), (888, 1905)


def build_reload(parts):
    q, hem, stub, seam, grip, _, _ = parts
    cap = np.where(xx > 1080, 1, np.clip((yy - 1490) / 80, 0, 1))
    top = np.clip((1600 - yy) / 90, 0, 1)
    waist, neck = (880, 1880), (860, 1440)
    lap = stack([(q['skirt'], hem), (q['leg_back'], 1), (q['leg_front'], 1)])
    layers = [
        ('shadow', shadow(build_cover(parts)[1]), waist, None),
        ('cover_leg', lap, waist, None),
        ('cover_torso', stack([(q['torso'], 1 - stub)]), waist, None),
        ('cover_skirt', stack([(q['skirt'], 1 - hem)]), waist, None),
        ('cover_mag', q['mag'], MAG, 'cover_torso'),
        ('load_arm_mag', stack([(piece('load_arm_mag'), cap)]), SHOULDER, 'cover_torso'),
        ('load_arm_open', stack([(piece('load_arm_open'), cap)]), SHOULDER, 'cover_torso'),
        ('cover_rifle', stack([(q['torso'], (1 - stub) * top), (q['arm_right'], seam), (q['rifle'], 1), (q['arm_right'], grip)]), waist, 'cover_torso'),
        ('cover_head', q['head'], neck, 'cover_torso'),
    ]
    end, total = 1.35, 2.35

    def lean(t):      # toward the magazine and back again, then toward the raised hand
        near = min(smooth(.02, .24, t), 1 - smooth(.44, .60, t)) + min(smooth(.80, .98, t), 1 - smooth(1.10, 1.35, t))
        return near, min(smooth(.44, .60, t), 1 - smooth(.80, .98, t))

    jab = lambda t: sum(math.exp(-(t - s) / .05) for s in (.27, 1.02) if 0 <= t - s < .2)      # the two clacks
    inn = lambda t: 1 - smooth(0, .2, t) if t < .2 else smooth(1.12, 1.35, t)
    swing = lambda t: -26 * smooth(.26, .42, t) if t < .46 else -26 * (1 - smooth(.80, 1.02, t))
    held = lambda t: t < .46 or t >= .80
    reach = lambda t: 28 * (1 - smooth(.46, .60, t)) if t < .62 else 28 * smooth(.72, .80, t)

    def about(point, degrees):
        r, x, y = math.radians(degrees), point[0] - SHOULDER[0], point[1] - SHOULDER[1]
        return SHOULDER[0] + x * math.cos(r) - y * math.sin(r) - MAG[0], SHOULDER[1] + x * math.sin(r) + y * math.cos(r) - MAG[1]

    def mag(t):      # x, y, turn
        if held(t):
            return (*about(MAG, swing(t)), swing(t))
        turn = 28 * smooth(.72, .80, t)
        x, y = about((1290, 1465), turn)
        return x, y - 112 - 150 * (1 - smooth(.60, .70, t)), -14 + 10 * turn / 28

    def seen(t):
        if t < .46:
            return 1 - smooth(.38, .46, t)
        return 0 if t < .60 else 1 if t >= .80 else min(1, 4 * smooth(.60, .70, t))

    tracks = {
        'cover_torso.x': curve(lambda t: 3 * lean(t)[0] - 5 * lean(t)[1], end, rest=total),
        'cover_torso.y': curve(lambda t: 7 * lean(t)[0] - 4 * lean(t)[1] + 5 * jab(t), end, rest=total),
        'cover_torso.rotate': curve(lambda t: 2.4 * lean(t)[0] - 2.6 * lean(t)[1] + .7 * jab(t), end, .02, total),
        'cover_head.x': curve(lambda t: 2 * lean(t)[0] + 12 * lean(t)[1], end, rest=total),
        'cover_head.y': curve(lambda t: 12 * lean(t)[0] + 2 * lean(t)[1], end, rest=total),
        'cover_head.rotate': curve(lambda t: 6.5 * lean(t)[0] - 7 * lean(t)[1], end, .05, total),
        'load_arm_mag.x': curve(lambda t: 10 * inn(t) - 10, end, rest=total),
        'load_arm_mag.y': curve(lambda t: 6 * inn(t) - 6, end, rest=total),
        'load_arm_mag.rotate': curve(lambda t: swing(t) - 7 * inn(t) + 7, end, .05, total),
        'load_arm_mag.opacity': [[0, 1], [.46, 0, 'step'], [.80, 1, 'step'], [total, 1]],
        'load_arm_open.rotate': [[0, 0], [.459, 28, 'step'], *[[round(t, 3), round(reach(t), 2), 'linear'] for t in np.arange(.48, .801, .02)], [.81, 0, 'step']],
        'load_arm_open.opacity': [[0, 0], [.46, 1, 'step'], [.80, 0, 'step']],
        'cover_mag.opacity': curve(seen, end, .02),
    }
    # The magazine jumps from the dropping hand to the falling new one while it cannot be seen.
    for i, name in enumerate(('x', 'y', 'rotate')):
        old = [[t, v, 'linear'] for t, v, _ in curve(lambda t: mag(min(t, .459))[i], .4501, .1)]
        old[-1][1] = round(mag(.459)[i], 3)
        fresh = [[round(t, 3), round(mag(t)[i], 3), 'linear'] for t in np.arange(.60, .7999, .0166)]
        fresh[0][2] = 'step'
        back = [[round(t, 3), round(mag(t)[i], 3), 'linear'] for t in np.arange(.80, 1.021, .02)]
        tracks[f'cover_mag.{name}'] = old + fresh + back + [[total, round(mag(0)[i], 3)]]
    # The arm rests ten pixels in from where it was drawn, as in the game.
    layers[5] = ('load_arm_mag', tuple(np.roll(v, (6, 10), (0, 1)) for v in layers[5][1]), SHOULDER, 'cover_torso')
    pose('cops-reload', '재장전', 130, '빈 탄창을 버리고 떨어지는 새 탄창을 받아 끼우기', total, layers, tracks)


# ---------- standing, seen from behind: front shot ----------
ALL = [(576, 420.5), (598.5, 398), (601, 385), (602.5, 370), (605, 362), (605.5, 352), (616, 346), (618, 336), (637, 336), (638, 343), (647, 335),
       (649, 311), (676, 311), (676, 378), (668, 384), (668, 430), (652, 436), (653, 458), (664, 470), (669, 497), (633.5, 497), (632, 494.5),
       (625.5, 480), (618, 463), (612, 450.5), (605.5, 440), (600.5, 433.3), (596, 429), (590, 425.3), (583, 422)]
PALM = [(646, 380), (655, 376), (668, 384), (668, 432), (649, 431), (652, 411), (646, 395)]
HEAD = [(300, 100), (700, 100), (700, 300), (612, 345), (605.5, 352), (605, 362), (602.5, 370), (601, 385), (585, 415), (548, 415), (541, 391),
        (527, 391.5), (520, 387), (505, 379), (490, 375), (470, 374), (455, 376), (440, 379), (434, 384), (431, 398), (300, 398)]
HAND = [(630, 506), (632, 497), (633, 480), (640.5, 467.5), (642, 462.3), (652, 461), (664, 470), (669, 506)]
ARM = [(470, 520), (470, 400), (596, 390), (606, 390), (606, 432), (597, 434.5), (592, 446), (560, 520)]


def build_front():
    colour, alpha = cut('aim_front_body')
    everything = polygon(ALL, K) * (1 - polygon(HAND, K))
    head = polygon(HEAD, K) * (1 - everything)
    arm_colour, arm_alpha = placed('aim_front_arm_left', (700, 440, 1080, 820), (1, -.0053, .0472))
    grip, neck, hip = (958, 708), (727, 588), (735, 1010)
    layers = [
        ('aim_front_arm_left', (arm_colour, arm_alpha * polygon(ARM, K)), grip, 'aim_front_body'),
        ('aim_front_rifle', placed('aim_front_rifle', (830, 430, 1070, 790), (1.00181, -.1631, -.2737)), grip, 'aim_front_body'),
        ('aim_front_palm', (colour, alpha * polygon(PALM, K)), grip, 'aim_front_body'),
        ('aim_front_head', placed('aim_front_head', (450, 130, 1080, 760), (1, .0627, -.0186)), neck, 'aim_front_body'),
        ('aim_front_body', (colour, alpha * (1 - everything) * (1 - head)), hip, None),
    ]
    return layers, (colour, alpha)


def build_fire(layers, whole):
    layers = [('shadow', shadow(whole[1]), FEET, None), *layers]
    # The rifle turns to both sides, then fires three times to the front.
    turn = [[0, 0], [.7, -14], [1.1, -14], [2, 12], [2.4, 12], [3, 0]]
    shots, total = (3.4, 3.62, 3.84), 5
    body = [[t, round(v / 14 * 1.6, 2)] for t, v in turn]
    head = [[t, round(v / 14 * 4, 2)] for t, v in turn]
    rifle = [[t, round(v * .8, 2)] for t, v in turn]
    push, lift = [[0, 0]], [[0, 0]]
    for shot in shots:
        push += [[shot, 0], [shot + .001, 9], [shot + .15, 0]]
        lift += [[shot, 0], [shot + .001, -1.1], [shot + .15, 0]]
    tracks = {'aim_front_body.rotate': body + [[t, v * .35, *e] for t, v, *e in lift[1:]] + [[total, 0]],
              'aim_front_head.rotate': head + [[total, 0]]}
    for name in ('aim_front_arm_left', 'aim_front_rifle', 'aim_front_palm'):
        tracks[f'{name}.rotate'] = rifle + [[t, v, *e] for t, v, *e in lift[1:]] + [[total, 0]]
        tracks[f'{name}.y'] = push + [[total, 0]]
    pose('cops-fire', '정면 사격', 140, '좌우로 겨누고 정면으로 세 발 쏘기', total, layers, {name: [[round(k[0], 4), round(k[1], 3), *k[2:]] for k in keys] for name, keys in tracks.items()})


def build_rise(cover, stand):
    frames = [('cover_whole', cover)] + [(f'rise_{i}', cut(f'rise_{i}')) for i in (1, 2, 3)] + [('aim_front_whole', stand)]
    low, high, step = 1.1, 1.3, .06
    total, up = round(low + high + 6 * step, 3), low
    down = round(up + 3 * step + high, 3)
    on = {'cover_whole': [(0, up), (round(down + 3 * step, 3), total)], 'aim_front_whole': [(round(up + 3 * step, 3), down)]}
    for i in (1, 2, 3):
        on[f'rise_{i}'] = [(round(up + (i - 1) * step, 3), round(up + i * step, 3)), (round(down + (3 - i) * step, 3), round(down + (4 - i) * step, 3))]
    tracks = {}
    for name, times in on.items():
        keys = {0: 0, **{t: v for start, end in times for t, v in ((end, 0), (start, 1)) if t < total}}
        for start, _ in times:
            keys[start] = 1
        tracks[f'{name}.opacity'] = tracks[f'{name}_shadow.opacity'] = [[t, keys[t], 'step'] for t in sorted(keys)]
    pose('cops-rise', '일어서기', 120, '엄폐에서 돌며 일어나 겨누고 다시 숨기', total, 
         [item for name, image in frames for item in ((f'{name}_shadow', shadow(image[1]), FEET, None), (name, image, FEET, None))], tracks)


def main():
    parts = cover_parts()
    cover = build_cover(parts)
    still('cops-cover', 'cover_whole', '엄폐', 110, '몸을 낮추고 소총을 든 채 숨어 있기', cover)
    build_reload(parts)
    layers, stand = build_front()
    build_rise(cover, stand)
    build_fire(layers, stand)
    for name, layer, label, order in (('cops-left20', 'aim_left20', '왼쪽 조준', 150), ('cops-left40', 'aim_left40', '왼쪽 깊이 조준', 160),
                                      ('cops-right20', 'aim_right20', '오른쪽 조준', 170), ('cops-right40', 'aim_right40', '오른쪽 깊이 조준', 180)):
        still(name, layer, label, order, f"{label[:-3]} {layer[-2:]}도 겨누기")


if __name__ == '__main__':
    main()
