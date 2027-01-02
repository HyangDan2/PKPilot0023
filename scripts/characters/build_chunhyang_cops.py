#!/usr/bin/env python3
"""Build the HD2Cops pistol pose of Chunhyang: assets/characters/chunhyang/cops-fire, a looping motion of its own.

usage: build_chunhyang_cops.py [--still out.png]
The art is sources/chunhyang/gemini-pistol/fire (kept on the Mac). Every part was received at its own place on the canvas.
The ear, the top of the pistol and the lacing come from the approved key picture itself, which art.json lists as `both`.
"""
import json
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

from build_hyangdani import ROOT
from build_hyangdani_cops import H, SIZE, W, curve, polygon, shadow, smooth, xx, yy
from chunhyang_gear import GAP, foot, kicks, lower, tolerance

SRC = ROOT / 'sources/chunhyang'
OUT = ROOT / 'assets/characters/chunhyang'
PLAN = {layer: item for item in json.loads((SRC / 'art.json').read_text())['art']
        if item['file'].startswith(('gemini-pistol/fire/', 'gemini-pistol/cover/', 'gemini-pistol/rise', 'gemini-pistol/left_', 'gemini-pistol/lean_', 'gemini-pistol/right_')) and item['use'] != 'reference' for layer in item['layers']}
LUMA = np.array((.299, .587, .114))
soft = lambda *points: polygon(points, blur=1.5)


def part(layer):
    """One received part without its green."""
    if layer not in PLAN:
        raise SystemExit(f'{layer}: art.json names no part for it')
    a = np.asarray(Image.open(SRC / PLAN[layer]['file']).convert('RGB').resize(SIZE, Image.LANCZOS)).astype(float)
    most = np.maximum(a[..., 0], a[..., 2])
    alpha = np.clip(1 - (a[..., 1] - most - 20) / 90, 0, 1)
    labels, count = nd.label(alpha > .5)
    sizes = nd.sum(alpha > .5, labels, range(1, count + 1))
    alpha *= nd.binary_dilation(np.isin(labels, 1 + np.where(sizes > sizes.max() * .02)[0]), iterations=3)
    alpha = np.clip(nd.gaussian_filter(nd.grey_erosion(alpha, size=3), .7) * 1.15 - .1, 0, 1)
    a[..., 1] = np.minimum(a[..., 1], most)
    return a, alpha


def over(back, front, mask=1.0):
    (c, a), (d, b) = back, front
    b = b * mask
    total = b + a * (1 - b)
    return (d * b[..., None] + c * (a * (1 - b))[..., None]) / np.maximum(total, 1e-3)[..., None], total


def from_wall(key, box, skin=True):
    """What stands before the plain light wall of the key picture: hair, metal and, if wanted, skin."""
    x0, y0, x1, y1 = box
    k = nd.zoom(key[y0:y1, x0:x1], (4, 4, 1), order=1)
    solid = k @ LUMA < 150
    if skin:
        solid |= (k[..., 0] - k[..., 2] > 22)
    solid = nd.binary_fill_holes(nd.binary_closing(solid, iterations=3))
    solid = nd.binary_erosion(nd.binary_opening(solid, iterations=2), iterations=1)
    alpha = np.zeros((H, W))
    alpha[y0:y1, x0:x1] = nd.gaussian_filter(solid.astype(float), 2).reshape(y1 - y0, 4, x1 - x0, 4).mean((1, 3))
    near = nd.distance_transform_edt(alpha < .97, return_indices=True)[1]
    return np.where((alpha < .97)[..., None], key[near[0], near[1]], key), alpha


