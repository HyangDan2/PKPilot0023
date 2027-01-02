#!/usr/bin/env python3
"""Build the HD2Cops rise of Chunhyang: assets/characters/chunhyang/cops-rise. Cover, three drawn cuts, front shot, and back.

usage: build_chunhyang_rise.py [--still out.png]
The art is sources/chunhyang/gemini-pistol/rise1, rise2 and rise3 (kept on the Mac): complete parts, each at its place on its key picture.
The parts get the light of the approved key pictures where those show them. Cover and front shot come from their own build scripts.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image
from scipy import ndimage as nd

import build_chunhyang_cops as fire
import build_chunhyang_cover as cover
from build_chunhyang_cops import SRC, over, part, write
from build_hyangdani_cops import H, SIZE, W, polygon, shadow, xx, yy

BOX = {1: (210, 740, 1370, 2480), 2: (130, 420, 1490, 2460), 3: (40, 190, 1560, 2470)}      # where each key picture stands on the character canvas
ORDER = {      # from back to front; what ends in _front is drawn once more where the key picture shows it above the clothes
    1: ('hair_back', 'arms', 'leg_left', 'leg_right', 'torso', 'skirt', 'torso_front', 'head', 'arms_front'),
    2: ('arm_left', 'leg_left', 'leg_right', 'arm_right', 'head', 'skirt', 'torso', 'hair_back'),
    3: ('arms', 'leg_left', 'leg_right', 'head', 'skirt', 'torso', 'hair_back', 'head_front'),
}
SLIT = (1166, 1722), (1144, 1665), (1118, 1612), (1180, 1660), (1222, 1704)      # cut 1, at the front of her left thigh; it is not seen from behind
soft = lambda *points, blur=1.5: polygon([(2 * x, 2 * y) for x, y in points], 1, blur)      # read on the key picture at half size
blur = lambda mask, size=1.5: nd.gaussian_filter(mask.astype(float), size)


def warped(image, x, y):
    """The picture read at other places: x and y say where each pixel comes from."""
    colour, alpha = image
    data = np.dstack([colour * alpha[..., None], alpha])
    out = np.dstack([nd.map_coordinates(data[..., c], [y, x], order=1) for c in range(4)])
    return out[..., :3] / np.maximum(out[..., 3], 1e-3)[..., None], out[..., 3]


def hair(image, top, end, axis, width):
    """Long hair from `top` down ends at `end` and is `width` as wide there, about the line `axis` = ((x, y), (x, y))."""
    low = np.where(image[1].max(1) > .5)[0].max()
    down = np.where(yy > top, top + (yy - top) * (low - top) / (end - top), yy)
    (x0, y0), (x1, y1) = axis
    line = lambda v: x0 + (x1 - x0) * (v - y0) / (y1 - y0)
    narrow = 1 - (1 - width) * ((yy - top) / (end - top)).clip(0, 1)
    return warped(image, np.where(yy > top, line(down) + (xx - line(yy)) / narrow, xx), down)


def placed(image, i):
    x0, y0, x1, y1 = BOX[i]
    data = np.dstack([image[0] * image[1][..., None], image[1] * 255]).astype('float32')
    small = np.dstack([np.asarray(Image.fromarray(data[..., c]).resize((x1 - x0, y1 - y0), Image.LANCZOS)) for c in range(4)])
    out = np.zeros((H, W, 4))
    out[y0:y1, x0:x1] = small
    a = (out[..., 3] / 255).clip(0, 1)
    a[a < .004] = 0
    return (out[..., :3] / np.maximum(a, 1e-3)[..., None]).clip(0, 255), a


def lit(parts, order, key, names, limit):
    """Skin and stockings have the light of the key picture where they are seen there, for example the shade under the hem."""
    top = np.zeros((H, W), int)
    for n, name in enumerate(order, 1):
        top[parts[name][1] > .5] = n
    for name in names:
        colour, alpha = parts[name]
        near = np.abs(nd.gaussian_filter(colour - key, (3, 3, 0))).max(-1) < limit
        seen = nd.binary_erosion(nd.binary_opening((top == 1 + order.index(name)) & (alpha > .95) & near, iterations=2), iterations=2)
        parts[name] = colour + (key - colour) * blur(seen, 1.5)[..., None], alpha


def in_front(image, key, area):
    """What of a part the key picture shows inside `area`."""
    colour, alpha = image
    same = (np.abs(nd.gaussian_filter(colour - key, (1.5, 1.5, 0))).max(-1) < 40) & (alpha > .5) & (area > .5)
    same = nd.binary_closing(nd.binary_opening(same, iterations=3), iterations=6) & (alpha > .5)
    labels, count = nd.label(same)
    sizes = nd.sum(same, labels, range(count + 1))
    same = nd.binary_fill_holes(sizes[labels] > 4000)
    return colour, alpha * blur(nd.binary_dilation(same, iterations=1), 1)


def cut(i):
    key = np.asarray(Image.open(SRC / f'key_pistol_rise{i}.png').convert('RGB').resize(SIZE, Image.LANCZOS)).astype(float)
    p = {name: part(f'rise{i}_{name}') for name in ORDER[i] if not name.endswith('_front')}
    if i == 1:
        sleeve = soft((340, 320), (475, 320), (475, 511), (467, 509), (460, 506.5), (440, 503), (420, 500), (406, 499), (396, 500), (340, 512), blur=.8)
        seen = in_front(p['arms'], key, xx > 1080)      # the left arm behind the chest
        p['arms_front'] = p['arms'][0], np.where(xx > 1080, seen[1], p['arms'][1]) * (1 - sleeve)
        p['arms_front'] = p['arms_front'][0], p['arms_front'][1] * (1 - soft((560, 320), (651, 320), (651, 440), (636, 446), (560, 446), blur=.8))
        c, a = p['head']      # the cap of hair runs out into the long hair
        p['head'] = c, a * (1 - ((yy / 2 - 205) / 45).clip(0, 1) * soft((380, 180), (462, 180), (474, 236), (474, 330), (380, 330), blur=4))
        c, a = p['torso']      # the shirt ends inside the skirt
        p['torso'] = c, a * (1 - blur(nd.binary_dilation((c.min(-1) > 100) & (yy > 1380), iterations=5), 1))
        p['torso_front'] = in_front(p['torso'], key, soft((290, 575), (425, 575), (425, 730), (290, 730)))
    if i == 2:
        wrist, flat = 452, .68      # the hand lies on the table, so it is seen shorter than it is
        p['arm_left'] = warped(p['arm_left'], xx, np.where(yy < wrist, wrist - (wrist - yy) / flat, yy))
        p['hair_back'] = hair(p['hair_back'], 420, 1040, ((880, 420), (660, 1240)), .66)
    if i == 3:
        p['hair_back'] = hair(p['hair_back'], 420, 800, ((880, 420), (790, 780)), .84)
        p['head_front'] = p['head'][0], p['head'][1] * soft((527, 120), (575, 120), (575, 222), (508, 222), (512, 205), (519, 180), (522, 140))
    lit(p, ORDER[i], key, [name for name in ORDER[i] if name.startswith('leg') or name == 'arms_front'], 80)
    if i == 1:
        p['skirt'], p['leg_left'] = fire.slit(p['skirt'], p['leg_left'], *SLIT)
    feet = placed((key, np.maximum(p['leg_left'][1], p['leg_right'][1])), i)[1]
    if i == 1:      # she kneels: one long shadow under shins and knees
        ground = np.zeros((H, W))
        for x, y, rx, ry, depth in ((830, 2318, 430, 44, .42), (420, 2400, 130, 26, .36), (1160, 2290, 150, 36, .3)):
            ground = np.maximum(ground, depth * np.exp(-2.2 * (((xx - x) / rx) ** 2 + ((yy - y) / ry) ** 2)))
        ground[ground < .012] = 0
        floor = np.full((H, W, 3), (24., 16., 48.)), ground
    else:
        floor = shadow(feet)
    result = [(f'rise_{i}_shadow', floor)]
    if i == 2:      # under the hand on the table
        x0, y0, x1, y1 = BOX[2]
        k = (x1 - x0) / W
        touch = .55 * np.exp(-2.2 * (((xx - x0 - 470 * k) / 82) ** 2 + ((yy - y0 - 385 * k) / 46) ** 2))
        touch[touch < .012] = 0
        result.append(('rise_2_contact', (np.full((H, W, 3), (12., 8., 20.)), touch)))
    return result + [(f'rise_{i}_{name}', placed(p[name], i)) for name in ORDER[i]]


def whole(layers):
    """One finished pose as one picture, and its shadow on the floor."""
    image = np.zeros((H, W, 3)), np.zeros((H, W))
    for name, picture, *_ in layers:
        if name not in ('shadow', 'fire_counter'):
            image = over(image, picture)
    return image, next(picture for name, picture, *_ in layers if name == 'shadow')


UP, STEP, DOWN, LENGTH = 1.1, .04, 2.58, 2.7


def tracks(names):
    shown = {'cover': [(0, UP), (DOWN + 3 * STEP, LENGTH)], 'aim': [(UP + 3 * STEP, DOWN)]}
    for i in (1, 2, 3):
        shown[f'rise_{i}'] = [(UP + (i - 1) * STEP, UP + i * STEP), (DOWN + (3 - i) * STEP, DOWN + (4 - i) * STEP)]
    result = {}
    for name in names:
        group = next(key for key in shown if name.startswith(key))
        cue = {0: 0}
        for start, end in shown[group]:
            cue[round(start, 3)] = 1
            cue[round(end, 3)] = 0
        if group == 'cover':
            cue[LENGTH] = 1
        result[f'{name}.opacity'] = [[t, v, 'step'] for t, v in sorted(cue.items())]
    return result


def made(what):
    if what == 'cover':
        return whole(cover.build()[0])
    if what == 'fire':
        layers, _ = fire.build()
        return *whole(layers), next(picture for name, picture, *_ in layers if name == 'fire_counter')
    return cut(what)


def main():
    with ProcessPoolExecutor(5) as pool:
        (standing, standing_floor, counter), (sitting, sitting_floor), *cuts = pool.map(made, ('fire', 'cover', 1, 2, 3))
    cuts = dict(enumerate(cuts, 1))
    hip = (600, 1235)
    layers = [('counter', counter, hip, None, 0), ('cover_shadow', sitting_floor, hip, None, 0), ('cover_whole', sitting, hip, None, 0)]
    for i in (1, 2, 3):
        layers += [(name, picture, hip, None, 0) for name, picture in cuts[i]]
    layers += [('aim_shadow', standing_floor, hip, None, 0), ('aim_whole', standing, hip, None, 1)]
    if '--still' in sys.argv:
        frames = []
        for group in ('cover', 'rise_1', 'rise_2', 'rise_3', 'aim'):
            image = np.full((H, W, 3), (200., 202., 214.)), np.ones((H, W))
            for name, picture, *_ in layers:
                if name == 'counter' or name.startswith(group):
                    image = over(image, picture)
            frames.append(image[0])
        Image.fromarray(np.hstack(frames).round().clip(0, 255).astype('uint8')).save(sys.argv[sys.argv.index('--still') + 1])
    write(layers, {'format': 'pkp-action/1', 'id': 'cops-rise', 'characterId': 'chunhyang', 'label': '일어서기', 'group': 'HD2Cops', 'order': 120,
                   'description': '엄폐에서 돌며 일어나 겨누고 다시 숨기', 'duration': LENGTH, 'loop': True,
                   'tracks': tracks([name for name, *_ in layers if name != 'counter'])}, {},
          {'originY': 140, 'span': 720, 'anchor': [560, 860], 'centerX': 780, 'chestWidth': .004, 'chestLift': 2.6, 'headLift': 3, 'period': 3.6}, 140,
          ('cover_shadow', {state: sitting_floor for state in ('open', 'half', 'closed')}))


if __name__ == '__main__':
    main()
