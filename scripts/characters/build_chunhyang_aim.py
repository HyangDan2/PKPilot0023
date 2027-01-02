#!/usr/bin/env python3
"""Build the HD2Cops aims of Chunhyang to both sides: assets/characters/chunhyang/cops-left20, -left40, -right20 and -right40.

usage: build_chunhyang_aim.py [--still out.png]
The art is sources/chunhyang/gemini-pistol/<aim> (kept on the Mac), each part at its own place on the canvas. To the right she stands as in the
front shot, to the far left as its mirror image. The arms at 20 degrees come from the approved key pictures, which art.json lists as `both`.
The pistol is a layer of its own behind the hands. Every aim wears the earring of the front shot and one chain as bracelet.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.interpolate import CubicSpline

import build_chunhyang_cops as fire
from build_chunhyang_cops import LUMA, SRC, curve, matched, over, part, shadow, smooth, soft, write
from chunhyang_gear import GAP, black, dull, foot, kicks, lower, sewn, stitched, tolerance
from build_hyangdani_cops import H, SIZE, W, xx, yy

turned = lambda image: tuple(a[:, ::-1] for a in image)
blur = lambda mask, size=.8: nd.gaussian_filter(mask.astype(float), size)
inside = lambda box: (xx >= box[0]) & (xx < box[2]) & (yy >= box[1]) & (yy < box[3])
SHIFT = 364      # a left aim is the mirrored stance, so she stands this much further right than in the front shot: the pistol has room
BEHIND = (1030, 680), (1200, 680), (1200, 787), (1160, 789), (1130, 777), (1082, 753), (1062, 736), (1045, 711)      # the top of the skirt does not show behind the cincher
LEGS = {'left': 7, 'right': 9}      # the legs of the left aim of 20 degrees come in this much under the new skirt
LACES = (1093, 774), (994, 767), (994, 841), (1035, 855), (1073, 868), (1096, 862), (1111, 841)
STRAP = (1100, 779), (1130, 785), (1165, 798), (1190, 802), (1180, 822), (1140, 818), (1100, 815)      # from the cincher to the pouches
STUD = 984.5, 392.3      # the earring on the key picture of the front shot
AIMS = {
    'left_40': {'label': '왼쪽 깊이 조준', 'text': '왼쪽 깊이 40도 겨누고 세 발 쏘기', 'order': 160, 'side': -1, 'key': 'key_pistol_left_40_lean.png', 'gun': (105, 310, 285, 505),
                'grip': (225, 475), 'elbow': (300, 778), 'neck': (683, 480), 'stud': (510, 434), 'lacing': LACES, 'strap': STRAP,
                'touch': ((338, 784, 130, 24, .7), (653, 795, 190, 64, .7)),
                'shoulder': (455, 600), 'bridge': ((253, 590), (.654, .757), -25, 11, (-25, 32), (-32, 24.5)), 'chain': ((233, 617), (226.5, 604), (229, 590), (236, 579), (247, 570.5), (259, 567), (270, 570), (277, 579))},
    'left_20': {'label': '왼쪽 조준', 'text': '왼쪽 20도 겨누고 세 발 쏘기', 'order': 150, 'side': -1, 'key': 'key_pistol_left_20_lean.png', 'gun': (335, 262, 462, 455),
                'grip': (400, 425), 'elbow': (347, 753), 'neck': (763, 470), 'stud': (593.5, 397), 'lacing': LACES,
                'touch': ((363, 762, 120, 24, .7), (703, 785, 190, 64, .7)),
                'shoulder': (522, 560), 'bridge': ((383, 560), (0, 1), -28, 12, (-20.5, 31.5), (-27.5, 30)), 'chain': ((353, 566), (356, 553), (366, 543.5), (382, 538), (397, 537), (409, 543), (415, 553), (415, 563))},
    'right_20': {'label': '오른쪽 조준', 'text': '오른쪽 20도 겨누고 세 발 쏘기', 'order': 170, 'side': 1, 'key': 'key_pistol_right_20.png', 'gun': (1190, 250, 1330, 460),
                 'grip': (1250, 440), 'elbow': (1318, 750), 'neck': (900, 470), 'stud': (1069.5, 397), 'lacing': ((570, 774), (669, 767), (669, 841), (628, 855), (590, 871), (567, 864), (552, 841)),
                'touch': ((1300, 762, 120, 24, .7), (960, 785, 190, 64, .7)),
                 'shoulder': (1112, 560), 'wrist': (.78, -.62), 'under': ((1199, 560.5), (1224, 540), 574), 'chain': ((1187, 493), (1189, 508), (1194, 525), (1200, 542), (1207, 557))},
    'right_40': {'label': '오른쪽 깊이 조준', 'text': '오른쪽 깊이 40도 겨누고 세 발 쏘기', 'order': 180, 'side': 1, 'key': 'key_pistol_right_40.png', 'gun': (1370, 300, 1560, 590),
                 'grip': (1440, 480), 'elbow': (1345, 770), 'neck': (980, 480), 'stud': (1153, 434), 'lacing': ((570, 774), (669, 767), (669, 841), (628, 855), (590, 871), (567, 864), (552, 841)),
                'touch': ((1325, 784, 130, 24, .7), (1010, 795, 190, 64, .7)),
                 'shoulder': (1180, 600), 'wrist': (.87, -.49), 'under': ((1346, 599.5), (1367, 586), 609), 'chain': ((1348, 531), (1347, 545), (1348.5, 565), (1352, 585), (1356, 598))},
}


def picture(name):
    return np.asarray(Image.open(SRC / name).convert('RGB').resize(SIZE, Image.LANCZOS)).astype(float)


def spread(colour, solid, reach):
    """The colour of the pixels `solid` goes on past their edge, up to `reach` pixels."""
    gap, near = nd.distance_transform_edt(~solid, return_indices=True)
    return np.where((gap > 0)[..., None], colour[near[0], near[1]], colour), gap <= reach




def split(image, box):
    """The pistol, which goes on a little behind the fingers, and the arms without it."""
    colour, alpha = image
    green = ((colour[..., 2] < .64 * colour[..., 1] - 4) & (colour[..., 1] > .5 * colour[..., 0])) | (inside(box) & (colour @ LUMA < 120) & (colour[..., 1] > .97 * colour[..., 0]) & (colour[..., 1] > colour[..., 2] + 4))      # seen between the fingers
    red, bright = colour[..., 0], colour @ LUMA > 70
    brown = np.dstack([np.where(bright, .5 * red, red), np.where(bright, .22 * red, .55 * red), np.where(bright, .2 * red, colour[..., 2])])
    colour = np.where(green[..., None], brown, colour)
    cold = (colour[..., 2] > colour[..., 0] + 6) & (colour @ LUMA > 90)
    colour = np.where(cold[..., None], (colour @ LUMA)[..., None], colour)
    warm, light = colour[..., 0] - colour[..., 2], colour @ LUMA
    area = inside(box) & (alpha > .5)
    dark = area & (((warm < 30) & (light < 165)) | ((warm >= 30) & (light < 78)))
    core = nd.binary_opening(dark, iterations=3)
    labels, count = nd.label(core)
    sizes = nd.sum(core, labels, range(count + 1))
    sizes[0] = 0
    gun = nd.binary_closing(nd.binary_dilation(sizes[labels] > 250, iterations=4, mask=dark), iterations=2) & area
    holes, count = nd.label(~gun)
    gun |= (nd.sum(~gun, holes, range(count + 1))[holes] < 90) & area & (warm < 24)
    hands = (alpha > .5) & ~gun
    hands = nd.binary_opening(hands, iterations=2)
    labels, count = nd.label(hands & inside(box))      # a fingertip at the trigger goes with the pistol
    tips = np.isin(labels, [n for n in range(1, count + 1) if (labels == n).sum() < 900 and not (nd.binary_dilation(labels == n, iterations=2) & hands & (labels != n)).any()])
    hands &= ~tips
    gun |= nd.binary_closing(gun | tips, iterations=3) & (alpha > .5) & ~hands
    far, _ = spread(colour, nd.binary_erosion(gun & ~nd.binary_dilation(tips, iterations=2), iterations=2), 0)
    under = nd.binary_dilation(gun, iterations=9) & nd.binary_dilation(hands, iterations=3) & (alpha > .5)
    under = (gun & under) | (under & (nd.distance_transform_edt(alpha > .5) > 7))      # away from the outline of the hands, or the kick would show it
    whole = gun | under
    own = gun & ~nd.binary_dilation(hands, iterations=2)      # at the hands its edge has some of their colour
    pistol = np.where(own[..., None], colour, far), np.where(under, blur(whole), alpha * whole)
    beside = nd.binary_dilation(gun, iterations=7)      # only here the arms need a new edge
    clean, _ = spread(colour, hands, 0)
    return pistol, (np.where(beside[..., None], clean, colour), np.where(beside, np.minimum(alpha, blur(hands, .6)), alpha))


def bridged(image, centre, along, v0, v1, upper, lower):
    """The wrist between two places along the arm painted again from what is above and below, without the jewellery drawn there.

    `upper` and `lower`: the left and the right edge of the arm at v0 and v1, across from the centre."""
    data = np.dstack([image[0] * image[1][..., None], image[1]])
    (cx, cy), (ax, ay) = centre, along
    across, v = (xx - cx) * ay - (yy - cy) * ax, (xx - cx) * ax + (yy - cy) * ay
    t = ((v - v0) / (v1 - v0)).clip(0, 1)
    left, right = (upper[i] + (lower[i] - upper[i]) * t for i in (0, 1))
    u = (across - left) / (right - left)

    def row(at, ends):
        w = ends[0] + u * (ends[1] - ends[0])
        return np.dstack([nd.map_coordinates(data[..., c], [cy - w * ax + at * ay, cx + w * ay + at * ax], order=1) for c in range(4)])
    new = row(v0, upper) * (1 - t[..., None]) + row(v1, lower) * t[..., None]
    data = np.where(((v > v0) & (v < v1) & (u > -.35) & (u < 1.1))[..., None], new, data)
    return data[..., :3] / np.maximum(data[..., 3], 1e-3)[..., None], data[..., 3]


def line(points, step=.25):
    """Evenly spaced points of a smooth curve through `points`."""
    points = np.array(points, float)
    at = np.r_[0, np.cumsum(np.hypot(*np.diff(points, axis=0).T))]
    return CubicSpline(at, points)(np.arange(0, at[-1], step))


def chain(path):
    """The chain of the far right aim laid along `path`, so that every bracelet has the same links."""
    source, alpha = part('right_40_arms')
    old, new, half = line(((1350, 531), (1348.5, 545), (1348.8, 565), (1351, 585), (1354.5, 598))), line(path), 6.5
    normal = lambda p: np.gradient(p, axis=0)[:, ::-1] * (1, -1) / np.hypot(*np.gradient(p, axis=0).T)[:, None]
    x0, y0 = np.floor(new.min(0) - 10).astype(int)
    x1, y1 = np.ceil(new.max(0) + 10).astype(int)
    gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
    delta = np.dstack([gx, gy])[:, :, None] - new[None, None]
    near = (delta ** 2).sum(-1).argmin(-1)
    side = (np.take_along_axis(delta, near[..., None, None], 2)[:, :, 0] * normal(new)[near]).sum(-1)
    along = (near * (len(old) - 1) / (len(new) - 1)).round().astype(int)
    spot = old[along] + normal(old)[along] * (side * 1.35)[..., None]
    cool = (source[..., 0] - source[..., 2] < 20) * alpha
    read = lambda a: nd.map_coordinates(a, [spot[..., 1], spot[..., 0]], order=1)
    colour, out = np.zeros((H, W, 3)), np.zeros((H, W))
    colour[y0:y1, x0:x1] = np.dstack([read(source[..., c]) for c in range(3)])
    ends = (near > 0) & (near < len(new) - 1)
    out[y0:y1, x0:x1] = read(blur(cool, .5)) * (np.abs(side * 1.35) < half) * ends
    colour = (18 + .74 * colour.mean(-1, keepdims=True)) * np.array((.99, .98, 1.0))      # silver, as soft as on the front shot
    return colour, out.clip(0, 1)


def unworn(image, path, along):
    """The arm without the bracelet drawn with it: what is on both sides, in the direction of the arm, goes on over it."""
    data = np.dstack([image[0] * image[1][..., None], image[1]])
    path = line(path)
    path = np.vstack([path[:1] - (path[40:41] - path[:1]) * 1.2, path, path[-1:] + (path[-1:] - path[-41:-40]) * .9])
    middle = np.interp(yy, path[:, 1], path[:, 0])
    steep = (path[-1, 0] - path[0, 0]) / (path[-1, 1] - path[0, 1])
    ux, uy = along
    off = (xx - middle) / (ux - steep * uy)      # how far along the arm from the middle of the chain
    near, far = -8, 11
    t = (off - near) / (far - near)
    read = lambda s: np.dstack([nd.map_coordinates(data[..., c], [yy + (s - off) * uy, xx + (s - off) * ux], order=1) for c in range(4)])
    here = (t > 0) & (t < 1) & (yy > path[0, 1]) & (yy < path[-1, 1])
    data = np.where(here[..., None], read(near) * (1 - t[..., None]) + read(far) * t[..., None], data)
    return data[..., :3] / np.maximum(data[..., 3], 1e-3)[..., None], data[..., 3]


def earring(stud, side):
    """The stud and the bar of the approved front shot, mirrored when she looks to the left."""
    key = picture('key_pistol_fire_final.png')
    k = 4
    gy, gx = np.mgrid[0:60 * k, -12 * k:12 * k] / k      # finer than the canvas, for round edges
    capsule = np.hypot(gx - np.interp(gy, (15, 58), (-1.4, -2.7)), gy - gy.clip(18.6, 54.2)) < 3.6
    link = (np.abs(gx + .9) < .9) & (gy > 8) & (gy < 16)
    shape = (np.hypot(gx, gy - 4.7) < 4.4) | capsule | link
    alpha = nd.gaussian_filter(shape.astype(float), 1.6).reshape(60, k, 24, k).mean((1, 3))
    oy, ox = np.mgrid[0:60, -12:12]
    look = np.dstack([nd.map_coordinates(key[..., c], [oy + STUD[1] - 4.7, ox + STUD[0]], order=1) for c in range(3)])
    look = np.repeat((look @ LUMA)[..., None], 3, 2) * (1.07, 1.06, 1.09)      # silver, without the red of the ear behind it
    look[9:15, 10:13] = 90
    if side < 0:
        look, alpha = look[:, ::-1], alpha[:, ::-1]
    colour, out = np.full((H, W, 3), 120.), np.zeros((H, W))
    x, y = int(round(stud[0])) - 12, int(round(stud[1] - 4.7))
    colour[y:y + 60, x:x + 24], out[y:y + 60, x:x + 24] = look, alpha
    return colour, out


def bare(head, hair, aim):
    """The head without the earring drawn with it: skin goes on where the cheek is, and nothing stays beside it."""
    colour, alpha = head
    if aim == 'right_20':
        gone, beside = soft((1061, 402), (1077, 402), (1075, 462), (1060, 462)), soft((1081, 416), (1064, 437), (1058, 443), (1058, 470), (1081, 470))
    elif aim == 'right_40':
        gone, beside = soft((1145, 437.5), (1160, 437.5), (1160, 506), (1145, 506)), soft((1176, 442), (1149, 476), (1143, 482), (1143, 510), (1176, 510))
        alpha = alpha + (np.minimum(alpha, hair[1]) - alpha) * ((yy - 395) / 40).clip(0, 1) * (xx > 1158)      # the side hair ends blunt, as on the key picture
    else:
        return head
    skin = (alpha > .9) & (gone < .02) & (colour[..., 0] - colour[..., 2] > 35) & (colour @ LUMA > 165)
    fill, _ = spread(colour, skin, 0)
    fill = nd.gaussian_filter(fill, (2, 2, 0))
    return colour * (1 - gone[..., None]) + fill * gone[..., None], alpha * (1 - beside)


def leaned(leg, far, more):
    """A leg `far` pixels further right, and its thigh `more` than that, up to the hem."""
    t = ((1560 - yy) / 320).clip(0, 1)
    at = [yy, xx - far - more * t * t * (3 - 2 * t)]
    read = lambda a: nd.map_coordinates(a, at, order=1)
    alpha = read(leg[1])
    return np.dstack([read(leg[0][..., c] * leg[1]) for c in range(3)]) / np.maximum(alpha, 1e-3)[..., None], alpha


def holstered(torso):
    """The clothes of the left aim of 20 degrees with the holster of the other left aim, the same as everywhere else."""
    other = soft((784, 795), (800, 795), (862, 795), (880, 850), (892, 862), (884, 890), (845, 1040), (755, 1040), (768, 870), (788, 845))
    mine = soft((779, 768), (800, 764), (838, 762), (838, 712), (884, 712), (880, 800), (876, 830), (852, 1012), (768, 1012), (772, 850), (779, 830))
    other = np.maximum(other, soft((1118, 730), (1330, 730), (1330, 920), (1150, 920), (1146, 800)) * (1 - soft((1000, 700), (1118, 760), (1131, 780), (1112, 822), (1000, 800))))
    mine = np.maximum(mine, soft((1165, 765), (1330, 765), (1330, 930), (1165, 930)))      # and the pouches
    colour, alpha = part('lean_40_torso')
    torso = over((torso[0], torso[1] * (1 - other)), (picture('key_pistol_left_40_lean.png'), soft(*STRAP)))
    return over(torso, (colour, alpha * mine))


def build(aim):
    plan, key = AIMS[aim], picture(AIMS[aim]['key'])
    front = {name: image for name, image, *_ in fire.build()[0]}
    left = plan['side'] < 0
    twin = aim.replace('left', 'right')      # the head and the hair of a left aim are those of the right aim, mirrored
    torso = part(aim.replace('left', 'lean') + '_torso')
    hair, head = part(f'{twin}_hair_back'), part(f'{twin}_head')
    head = bare(head, hair, twin)
    skirt, legs, counter = front['fire_skirt'], [front['fire_leg_left'], front['fire_leg_right']], front['fire_counter']
    if left:
        hair, head, skirt, counter = (turned(image) for image in (hair, head, skirt, counter))
        far = picture('key_pistol_left_40_lean.png')
        end, tail = soft((827, 909), (869, 902), (885, 920), (876, 956), (827, 965))[..., None], soft((777, 958), (821, 958), (824, 991), (777, 991))      # the chain ends at the holster, without one more gem
        skirt = skirt[0] * (1 - end) + far * end, skirt[1] * (1 - tail)
        if aim == 'left_20':
            legs = [leaned(part(f'left_20_leg_{side}'), 397, LEGS[side]) for side in ('left', 'right')]
            torso = holstered(torso)
        else:
            legs = [turned(legs[1]), turned(legs[0])]
        legs = [matched(leg, key, skirt) for leg in legs]
    arms = part(aim.replace('left', 'lean') + '_arms')
    pistol, arms = split(arms, plan['gun'])
    if 'bridge' in plan:
        arms = bridged(arms, *plan['bridge'])
    if 'wrist' in plan:
        arms = unworn(arms, plan['chain'], plan['wrist'])
        (x0, y0), (x1, y1), low = plan['under']      # the end of the old bracelet that hung below the arm
        below = (xx > x0) & (xx < x1) & (yy > y0 + (y1 - y0) * (xx - x0) / (x1 - x0) + 2.5) & (yy < low)
        arms = arms[0], arms[1] * ~below
    if 'shoulder' in plan:      # the shoulder ends well inside the sleeve, so that it stays covered when the arms turn
        (x, y), deep = plan['shoulder'], nd.distance_transform_edt(torso[1] > .5)
        arms = arms[0], arms[1] * ~(((xx > x) if left else (xx < x)) & (yy < y) & (deep > 0) & (deep < 22))
    if 'chain' in plan:
        arms = over(arms, chain(plan['chain']))
    torso = sewn(black(torso), plan['side'])
    holes = soft((960, 690), (1060, 700), (1110, 860), (1020, 870), (975, 790)) if left else soft((703, 690), (603, 700), (553, 860), (643, 870), (700, 790))
    torso = dull(torso[0], holes), torso[1]
    if not left:
        for x, y in ((843, 869), (885, 894)):      # the snaps of the pouches
            torso = torso[0] * (1 + .3 * (np.hypot(xx - x, (yy - y) * .8) < 5.5))[..., None], torso[1]
    lacing = soft(*plan['lacing'])
    if 'strap' in plan:
        lacing = np.maximum(lacing, soft(*plan['strap']))
    contact = np.zeros((H, W))
    for x, y, rx, ry, depth in plan['touch']:
        contact = np.maximum(contact, depth * np.exp(-2.2 * (((xx - x) / rx) ** 2 + ((yy - y) / ry) ** 2)))
    contact[contact < .012] = 0
    behind = soft(*(BEHIND if left else [(W - 1 - x, y) for x, y in BEHIND]))
    skirt = skirt[0], skirt[1] * (1 - behind)
    if aim.endswith('20'):      # no jaw where the key picture shows the wall or the hair
        jaw = inside((598, 415, 662, 480) if left else (W - 662, 415, W - 598, 480)) & (key[..., 0] - key[..., 2] < 24)
        head = head[0], head[1] * (1 - blur(nd.binary_opening(jaw, iterations=1)))
    hip, waist = ((1014, 1235), (944, 880)) if left else ((650, 1235), (720, 880))
    n = f'aim_{aim.replace("_", "")}'
    return [      # name, picture, pivot, parent, breath, from back to front
        (f'{n}_counter', counter, hip, None, 0),
        ('shadow', shadow(np.maximum(legs[0][1], legs[1][1])), hip, None, 0),
        (f'{n}_contact', (np.full((H, W, 3), (12., 8., 20.)), contact), hip, None, 0),
        (f'{n}_leg_left', legs[0], foot(legs[0]), None, 0),
        (f'{n}_leg_right', legs[1], foot(legs[1]), None, 0),
        (f'{n}_pistol', pistol, plan['grip'], f'{n}_arms', 0),
        (f'{n}_arms', arms, plan['elbow'], None, 0),
        (f'{n}_skirt', skirt, hip, None, 0),
        (f'{n}_head', head, plan['neck'], f'{n}_torso', 1),
        (f'{n}_earring', earring(plan['stud'], plan['side']), plan['stud'], f'{n}_head', 1),
        (f'{n}_torso', torso, waist, f'{n}_skirt', 1),
        (f'{n}_lacing', (stitched((dull(black((key, np.ones((H, W))))[0], holes), np.ones((H, W))), plan['side'])[0], lacing), waist, f'{n}_torso', 0),
        (f'{n}_hair_back', hair, plan['neck'], f'{n}_head', 1),
    ], key


def tracks(aim, layers):
    total, shots, side, n = 4.8, [2.9 + GAP * i for i in range(3)], AIMS[aim]['side'], f'aim_{aim.replace("_", "")}'
    look = lambda t: smooth(.3, 1, t) - 2 * smooth(1.2, 1.9, t) + smooth(2.1, 2.7, t)      # a little to one side and to the other, then steady
    kick, hips, knees = kicks(shots)
    feet = {leg: pivot for name, _, pivot, *_ in layers for leg in ('left', 'right') if name == f'{n}_leg_{leg}'}
    late = lambda t: look(t - .09) - look(t)
    parts = {
        'skirt.rotate': lambda t: .45 * hips(t) * side,
        'torso.rotate': lambda t: .35 * look(t) - (.45 * kick(t) + .55 * hips(t)) * side,
        'torso.y': lambda t: 3 * kick(t),
        'head.rotate': lambda t: .9 * look(t) - 1.1 * kick(t) * side,
        'arms.rotate': lambda t: .9 * look(t) - 1.8 * kick(t) * side,
        'pistol.rotate': lambda t: 1.5 * look(t) - 3.4 * kick(t) * side,
        'pistol.x': lambda t: -8 * kick(t) * side,
        'pistol.y': lambda t: 1.5 * kick(t),
        'earring.rotate': lambda t: 7 * late(t) - 1.2 * look(t) + 5 * kick(t - .05) * side,
    }
    parts = {**lower(n, feet, 1235, hips, knees, -15 * side, 9), **{f'{n}_{name}': f for name, f in parts.items()}}
    return {name: curve(f, 4.5, tolerance(name), total) for name, f in parts.items()}


def made(aim):
    layers, key = build(aim)
    picture_ = np.full((H, W, 3), (200., 200., 210.)), np.ones((H, W))
    for _, image, *_ in layers:
        picture_ = over(picture_, image)
    plan, hair = AIMS[aim], f'aim_{aim.replace("_", "")}_hair_back'
    write(layers, {'format': 'pkp-action/1', 'id': f'cops-{aim.replace("_", "")}', 'characterId': 'chunhyang', 'label': plan['label'], 'group': 'HD2Cops', 'order': plan['order'],
                   'description': plan['text'], 'duration': 4.8, 'loop': True, 'tracks': tracks(aim, layers)}, {hair: fire.FLOW['fire_hair_back']},
          {'originY': 140, 'span': 720, 'anchor': [560, 860], 'centerX': 884 if plan['side'] < 0 else 780, 'chestWidth': .004, 'chestLift': 2.6, 'headLift': 3, 'period': 3.6}, 140)
    return np.hstack([key, picture_[0]]).round().clip(0, 255).astype('uint8')


def main():
    with ProcessPoolExecutor(4) as pool:
        both = list(pool.map(made, AIMS))
    if '--still' in sys.argv:
        Image.fromarray(np.vstack(both)).save(sys.argv[sys.argv.index('--still') + 1])


if __name__ == '__main__':
    main()
