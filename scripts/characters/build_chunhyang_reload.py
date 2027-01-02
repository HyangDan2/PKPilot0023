#!/usr/bin/env python3
"""Build the HD2Cops reload of Chunhyang: assets/characters/chunhyang/cops-reload, 1.35 s as in the game, which plays it faster.

Body and head are those of cops-cover. The pistol is never drawn with a hand: body, slide and magazine are layers of their own.
Both arms are complete drawings that are bent at elbow and wrist (chunhyang_limb.py), so nothing can come apart at a joint. The left arm
has four drawings; where one follows the other, both are bent to the same shoulder, elbow and wrist.
"""
import math
import sys
from multiprocessing import Pool

import numpy as np
from scipy import ndimage

import build_chunhyang_cover as cover
import chunhyang_limb as limb
import chunhyang_load_parts as load
from build_chunhyang_cops import over, write
from build_hyangdani_cops import H, W, curve, smooth, xx, yy

LENGTH, REST = 1.35, 1.0             # the movement, and a pause so that it can loop in the studio
HIP, NECK, FLOOR = (853, 1859), (808, 1390), 2400
GRIP, UP = load.GRIP, load.UP         # the top of the grip while the arm is up, and how far the forearm goes up
OUT_, IN_, SNAP = .2, .72, .98       # magazine out, magazine in, slide forward


def turned(x, y, angle=UP):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return c * x - s * y, s * x + c * y


def keys(points, linear=False):
    def value(t):
        if t <= points[0][0]:
            return points[0][1]
        for (a, v), (b, w) in zip(points, points[1:]):
            if t <= b:
                u = (t - a) / (b - a)
                return v + (w - v) * (u if linear else u * u * (3 - 2 * u))
        return points[-1][1]
    return value


jolt = lambda t: sum(math.exp(-(t - s) / .05) for s in (IN_, SNAP) if t >= s)
look = keys([(0, 0), (.1, 0), (.2, -1), (.42, -1), (.52, 0), (.74, 0), (.84, 1), (1.12, 1), (1.35, 0)])
sway = keys([(0, 0), (.05, 0), (.32, -1), (.44, -1), (.66, .55), (.84, .7), (.97, 1), (1.12, .6), (1.35, 0)])
MIDDLE = 965, 1661                   # of the magazine in the grip
fore = keys([(0, 0), (.2, UP), (1.08, UP), (1.35, 0)])      # of the right forearm, 0 down and UP raised

# The left arm: time, elbow, wrist, turn of the hand, for each drawing. The shoulder stays where it is.
LEFT = (1015, 1560)
DRAWN = {'rest': ((1010, 1560), (1050, 1760), (1020, 1850)), 'pouch': ((1020, 1575), (1095, 1765), (800, 1840)),
         'push': ((1015, 1560), (1080, 1795), (950, 1765)), 'rack': ((1010, 1560), (1204, 1752), (1095, 1565))}
PATH = {'rest': [(0, (1050, 1760), (1020, 1850), 0), (.08, (1080, 1775), (975, 1862), 25)],
        'pouch': [(.08, (1085, 1775), (975, 1865), -30), (.18, (1105, 1778), (890, 1875), -14), (.3, (1095, 1775), (800, 1905), 0), (.36, (1095, 1775), (800, 1905), 0),
                  (.46, (1105, 1780), (862, 1872), -14), (.56, (1122, 1792), (985, 1862), -38), (.62, (1128, 1795), (1022, 1846), -48)],
        'push': [(.62, (1160, 1830), (1050, 1806), 8), (.72, (1170, 1785), (1050, 1756), 8),
                 (.75, (1172, 1791), (1052, 1762), 8), (.8, (1182, 1774), (1080, 1748), 4)],
        'rack': [(.8, (1172, 1776), (1106, 1690), -10), (.86, (1204, 1745), (1098, 1562), 0), (.97, (1188, 1752), (1052, 1566), 0), (1.02, (1180, 1760), (1040, 1590), -6), (1.1, (1165, 1775), (1062, 1690), -34),
                 (1.18, (1122, 1778), (1036, 1802), -62)],
        'rest2': [(1.18, (1080, 1772), (1035, 1822), 12), (1.3, (1050, 1760), (1020, 1850), 0)]}