def matched(leg, key, skirt):
    """Skin and stocking have the light of the key picture, and nothing of the leg shows beside the skirt."""
    colour, alpha = leg
    skin = (colour @ LUMA > 130) & (alpha > .95) & (yy < 1400)
    cloth = (alpha > .95) & ~nd.binary_dilation(skin, iterations=4) & (yy > 1230) & (yy < 2000)
    light = np.ones((H, W, 3))
    for area, blur in ((skin, 9), (cloth, 22)):
        seen = nd.binary_erosion(area & (skirt[1] < .02), iterations=5)
        weight = nd.gaussian_filter(seen.astype(float), blur)
        gain = np.dstack([nd.gaussian_filter(np.where(seen, (key[..., c] + 8) / (colour[..., c] + 8), 0), blur) / np.maximum(weight, 1e-4) for c in range(3)])
        near = nd.distance_transform_edt(weight < .05, return_indices=True)[1]
        part = nd.gaussian_filter(area.astype(float), 1.5 if area is skin else 12)[..., None]
        if area is cloth:
            part = part * (yy > 1230)[..., None] * (1 - nd.gaussian_filter(skin.astype(float), 1.5)[..., None])
        light *= 1 + (gain[near[0], near[1]].clip(.55, 1.2) - 1) * part
    columns = np.where(skirt[1].max(0) > .5)[0]      # the hem in each column
    low = np.interp(np.arange(W), columns, [np.where(skirt[1][:, x] > .5)[0].max() for x in columns])
    inside = nd.gaussian_filter(nd.binary_erosion(skirt[1] > .9, iterations=9).astype(float), 1.5)
    shown = np.clip((yy - low + 12) / 6, 0, 1)
    return colour * light, alpha * np.maximum(inside, shown)


