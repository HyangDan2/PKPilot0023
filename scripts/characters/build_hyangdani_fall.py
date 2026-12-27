#!/usr/bin/env python3
"""Build assets/characters/hyangdani/fall: slip, sit, tears, wipe, smile, get up.

usage: build_hyangdani_fall.py      (run build_hyangdani.py and build_hyangdani_greet.py first)
The whole body goes down and up here, so the parts carry windows (seconds from the start) instead of cuts.
torso.y is the drop. Each drawn lower body stands on the floor and stretches a little, so its belt stays at the torso.
"""
import json

import numpy as np
from PIL import Image
from scipy.interpolate import PchipInterpolator

from build_hyangdani import H, OUT as IDLE, PAD, ROOT, SRC, W, fabric, key, picture, region, skin
from build_hyangdani_greet import IDLE_LAYERS, idle, masked, smile

OUT = ROOT / 'assets/characters/hyangdani/fall'
ART = {layer: item for item in json.loads((SRC / 'art.json').read_text())['art']
       if 'gemini-fall/' in item['file'] and item['use'] == 'part' for layer in item['layers']}
T1, T2, T3 = 0.72, 4.4, 2.6
UP, END = T1 + T2, round(T1 + T2 + T3, 3)
SEAT, FLOOR, BELT = 745, 2400, 1100
ARMS = (0.05, END - 0.17)      # between these the idle arms are replaced by upper arms and drawn forearms

# Elbow and palm, on the canvas of the standing figure.
BONE = {'idle_l': ((608, 995), (482, 1268)), 'idle_r': ((1060, 1072), (1150, 872)),
        'skirt': ((605, 1010), (780, 1260)), 'chest': ((1045, 985), (890, 660)),
        'lap_l': ((615, 1030), (930, 1270)), 'lap_r': ((1045, 1010), (1030, 1260)),
        'wipe': ((1190, 800), (950, 515)), 'floor': ((1040, 1010), (1400, 1350)),
        'fold_r': ((1040, 1010), (950, 1270))}

RAISE, LOWER = (2.4, 2.84), (4.0, 4.4)      # the wiping hand

parts, windows, tracks = [], {}, {}


# ---------- the motion of the body ----------
def smooth(u):
    u = np.clip(u, 0, 1)
    return u * u * (3 - 2 * u)


RISE = PchipInterpolator([0, 0.25, 0.5, 0.95, 1.12, 1.55, 1.72, 2.1, 2.25, 2.6], [SEAT, SEAT + 12, SEAT, 522, 506, 182, 164, 0, 5, 0])


def drop(t):
    t = np.asarray(t, float)
    fall = SEAT * smooth((t - 0.06) / 0.56)
    late = np.clip(t - 0.62, 0, None)
    settle = 20 * np.exp(-6.5 * late) * np.sin(2 * np.pi * late / 0.46) * (t > 0.62)
    sob = 7 * np.sin(2 * np.pi * (t - 1.9) / 0.42) * smooth((t - 1.9) / 0.2) * smooth((3.0 - t) / 0.4)
    return np.where(t < UP, fall + settle + sob, RISE(np.clip(t - UP, 0, T3)))


def when(level, start, stop):
    """The moment the drop passes a level."""
    t = np.linspace(start, stop, 4001)
    return round(float(t[np.abs(drop(t) - level).argmin()]), 3)


def shift(t):
    """The tilted and kneeling pictures stand 28 px to the side."""
    return np.interp(drop(t), [0, 170, 515, SEAT], [0, 28, 28, 0])