CUTS = [0, .03, .06, .08, .11, .145, .18, .22, .26, .3, .38, .42, .46, .5, .53, .56, .59, .62, .655, .69, .72, .77, .8, .83, .86, .9, .935, .97, 1.02, 1.06, 1.1, 1.14, 1.18, 1.22, 1.26, 1.3]
ANGLES = [n * 2.5 for n in range(-1, 26)]      # of the right elbow: only this small piece has cuts, upper arm and forearm stay one picture each
# The new magazine: time, middle, angle. First it is in the fingers, then it stands on the palm, then it is in the grip.
SEAT = [(.34, -250, 185, 8), (.4, -250, 112, 8), (.46, -192, 78, 4), (.56, -62, 112, 0), (.62, -8, 78, 0), (.72, 0, 0, 0)]


def between(points, t):
    values = lambda p: [*p[1], *p[2], p[3]] if isinstance(p[1], tuple) else list(p[1:])
    if t <= points[0][0]:
        return values(points[0])
    for a, b in zip(points, points[1:]):
        if t <= b[0]:
            u = (t - a[0]) / (b[0] - a[0])
            return [v + (w - v) * u * u * (3 - 2 * u) for v, w in zip(values(a), values(b))]
    return values(points[-1])


def drawing(t):
    return next(name for name, path in reversed(PATH.items()) if t >= path[0][0])


def place(t):
    return 'back' if t < .08 or t >= 1.18 else 'mid' if t < .2 or t >= 1.13 else 'front'


def left_cut(job):
    """Upper arm and forearm of one moment. The upper arm goes on below the forearm, so there is no edge between them."""
    t, pictures = job
    name = drawing(t)
    image, drawn = pictures[name.strip('2')], DRAWN[name.strip('2')]
    ex, ey, wx, wy, turn = between(PATH[name], t)
    wanted = LEFT, (ex, ey), (wx, wy), turn
    if name == 'rack':      # drawn folded, so the two parts are bent one by one
        upper, fore = image
        # The source upper arm ends just above the crease. Its rounded tip
        # sits behind the forearm, even when the wrist crosses the grip.
        bone = limb.bone((1020, 1575), (1064, 1743), LEFT, (ex, ey))
        back = limb.bent(upper, [bone], lambda P: [np.ones(len(P))])
        return back, limb.wrist(fore, drawn, wanted)
    whole = limb.reach(image, drawn, wanted)
    if place(t) == 'back':
        return whole, None
    s, e, w = (np.array(p, float) for p in drawn)
    P = np.stack([xx, yy], -1).reshape(-1, 2).astype(float)
    k = limb.across(P, s, e, w, 3).reshape(H, W)
    return whole, limb.reach((image[0], image[1] * k), drawn, wanted)


BEND, SOFT = (.88, .47), 40             # the line across the right elbow, and how far the bend reaches from it


def right_part(image, which):
    """One drawing of the right arm for the whole movement: two drawings would flicker, because their light differs."""
    u = (xx - load.ELBOW[0]) * BEND[0] + (yy - load.ELBOW[1]) * BEND[1]
    mask = {'upper': limb.ease((-u - SOFT) / 12), 'fore': limb.ease((u - SOFT) / 12), 'elbow': np.clip((SOFT + 34 - abs(u)) / 2, 0, 1)}[which]
    return image[0], image[1] * mask