def slit(skirt, leg, *points):
    """The skirt opened along `points` (hem, top, hem), and the leg behind it: the skin seen under the hem goes on into the opening."""
    hole = polygon(points, 1, 1.3)
    x0, x1 = min(x for x, _ in points) - 90, max(x for x, _ in points) + 90
    y0, y1 = min(y for _, y in points) - 20, max(y for _, y in points) + 150
    box = np.s_[y0:y1, x0:x1]
    colour, alpha = leg[0].copy(), leg[1].copy()
    c, h = colour[box], hole[box]
    light = c @ LUMA
    skin = (light > 125) & (c[..., 0] - c[..., 2] > 22) & (c[..., 0] - c[..., 2] < 110) & (c.max(-1) < 254) & (alpha[box] > .97)
    under = nd.binary_dilation(skirt[1][box] > .02, iterations=7)
    skin = nd.binary_erosion(nd.binary_opening(skin & ~under, iterations=3), iterations=3)
    near = nd.distance_transform_edt(~skin, return_indices=True)[1]
    fill = nd.gaussian_filter(c[near[0], near[1]], (7, 7, 0))
    place = (nd.gaussian_filter(nd.binary_dilation(h > .02, iterations=9).astype(float), 1.5) * nd.gaussian_filter(under.astype(float), 2.5))[..., None]
    colour[box] = c * (1 - place) + fill * place
    alpha[box] = np.maximum(alpha[box], nd.gaussian_filter((h > .01).astype(float), .8) * (skirt[1][box] > .5))

    cloth, cover = skirt
    inward = nd.distance_transform_edt(hole > .5)
    outward = nd.distance_transform_edt(hole < .5)
    wide = xx > (points[0][0] + points[-1][0]) / 2      # the light lies on the edge of the wide side only
    rim = nd.gaussian_filter(np.exp(-((outward - 5) / 1.4) ** 2) * (hole < .5) * wide * (yy > points[len(points) // 2][1] + 14), .8)
    cloth = cloth + (np.array((92., 86., 94.)) - cloth) * (.5 * rim)[..., None]
    shade = nd.gaussian_filter((.95 * np.exp(-(inward / 1.8) ** 2) + .3 * np.exp(-inward / 8)) * (hole > .5), 1.1) * np.clip((points[0][1] + 6 - yy) / 30, .35, 1)
    dark = hole[..., None]
    return (cloth * (1 - dark) + np.array((70., 26., 28.)) * dark, cover * (1 - hole) + cover * hole * shade.clip(0, 1)), (colour, alpha)


def build():
    key = np.asarray(Image.open(SRC / 'key_pistol_fire_final.png').convert('RGB').resize(SIZE, Image.LANCZOS)).astype(float)
    p = {name: part(f'fire_{name}') for name in ('counter', 'leg_left', 'leg_right', 'skirt', 'waist', 'torso', 'hair_back', 'head', 'arm_right', 'hand_left', 'pistol')}

    # The bow of the skirt belongs to no approved picture; the long lacing does.
    colour, alpha = p['skirt']
    bow = soft((560, 695), (690, 695), (690, 822), (560, 822))[..., None]
    p['skirt'] = colour * (1 - bow) + np.array((23., 20., 22.)) * bow, alpha
    lacing = soft((624, 770), (676, 770), (664, 796), (642, 826), (622, 868), (574, 868), (580, 826), (606, 790))
    p['lacing'] = key, lacing

    # The ear, the earring and the side hair are seen against the wall, so they come from the key picture.
    colour, alpha = p['head']
    p['head'] = colour, alpha * (1 - ((xx > 944) & (yy > 318))) * (1 - ((xx > 905) & (yy > 420)))
    p['ear'] = from_wall(key, (945, 318, 1052, 452))
    # The same for the pistol above the hands. Its grip goes on inside them.
    p['gun'] = from_wall(key, (1092, 320, 1140, 404), False)
    p['pistol'] = np.full((H, W, 3), (96., 14., 20.)), p['pistol'][1] * ((yy > 398) & (yy < 470))
    p['hand_left'] = p['hand_left'][0], p['hand_left'][1] * np.where(yy < 470, xx < 1092, xx < 1125)

    tucked = nd.gaussian_filter(nd.binary_erosion(p['waist'][1] > .9, iterations=8).astype(float), 1)      # the shirt ends inside the leather
    p['torso'] = p['torso'][0], p['torso'][1] * np.where((yy > 788) | ((yy > 735) & (xx < 590)) | ((yy > 750) & (xx < 905)), tucked, 1)
    c, chain = p['hand_left'][0], (yy > 524) & (xx > 1034) & (p['hand_left'][0][..., 0] - p['hand_left'][0][..., 2] < 24)      # its far side hangs loose
    p['hand_left'] = c, p['hand_left'][1] * (1 - nd.gaussian_filter(nd.binary_dilation(chain, iterations=2).astype(float), .8))
    strap = soft((866, 664), (925, 648), (950, 770), (900, 790), (878, 716)) * np.clip((105 - p['torso'][0] @ LUMA) / 40, 0, 1)
    strap = np.maximum(strap, soft((894, 702), (920, 692), (936, 764), (914, 772)))
    arm = p['arm_right']
    crease = soft((1040, 380), (1400, 380), (1400, 760), (1180, 760), (1178, 690), (1142, 640), (1086, 560), (1040, 480))
    stray = soft((980, 440), (1060, 448), (1080, 462), (1092, 478), (1107, 563), (980, 563))      # upper arm, not forearm
    # The upper arm goes on a little under the forearm, without the line of the crease.
    outside = crease < .5
    gap, near = nd.distance_transform_edt(~(outside & (arm[1] > .97)), return_indices=True)
    under = np.clip((34 - gap) / 4, 0, 1) * (yy > 590)
    below = np.clip((yy - 578) / 10, 0, 1)      # no bare arm above the sleeve when the shoulder sinks
    upper = np.where(outside[..., None], arm[0], arm[0][near[0], near[1]]), arm[1] * below * np.where(outside, 1, under)
    contact = np.zeros((H, W))
    for x, y, rx, ry, depth in ((1185, 716, 130, 26, .7), (930, 775, 190, 70, .75)):
        contact = np.maximum(contact, depth * np.exp(-2.2 * (((xx - x) / rx) ** 2 + ((yy - y) / ry) ** 2)))
    contact[contact < .012] = 0
    feet = np.maximum(p['leg_left'][1], p['leg_right'][1])
    legs = {name: matched(p[name], key, p['skirt']) for name in ('leg_left', 'leg_right')}
    hip, waist, neck = (600, 1235), (720, 880), (850, 470)
    return [      # name, picture, pivot, parent, breath, from back to front
        ('fire_counter', p['counter'], hip, None, 0),
        ('shadow', shadow(feet), hip, None, 0),
        ('fire_contact', (np.full((H, W, 3), (12., 8., 20.)), contact), hip, None, 0),
        ('fire_leg_left', legs['leg_left'], foot(legs['leg_left']), None, 0),
        ('fire_leg_right', legs['leg_right'], foot(legs['leg_right']), None, 0),
        ('fire_pistol', p['pistol'], (1116, 440), 'fire_arm_right', 0),
        ('fire_gun', p['gun'], (1116, 440), 'fire_pistol', 0),
        ('fire_hand_left', p['hand_left'], ELBOW, 'fire_arm_right', 0),
        ('fire_arm_upper', upper, ELBOW, None, 0),
        ('fire_arm_right', (arm[0], arm[1] * crease * (1 - stray)), ELBOW, None, 0),
        ('fire_head', p['head'], neck, 'fire_torso', 1),
        ('fire_ear', p['ear'], neck, 'fire_head', 1),
        ('fire_torso', p['torso'], waist, 'fire_skirt', 1),
        ('fire_skirt', p['skirt'], hip, None, 0),
        ('fire_waist', p['waist'], waist, 'fire_skirt', 0),
        ('fire_lacing', p['lacing'], waist, 'fire_waist', 0),
        ('fire_strap', (p['torso'][0], p['torso'][1] * strap), waist, 'fire_torso', 1),
        ('fire_hair_back', p['hair_back'], neck, 'fire_head', 1),
    ], key


ELBOW = (1196, 690)
FLOW = {'fire_hair_back': {'y': [430, 790], 'amplitude': 4, 'period': 4.6, 'phase': .4, 'ripple': [.002, .004], 'lag': 9, 'delay': .28}}


def tracks(layers):
    total, shots = 5.4, [3.3 + GAP * n for n in range(3)]
    feet = {side: pivot for name, _, pivot, *_ in layers for side in ('left', 'right') if name == f'fire_leg_{side}'}
    turn = lambda t: -smooth(0, .7, t) + 2 * smooth(1.1, 2, t) - smooth(2.4, 3, t)      # -1 left, 1 right
    kick, hips, knees = kicks(shots)
    parts = {
        **lower('fire', feet, 1235, hips, knees, -15, 10),
        'fire_skirt.rotate': lambda t: .35 * turn(t) + .45 * hips(t),
        'fire_torso.rotate': lambda t: 1.3 * turn(t) - .5 * kick(t) - .55 * hips(t),
        'fire_torso.y': lambda t: 3 * kick(t),
        'fire_head.rotate': lambda t: 3.2 * turn(t) - 1.3 * kick(t),
        'fire_arm_right.rotate': lambda t: 10 * turn(t) - 2.2 * kick(t),
        'fire_pistol.y': lambda t: -10 * kick(t),
        'fire_pistol.rotate': lambda t: 3 * turn(t) - 3.2 * kick(t),
    }
    return {name: curve(f, 5, tolerance(name), total) for name, f in parts.items()}


def save(path, colour, alpha, box):
    x0, y0, x1, y1 = box
    near = nd.distance_transform_edt(alpha < .5, return_indices=True)[1]      # colour runs on past the edge
    colour = np.where((alpha < .02)[..., None], colour[near[0], near[1]], colour)
    Image.fromarray(np.dstack([colour, alpha * 255]).round().clip(0, 255).astype('uint8')).crop(box).save(path, optimize=True)


def write(layers, motion, flow, breath_rig, crown, states=None):
    """One pose folder. `states` is (layer, {state: picture}) for eyes that blink."""
    out = OUT / motion['id']
    (out / 'images').mkdir(parents=True, exist_ok=True)
    for old in (out / 'images').glob('*.png'):
        old.unlink()
    made = {}
    for z, (name, (colour, alpha), pivot, parent, breath) in enumerate(layers):
        ys, xs = np.where(alpha > .004)
        x0, y0, x1, y1 = max(0, xs.min() - 2), max(0, ys.min() - 2), min(W, xs.max() + 3), min(H, ys.max() + 3)
        src = f'images/{name}.png'
        save(out / src, colour, alpha, (x0, y0, x1, y1))
        made[name] = {'name': name, 'src': src, 'rect': [int(v) for v in (x0, y0, x1 - x0, y1 - y0)], 'z': z, 'sway': 0, 'phase': 0, 'faceAnchor': False,
                      'motion': {'breath': breath, 'hair': 0}, 'pivot': list(pivot), **({'parent': parent} if parent else {}),
                      **({'flow': flow[name]} if name in flow else {})}
    listed = []
    while made:      # parents are listed first; z keeps the order they are drawn in
        name = next(n for n, item in made.items() if item.get('parent') not in made)
        listed.append(made.pop(name))
    eyes = {state: 'images/shadow.png' for state in ('open', 'half', 'closed')}      # seen from behind, no blinking
    if states:
        x, y, w, h = next(item for item in listed if item['name'] == states[0])['rect']
        eyes = {state: f'images/{states[0]}{"" if state == "open" else "_" + state}.png' for state in eyes}
        for state, (colour, alpha) in states[1].items():
            save(out / eyes[state], colour, alpha, (x, y, x + w, y + h))
    next(item for item in listed if item['name'] == (states[0] if states else 'shadow'))['states'] = eyes
    manifest = {
        'schemaVersion': 1, 'characterId': 'chunhyang', 'capabilities': ['breath', 'blink', 'hair', 'puppet'],
        'stage': {'w': W, 'h': H}, 'crownY': crown, 'pivots': {}, 'eyeStates': eyes, 'reference': eyes['open'], 'motion': 'motion.json', 'layers': listed,
        'rig': {'breath': breath_rig,
                'hair': {'span': 900, 'amplitude': 0, 'phasePerPixel': .004},
                'blink': {'start': 60, 'durations': [.06, .075, .055], 'doubleChance': 0, 'doubleInterval': [.15, .06], 'interval': [60, 1], 'longChance': 0, 'longDelay': 0},
                'puppet': {'joints': {}}},
        'inspector': {'w': 2400, 'h': 1600, 'scale': .5, 'center': [1200, 800], 'slots': {item['name']: [1200, 800] for item in listed}},
    }
    (out / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + '\n')
    (out / 'motion.json').write_text(json.dumps(motion, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(motion['id'], len(listed), 'layers', sum(f.stat().st_size for f in (out / 'images').glob('*.png')) // 1024, 'KB')


def main():
    layers, key = build()
    if '--still' in sys.argv:
        picture = np.full((H, W, 3), (200., 200., 210.)), np.ones((H, W))
        for _, image, *_ in layers:
            picture = over(picture, image)
        both = np.hstack([key, picture[0]])
        Image.fromarray(both.round().clip(0, 255).astype('uint8')).save(sys.argv[sys.argv.index('--still') + 1])
    write(layers, {'format': 'pkp-action/1', 'id': 'cops-fire', 'characterId': 'chunhyang', 'label': '정면 사격', 'group': 'HD2Cops', 'order': 140,
                   'description': '탁자에 엎드려 권총으로 좌우를 겨누고 정면으로 세 발 쏘기', 'duration': 5.4, 'loop': True, 'tracks': tracks(layers)}, FLOW,
          {'originY': 140, 'span': 720, 'anchor': [560, 860], 'centerX': 780, 'chestWidth': .004, 'chestLift': 2.6, 'headLift': 3, 'period': 3.6}, 140)


if __name__ == '__main__':
    main()