def keys(value, start=0.0, stop=END, tolerance=0.3):
    """Straight keys along a curve, as few as keep to it."""
    t = np.unique(np.round(np.append(np.arange(start, stop, 1 / 60), stop), 4))
    v = np.array([float(value(x)) for x in t])
    keep = {0, len(t) - 1}
    todo = [(0, len(t) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        off = np.abs(v[a:b + 1] - np.interp(t[a:b + 1], [t[a], t[b]], [v[a], v[b]]))
        if off.max() > tolerance:
            m = a + int(off.argmax())
            keep.add(m)
            todo += [(a, m), (m, b)]
    return [[round(float(t[i]), 4), round(float(v[i]), 4), 'linear'] for i in sorted(keep)]


# ---------- pictures ----------
def add(name, image, z, pivot, parent, when_shown, move=(0, 0)):
    """move brings a picture that was drawn lower back to the canvas of the standing figure."""
    alpha = np.array(image)[..., 3] > 5
    ys, xs = np.where(alpha)
    x0, y0, x1, y1 = max(0, xs.min() - PAD), max(0, ys.min() - PAD), min(W, xs.max() + PAD), min(H, ys.max() + PAD)
    image.crop((x0, y0, x1, y1)).save(OUT / 'images' / f'{name}.png', optimize=True)
    parts.append({'name': name, 'src': f'images/{name}.png', 'rect': [int(x0 + move[0]), int(y0 + move[1]), int(x1 - x0), int(y1 - y0)],
                  'z': z, 'pivot': list(pivot), **({'parent': parent} if parent else {}), 'breath': 0})
    windows[name] = [[round(a, 4), round(b, 4)] for a, b in when_shown]


def rgba(colour, alpha):
    return Image.fromarray(np.dstack([colour, alpha * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA')


def cloth(name):
    colour, alpha = key(picture(ART[name]))
    return rgba(*skin((fabric(colour), alpha)))


def flesh(name):
    return rgba(*skin(key(picture(ART[name]))))


def rows(image, top):
    return masked(image, np.clip((np.arange(H) - top) / 3, 0, 1)[:, None])


def lower(name, image, z, level, side, shown, down=0):
    """A drawn lower body: made for one drop of the torso, stretched about the floor for the drops around it."""
    add(name, image, z, (835, FLOOR), None, shown, (0, down))
    fit = lambda t: (FLOOR - BELT - drop(t)) / (FLOOR - BELT - level)
    a, b = shown[0][0], shown[-1][1]
    tracks[f'{name}.stretch'] = keys(fit, a, b, 0.0004)
    tracks[f'{name}.x'] = keys(lambda t: shift(t) - side, a, b)


# ---------- arms ----------
def bone(name):
    (x0, y0), (x1, y1) = BONE[name]
    return np.array([x0, y0]), np.degrees(np.arctan2(y1 - y0, x1 - x0)), np.hypot(x1 - x0, y1 - y0)


moves = {}      # part -> list of (start, stop, value(t) -> x, y, rotate, scale)


def pass_on(a, b, start, stop, only=None, front=False):
    """From one forearm to the next: both follow one moving bone and change places half way."""
    (pa, ta, la), (pb, tb, lb) = bone(a), bone(b)
    turn = (tb - ta + 180) % 360 - 180
    if front and turn < 0:      # in front of the body, not out to the side
        turn += 360
    middle = (start + stop) / 2

    def follow(own, theta, length):
        def value(t):
            u = smooth((t - start) / (stop - start))
            p = pa + (pb - pa) * u - own
            r = (ta + turn * u - theta + 180) % 360 - 180
            return [*p, r, ((la + (lb - la) * u) / length) ** 0.5]
        return value
    if only != 'in':
        moves.setdefault(a, []).append((start, middle, follow(pa, ta, la)))
    if only != 'out':
        moves.setdefault(b, []).append((middle, stop, follow(pb, tb, lb)))
    return middle


def elbow_cap(image, elbow, top, radius=44):
    """A round elbow, so a turned forearm shows no cut edge above it."""
    y, x = np.mgrid[:H, :W]
    disc = np.clip(radius - np.hypot(x - elbow[0], y - elbow[1]) + 0.5, 0, 1)
    return masked(image, np.maximum(np.clip((y - top) / 3, 0, 1), disc))


def upper_follow(t, rise, fall):
    """The upper arm and its sleeve keep pointing at the elbow while wiping lifts it: degrees and length."""
    level = smooth((t - rise[0]) / (rise[1] - rise[0])) - smooth((t - fall[0]) / (fall[1] - fall[0]))
    shoulder = np.array(IDLE_LAYERS['arm_right']['pivot'])
    rest, wipe = (np.array(BONE[name][0]) - shoulder for name in ('lap_r', 'wipe'))
    now = rest + (wipe - rest) * level
    return np.degrees(np.arctan2(now[1], now[0]) - np.arctan2(rest[1], rest[0])), np.hypot(*now) / np.hypot(*rest)


def arm_tracks(name, part, extra=None):
    """Writes the moves of one forearm. extra adds a turn of its own, such as wiping."""
    for i, what in enumerate(('x', 'y', 'rotate', 'scale')):
        still = 1 if what == 'scale' else 0
        found = []
        for start, stop, value in sorted(moves.get(name, []), key=lambda item: item[0]):
            new = keys(lambda t: value(t)[i], start, stop, 0.003 if what == 'scale' else 0.2)
            if found and found[-1][0] >= new[0][0]:
                new = new[1:]
            elif found:
                new[0] = [new[0][0], new[0][1], 'step']
            found += new
        if what == 'rotate' and extra:
            found = sorted(found + extra, key=lambda k: k[0])
        if any(abs(k[1] - still) > 1e-6 for k in found):
            tracks[f'{part}.{what}'] = found


if __name__ == '__main__':
    images = OUT / 'images'
    images.mkdir(parents=True, exist_ok=True)
    for old in images.glob('*.png'):
        old.unlink()

    # The lower body changes where the drop is half way between two drawings.
    a1, a2, a3, a4 = when(85, 0.06, 0.62), when(342, 0.06, 0.62), when(630, 0.06, 0.62), 1.02
    b1, b2, b3 = (when(level, UP + 0.5, UP + 2.1) for level in (630, 342, 85))
    seat = [[a4, b1]]

    torso = np.array(idle('torso'))
    line = np.interp(np.arange(W), [746, 930, 1023], [1074, 1136, 1070])
    below = np.clip(line[None] - np.arange(H)[:, None] + 1, 0, 1)
    add('fall_body', masked(idle('torso'), below), IDLE_LAYERS['torso']['z'], IDLE_LAYERS['torso']['pivot'], 'torso', [[a1, b3]])

    lower('fall_down_2', cloth('down_low_2'), 7.5, 170, 28, [[a1, a2]])
    lower('fall_down_3', cloth('down_low_3'), 7.5, 515, 28, [[a2, a3]], 85)
    lower('fall_down_4', cloth('down_low_4'), 7.5, SEAT, 0, [[a3, a4]])
    lower('fall_up_1', cloth('up_low_1'), 7.5, 515, 28, [[b1, b2]], 85)
    lower('fall_up_2', cloth('up_low_2'), 7.5, 170, 28, [[b2, b3]])
    back = np.array(flesh('sit_leg_back'))
    unit = lambda x, y: (round(135 + x * 1400 / W), round(600 + y * 2100 / H))
    x, y = unit(640, 1640)
    back[:y, :x] = 0
    x, y = unit(780, 1530)
    back[:y, :x] = 0
    hidden = unit(0, 1480)[1]
    lower('fall_leg_back', rows(Image.fromarray(back), hidden), 8.4, SEAT, 0, seat)
    lower('fall_leg_front', rows(flesh('sit_leg_front'), hidden), 8.5, SEAT, 0, seat)
    # Its belt was drawn with a strip of the waist above it, which fades into the torso behind.
    seated = cloth('sit_skirt')
    top = int(np.where((np.array(seated)[..., 3] > 128).sum(1) > 60)[0][0])
    lower('fall_skirt', masked(seated, smooth((np.arange(H) - top) / 40)[:, None]), 8.6, SEAT, 0, seat)

    # Forearms, by the bone they follow: picture, side, height, how far it was drawn below the standing figure.
    c1 = pass_on('idle_l', 'skirt', 0.05, 0.34)
    pass_on('idle_r', 'chest', 0.05, 0.34)
    c2 = pass_on('skirt', 'lap_l', 0.46, 0.68)
    c3 = pass_on('chest', 'lap_r', 0.44, 0.74)
    w1 = pass_on('lap_r', 'wipe', *RAISE)
    w2 = pass_on('wipe', 'lap_r', *LOWER)
    f1 = pass_on('lap_r', 'floor', UP + 0.08, UP + 0.42)
    f2 = pass_on('floor', 'fold_r', UP + 0.52, UP + 0.92, 'out')
    o1 = UP + 1.92
    o2 = pass_on('lap_l', 'idle_l', o1, ARMS[1])
    pass_on('lap_r', 'idle_r', o1, ARMS[1], front=True)
    left, right = 11.5, 11.6
    whole = {side: masked(idle(f'arm_{side}'), np.clip((985 - np.arange(H)) / 3, 0, 1)[:, None]) for side in ('left', 'right')}
    shoulder = {'left': (657, 665), 'right': (985, 700)}
    for side in ('left', 'right'):
        add(f'fall_upper_{side}', whole[side], IDLE_LAYERS[f'arm_{side}']['z'], shoulder[side], f'arm_{side}', [ARMS])
    add('fall_idle_left', rows(idle('arm_left'), 930), left, BONE['idle_l'][0], 'torso', [[ARMS[0], c1], [o2, ARMS[1]]])
    fore = rows(idle('arm_right'), 985)
    fore.alpha_composite(idle('arm_right_front'))
    add('fall_idle_right', fore, right, BONE['idle_r'][0], 'torso', [[ARMS[0], c1], [o2, ARMS[1]]])
    add('fall_arm_skirt', flesh('down_arm_skirt'), left, BONE['skirt'][0], 'torso', [[c1, c2]])
    add('fall_arm_chest', flesh('down_arm_chest'), 30, BONE['chest'][0], 'torso', [[c1, c3]])
    lift = (0, -SEAT)
    add('fall_lap_left', rows(flesh('sit_arm_lap_left'), 945 + SEAT), left, BONE['lap_l'][0], 'torso', [[c2, f2], [o1, o2]], lift)
    add('fall_lap_right', elbow_cap(flesh('sit_arm_lap_right'), (1045, 1010 + SEAT), 1005 + SEAT), right, BONE['lap_r'][0], 'torso', [[c3, w1], [w2, f1], [o1, o2]], lift)
    add('fall_arm_wipe', flesh('sit_arm_wipe'), 30, BONE['wipe'][0], 'torso', [[w1, w2]], lift)
    add('fall_arm_floor', rows(flesh('sit_arm_floor'), 930 + SEAT), 8.2, BONE['floor'][0], 'torso', [[f1, f2]], lift)
    add('fall_hands', rows(flesh('up_hands'), 945), left, (835, 1200), 'torso', [[f2, o1]])
    wipes = [[2.82, 0], [3.08, 9], [3.34, -2], [3.62, 9], [3.86, 0]]
    arm_tracks('wipe', 'fall_arm_wipe', [[t, v] for t, v in wipes[1:-1]])
    for name, part in (('idle_l', 'fall_idle_left'), ('idle_r', 'fall_idle_right'), ('skirt', 'fall_arm_skirt'), ('chest', 'fall_arm_chest'),
                       ('lap_l', 'fall_lap_left'), ('lap_r', 'fall_lap_right'), ('floor', 'fall_arm_floor')):
        arm_tracks(name, part)

    for i, what in enumerate(('rotate', 'scale')):
        tracks[f'arm_right.{what}'] = keys(lambda t: upper_follow(t, RAISE, LOWER)[i], tolerance=(0.2, 0.003)[i])

    # Eyes and mouth, cut like the smile of the greeting.
    head = np.array(idle('head'))[..., 3] / 255
    eyes = np.maximum(region([(745, 318), (875, 318), (886, 440), (850, 492), (750, 492)], 5),
                      region([(880, 360), (992, 370), (996, 530), (900, 530), (884, 470)], 5))
    mouth = region([(790, 465), (884, 468), (884, 552), (790, 548)], 4)
    r1, r2, r3, s1, s2 = 0.13, 0.4, 1.12, 4.3, UP + 0.12
    calm_end = UP + 1.95
    faces = {'round': [[r1, r2], [r3, 1.86]], 'shut': [[r2, r3]], 'cry': [[1.86, s1]], 'calm': [[s2, calm_end]]}
    for name, shown in faces.items():
        colour, alpha = key(picture(ART[f'face_{name}']))
        for part, mask in (('eyes', eyes), ('mouth', mouth)):
            add(f'fall_{name}_{part}', rgba(colour, alpha * mask * head), IDLE_LAYERS[part]['z'], (870, 440), 'head', shown)
    for part, image in zip(('eyes', 'mouth'), smile()):
        add(f'fall_smile_{part}', image, IDLE_LAYERS[part]['z'], (870, 440), 'head', [[s1, s2], [calm_end, END - 0.22]])

    standing = [[0, a1], [b3, END]]
    for name in ('torso', 'skirt', 'leg_left', 'leg_right'):
        windows[name] = standing
    for name in ('arm_left', 'arm_right', 'arm_right_front'):
        windows[name] = [[0, ARMS[0]], [ARMS[1], END]]
    for name in ('eyes', 'mouth'):
        windows[name] = [[0, r1], [END - 0.22, END]]

    tracks['torso.y'] = keys(drop)
    tracks['torso.x'] = keys(shift)
    for leg in ('leg_left', 'leg_right'):
        tracks[f'{leg}.stretch'] = keys(lambda t: (FLOOR - BELT - drop(t)) / (FLOOR - BELT), tolerance=0.0004)
        tracks[f'{leg}.x'] = keys(shift)
    tracks['shadow.scale'] = keys(lambda t: 1 + 0.42 * max(0, drop(t)) / SEAT, tolerance=0.004)
    tracks['shadow.x'] = keys(lambda t: 45 * max(0, drop(t)) / SEAT)
    # In front of the body only between two moments where the picture changes anyway.
    aside = IDLE_LAYERS['sleeve_right']['z']
    tracks['sleeve_right.z'] = [[0, aside], [c1, 12.2, 'step'], [END - 0.22, aside, 'step']]
    tracks['fall_idle_right.z'] = [[0, 6.5], [c1, right, 'step'], [END - 0.22, 6.5, 'step']]
    tracks['head.rotate'] = [[t, v] for t, v in (
        (0, 0), (0.24, -5), (0.5, -4), (0.66, 3), (0.84, -1), (1.02, 0), (1.12, 0), (1.5, 5), (1.86, -3), (2.35, -5), (2.75, 0), (3.1, 4),
        (3.4, 0), (3.72, 4), (4.05, 3), (4.35, 6), (4.7, 9), (UP, 8), (UP + 0.45, 2), (UP + 0.95, -3), (UP + 1.45, -4), (UP + 1.85, 0),
        (UP + 2.1, 5), (UP + 2.3, 6), (END, 0))]
    motion = {
        'format': 'pkp-action/1', 'id': 'fall', 'characterId': 'hyangdani', 'label': '꽈당',
        'description': '사르르 주저앉아 울먹이다 눈물을 닦고, 웃으며 다소곳이 일어나기', 'duration': END,
        'states': {'T1': T1, 'T2': T2, 'T1R': T3}, 'floor': FLOOR,
        'keep': list(IDLE_LAYERS), 'windows': windows, 'parts': parts,
        'tracks': {name: [[round(k[0], 4), *k[1:]] for k in track] for name, track in tracks.items()},
    }
    (OUT / 'motion.json').write_text(json.dumps(motion, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(len(parts), 'parts', sum(f.stat().st_size for f in images.glob('*.png')) // 1024, 'KB,', (OUT / 'motion.json').stat().st_size // 1024, 'KB of motion')
    print('changes', a1, a2, a3, a4, b1, b2, b3)