def right_cut(job):
    angle, arm = job
    piece = limb.elbow(right_part(arm, 'elbow'), load.ELBOW, BEND, -angle, SOFT)
    if angle < 10:
        return piece
    # Where the skin folds, the inner bend would be a notch: flesh fills it, with the soft edge and the thin line of the drawing.
    whole = load.stacked(load.stacked(piece, right_part(arm, 'upper')), load.moved(right_part(arm, 'fore'), turn=-angle, about=load.ELBOW))
    x0, x1, y0, y1 = 600, 960, 1560, 1920
    window = lambda a: a[y0:y1, x0:x1]
    solid_ = window(whole[1]) > .5
    size = 46 * limb.ease(angle / 50)
    grown = ndimage.distance_transform_edt(~solid_) <= size
    closed = ndimage.distance_transform_edt(np.pad(grown, 1, constant_values=True))[1:-1, 1:-1] > size
    near = np.hypot(window(xx) - load.ELBOW[0], window(yy) - load.ELBOW[1]) < 125
    full = solid_ | closed & near
    deep = ndimage.distance_transform_edt(solid_) > 7
    at = ndimage.distance_transform_edt(~deep, return_distances=False, return_indices=True)
    skin = np.dstack([ndimage.gaussian_filter(window(whole[0])[tuple(at)][..., c], 5) for c in range(3)])
    flesh = np.zeros((H, W, 3)), np.zeros((H, W))
    flesh[0][y0:y1, x0:x1] = skin
    flesh[1][y0:y1, x0:x1] = limb.ease((ndimage.gaussian_filter((full & near).astype(float), 1.2) - .25) / .5)
    flesh = load.outlined(flesh, 2.2)
    calm = ndimage.distance_transform_edt(piece[1] > .5)      # the torn rim of the piece goes, the flesh takes its place
    u = (xx - load.ELBOW[0]) * .9 - (yy - load.ELBOW[1]) * .44      # the inner side of the elbow
    return load.stacked(flesh, (piece[0], piece[1] * np.where(u > 0, np.clip((calm - 3) / 4, 0, 1), 1)))


def build():
    layers, lids, _ = cover.build()
    named = {name: (picture, pivot, parent, breath) for name, picture, pivot, parent, breath in layers}
    picture = lambda name: named[name][0]
    old = load.stacked(picture('cover_arm_right'), picture('cover_hand_right'))
    gun = load.gun(GRIP, load.GUN_TURN)
    pouch, push, rack = (load.arm('load_arm_left_' + pose) for pose in ('pouch', 'mag', 'rack'))
    # Trace the two edges of the rack forearm, excluding remnants of the
    # painted upper arm above the bracelet and inside the elbow.
    edge = np.interp(yy[:, 0], [1500, 1531, 1563, 1610, 1632, 1650, 1675, 1700],
                     [995, 1018, 1040, 1074, 1092, 1110, 1139, 1170])[:, None]
    outer = np.clip((edge - xx) / 1.5, 0, 1)
    inner = np.clip((xx - 1042 - .45 * (yy - 1660)) / 1.5, 0, 1)
    rack_fore = load.moved((rack[0], rack[1] * outer * np.where(yy < 1660, 1, inner)), 86, 10)
    # Round the far end perpendicular to the tilted bone. A horizontal
    # cutoff leaves a visible step on the inside of the bent elbow.
    u, v = xx - 1051, yy - 1700
    past = u * .30 + v * .954 > 0
    tip = np.clip((43.5 - np.hypot(u, v)) / 2, 0, 1)
    rack_upper = load.outlined((pouch[0], pouch[1] * np.where(past, tip, xx > 960)))
    pictures = {'rest': picture('cover_arm_left'), 'pouch': pouch, 'push': push, 'rack': (rack_upper, rack_fore)}
    with Pool(8) as pool:
        rights = pool.map_async(right_cut, [(a, old) for a in ANGLES], 1)
        lefts = pool.map_async(left_cut, [(t, pictures) for t in CUTS], 1)
        rights, lefts = rights.get(), lefts.get()
    magazine = gun['mag']
    # The engine wants every track to start at 0, so what hangs on the raised forearm is laid down first.
    low_grip = turned(GRIP[0] - load.ELBOW[0], GRIP[1] - load.ELBOW[1])
    low_grip = low_grip[0] + load.ELBOW[0], low_grip[1] + load.ELBOW[1]
    down = lambda image, turn=UP: load.moved(image, turn=turn, about=load.ELBOW)
    body, rail, seated = (down(image) for image in (gun['body'], gun['slide'], magazine))
    hang = lambda where: [(f'load_left_{n:02}_{where}', lefts[n][1], LEFT, 'load_torso', 0) for n, t in enumerate(CUTS) if place(t) == where]
    # z order; the left upper arms are behind the shirt and the left forearms before everything
    return [
        ('shadow', picture('shadow'), HIP, None, 0),
        ('load_hair_back', picture('cover_hair_back'), (835, 1095), 'load_torso', 0),
        ('load_lower', picture('cover_lower'), (853, FLOOR), None, 0),
        *[(f'load_left_{n:02}_upper', cut[0], LEFT, 'load_torso', 0) for n, cut in enumerate(lefts)],
        ('load_torso', solid(picture('cover_torso')), HIP, None, 0),
        ('load_mag_old', seated, low_grip, 'load_gun', 0),
        ('load_mag_in', seated, low_grip, 'load_gun', 0),
        ('load_mag_push', magazine, MIDDLE, 'load_torso', 0),
        ('load_gun', body, load.ELBOW, 'load_torso', 0),
        ('load_slide', rail, low_grip, 'load_gun', 0),
        *hang('mid'),
        *[(f'load_elbow_{n:02}', cut, load.ELBOW, 'load_torso', 0) for n, cut in enumerate(rights)],
        ('load_right_upper', right_part(old, 'upper'), load.ELBOW, 'load_torso', 0),
        ('load_right_fore', right_part(old, 'fore'), load.ELBOW, 'load_torso', 0),
        ('load_sleeve', picture('cover_sleeve'), HIP, 'load_torso', 0),
        ('load_mag_hand', magazine, MIDDLE, 'load_torso', 0),
        *hang('front'),
        ('load_head', without_speck(picture('cover_head')), NECK, 'load_torso', 0),
        ('load_iris_right', picture('cover_iris_right'), NECK, 'load_head', 0),
        ('load_iris_left', picture('cover_iris_left'), NECK, 'load_head', 0),
        ('load_lids', lids['open'], NECK, 'load_head', 0),
    ], lids


def solid(image):
    """Nothing behind the shirt may shine through: small holes and thin places inside the outline are closed."""
    colour, alpha = image
    inside = ndimage.binary_erosion(ndimage.binary_fill_holes(ndimage.binary_closing(alpha > .5, iterations=3)), iterations=3)
    near = ndimage.distance_transform_edt(alpha < .9, return_distances=False, return_indices=True)
    thin = inside & (alpha < .9)
    return np.where(thin[..., None], colour[tuple(near)], colour), np.where(inside, 1, alpha)


def without_speck(image):
    """A bit of the collar bone was left on the head picture."""
    return image[0], image[1] * ~((xx > 870) & (xx < 905) & (yy > 1440) & (yy < 1500))


def smoothed(value, low, high):
    t = ((value - low) / (high - low)).clip(0, 1)
    return t * t * (3 - 2 * t)


def side(left, right):
    return lambda t: max(0, look(t)) * right + min(0, look(t)) * left


hips = lambda t: -20 * sway(min(t + .04, LENGTH)) * (1 - smooth(1.15, 1.35, t))
AXIS = math.radians(load.GUN_TURN + UP)
slide = lambda t: -46 * smooth(.84, .97, t) * (t < SNAP)      # along the barrel
fall = lambda t: max(0, t - OUT_)
dropped = lambda t: (-28 * min(1, fall(t) / .07), 150 * min(1, fall(t) / .07) + 6500 * max(0, fall(t) - .05) ** 2)      # out along the grip, then to the floor
raised = lambda t: fore(t) + 3 * jolt(t) * (t < SNAP)
MOVES = {
    'load_torso.rotate': lambda t: 3.6 * sway(t) + .5 * jolt(t),
    'load_torso.x': hips,
    'load_torso.y': lambda t: 4 * abs(hips(t)) / 20 + 7 * jolt(t),
    'load_head.rotate': lambda t: 7 * look(t - .03) + 1.2 * jolt(t),
    'load_hair_back.rotate': lambda t: -2.4 * sway(t - .07),
    'load_iris_right.x': side(13, 3.5), 'load_iris_right.y': side(5, 1.4),
    'load_iris_left.x': side(8, 3), 'load_iris_left.y': side(2, 1),
    'load_gun.rotate': lambda t: -raised(t),
    'load_right_fore.rotate': lambda t: -raised(t),
    **{f'load_elbow_{n:02}.rotate': lambda t, a=a: (a - raised(t)) / 2 for n, a in enumerate(ANGLES)},
    'load_slide.x': lambda t: slide(t) * math.cos(AXIS), 'load_slide.y': lambda t: slide(t) * math.sin(AXIS),
    'load_mag_old.x': lambda t: turned(*dropped(t))[0], 'load_mag_old.y': lambda t: turned(*dropped(t))[1],
    'load_mag_old.rotate': lambda t: 150 * max(0, fall(t) - .05),
    **{f'load_mag_{n}.{kind}': lambda t, i=i: between(SEAT, t)[i] for n in ('hand', 'push') for i, kind in enumerate(('x', 'y', 'rotate'))},
}


inside = lambda spans, t: any(a <= t < b for a, b in spans)


def shown(name, t):
    if name.startswith('load_left_'):
        return int(name[10:12]) == max(n for n, start in enumerate(CUTS) if t >= start - .012)
    if name.startswith('load_elbow_'):
        return int(name[11:13]) == min(range(len(ANGLES)), key=lambda n: abs(ANGLES[n] - raised(t)))
    spans = {'load_mag_old': (0, .55), 'load_mag_hand': (.35, .58), 'load_mag_push': (.58, IN_), 'load_mag_in': (IN_, 9)}
    return inside([spans[name]], t) if name in spans else True


def tracks(names):
    result = {}
    total = LENGTH + REST
    for name, f in MOVES.items():
        layer, kind = name.split('.')
        near = lambda t, f=f, layer=layer: f(t) if 0 < t < LENGTH - .001 and any(shown(layer, t + d) for d in (-.02, 0, .02)) else 0      # unseen parts rest, and all start and end at 0
        result[name] = curve(near, LENGTH, .02 if kind == 'rotate' else .1, total)
    steps = [n / 200 for n in range(int(LENGTH * 200) + 1)]
    for name in names:
        cue = [[0, int(shown(name, 0)), 'step']]
        for t in steps:
            if int(shown(name, t)) != cue[-1][1]:
                cue.append([t, int(shown(name, t)), 'step'])
        if len(cue) > 1 or not cue[0][1]:
            result[f'{name}.opacity'] = cue
    return result


def main():
    layers, lids = build()
    motion = tracks([name for name, *_ in layers])
    write(layers, {'format': 'pkp-action/1', 'id': 'cops-reload', 'characterId': 'chunhyang', 'label': '재장전', 'group': 'HD2Cops', 'order': 135,
                   'description': '탄창을 빼고 새 탄창을 끼운 뒤 슬라이드를 당기기', 'duration': LENGTH + REST, 'loop': True, 'tracks': motion}, {},
          {'originY': 1060, 'span': 890, 'anchor': [1560, 1900], 'centerX': 830, 'chestWidth': .004, 'chestLift': 2.6, 'headLift': 3.2, 'period': 4}, 1060, ('load_lids', lids))


if __name__ == '__main__':
    main()
