#!/usr/bin/env python3
"""Build the HD2Cops cover pose of Chunhyang: assets/characters/chunhyang/cops-cover. Seated, pistol down, blinking and glancing aside.

usage: build_chunhyang_cover.py [--still out.png]
The art is sources/chunhyang/gemini-pistol/cover (kept on the Mac). Where the approved key picture shows a part, the part has the
colours of that picture; the received art fills what the key picture hides. The pistol and the hand
on it are layers of their own, from the art of the reload; the key picture only says where its own pistol hides something.
"""
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

import chunhyang_load_parts as load
from build_chunhyang_cops import LUMA, PLAN, SRC, over, part, slit, write
from build_hyangdani_cops import H, SIZE, W, curve, polygon, smooth, xx, yy

SIZE_IN_GAME, LEFT, TOP = .56, 380, 1040      # the key picture is drawn larger than the other poses
HEAD, HX, HY = 1.93122, 978.37, 1032.88      # the head was received larger: key point (895, 465) is (HX, HY) there
K = 1664 / 1024      # polygons are in the pixels of the key picture
soft = lambda *points, blur=1.5: polygon(points, K, blur)
blur = lambda mask, size=1.5: nd.gaussian_filter(mask.astype(float), size)
picture = lambda path: np.asarray(Image.open(path).convert('RGB').resize(SIZE, Image.LANCZOS)).astype(float)


def placed(image, head=False):
    """From the space of the key picture, or of the received head, to the character canvas."""
    colour, alpha = image
    k = SIZE_IN_GAME / (HEAD if head else 1)
    left, top = (LEFT + 895 * SIZE_IN_GAME - HX * k, TOP + 465 * SIZE_IN_GAME - HY * k) if head else (LEFT, TOP)
    pad = 400
    data = np.pad(np.dstack([colour * alpha[..., None], alpha * 255]), ((pad, pad), (pad, pad), (0, 0)))
    x0, y0, x1, y1 = int(left), int(top), int(left + W * k), int(top + H * k)
    box = [(x0 - left) / k + pad, (y0 - top) / k + pad, (x1 - left) / k + pad, (y1 - top) / k + pad]
    small = np.dstack([np.asarray(Image.fromarray(data[..., c].astype('float32')).resize((x1 - x0, y1 - y0), Image.LANCZOS, box)) for c in range(4)])
    out = np.zeros((H, W, 4))
    y1 = min(y1, H)
    out[y0:y1, x0:x1] = small[:y1 - y0]
    a = (out[..., 3] / 255).clip(0, 1)
    a[a < .004] = 0
    return (out[..., :3] / np.maximum(a, 1e-3)[..., None]).clip(0, 255), a


def shown(image, key, covered, edge=3, feather=2.0):
    """The part in the colours of the key picture where that shows it."""
    colour, alpha = image
    seen = nd.binary_erosion((alpha > .95) & ~covered, iterations=edge)
    return colour + (key - colour) * blur(seen, feather)[..., None], alpha


def pistol(key):
    outline = soft((706, 922), (713, 921), (722, 926), (734, 923), (739, 919), (740, 910), (749, 910), (753, 920), (765, 921), (773, 930), (781, 931),
                   (782, 941), (801, 970), (815, 990), (838, 1025), (862, 1060), (891, 1104), (900, 1104), (905, 1115), (905, 1127), (896, 1139),
                   (882, 1143), (856, 1155), (849, 1151), (833, 1124), (826, 1123), (806, 1086), (797, 1080), (786, 1080), (770, 1089), (757, 1085),
                   (746, 1073), (737, 1056), (727, 1047), (668, 1047), (666, 1050), (645, 1064), (640, 1062), (606, 1010), (605, 1002), (611, 994),
                   (622, 990), (660, 962), (708, 950), blur=1)
    wall = (key @ LUMA > 196) & (key.max(-1) - key.min(-1) < 30)
    labels, _ = nd.label(wall)
    keep = [labels[int(y * K), int(x * K)] for x, y in ((880, 1000), (765, 1065), (750, 1046), (700, 1080))]
    return outline * (1 - blur(nd.binary_dilation(np.isin(labels, [v for v in keep if v]), iterations=2), 1))


def eyes(head, white):
    """Openings of the two eyes, and the irises with what the lid hides of them."""
    opening = np.zeros((H, W), bool)
    for x0, y0, x1, y1 in ((780, 905, 960, 1000), (1085, 1000, 1218, 1070)):
        box = np.zeros((H, W), bool)
        box[y0:y1, x0:x1] = True
        found = box & (white.min(-1) > 165) & (white.max(-1) - white.min(-1) < 34)
        labels, count = nd.label(found)
        opening |= nd.binary_fill_holes(labels == 1 + np.argmax(nd.sum(found, labels, range(1, count + 1))))
    opening = nd.binary_closing(opening, iterations=3)
    red = (head[..., 0] - head[..., 1] > 55) & nd.binary_erosion(opening, iterations=1)
    irises = []
    for side in (xx < 1020, xx >= 1020):
        labels, count = nd.label(nd.binary_opening(red & side, iterations=3))
        iris = labels == 1 + np.argmax(nd.sum(labels > 0, labels, range(1, count + 1)))
        ys, xs = np.where(nd.binary_fill_holes(iris))
        rows = [y for y in range(ys.min(), ys.max() + 1) if (ys == y).any()]
        # The iris is an ellipse: its sides and its lower edge are seen, its top is under the lid.
        wide = max((xs[ys == y].max() - xs[ys == y].min(), y) for y in rows)
        cx, rx = (xs.min() + xs.max()) / 2, (xs.max() - xs.min()) / 2 + 1
        ry = rx * 1.12
        cy = ys.max() + 1 - ry
        ellipse = blur(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 < 1, 1.2)
        known = nd.binary_erosion(nd.binary_fill_holes(iris), iterations=3)
        near = nd.distance_transform_edt(~known, return_indices=True)[1]
        colour = np.where(known[..., None], head, nd.gaussian_filter(head[near[0], near[1]], (2, 2, 0)))
        irises.append((colour, ellipse, (cx, cy, rx, ry, wide)))
    return opening, irises


def build():
    key = picture(SRC / 'key_pistol_cover2.png')
    p = {name: part(f'cover_{name}') for name in ('hair_back', 'lower', 'torso', 'arm_right', 'arm_left', 'head')}
    hi = {name: picture(SRC / PLAN[f'cover_eyes_{name}']['file']) for name in ('white', 'half', 'closed')}
    gun = pistol(key)
    sleeve = soft((255, 420), (330, 400), (420, 400), (420, 660), (399, 683), (352, 681), (303, 683), (276, 680), (240, 700))
    arm = p['arm_right'][1] > .5
    bare = arm & (yy > 655 * K) & (sleeve < .5)      # the arm below the sleeve
    hand = bare | (gun > .5)

    # Head: everything above the choker. The neck under it belongs to the body.
    head, alpha = p['head']
    opening, irises = eyes(head, hi['white'])
    fade = 1 - smoothed((yy - .31 * (xx - 745)) , 1272, 1292)      # along the choker
    lower_neck = (xx > 560) & (xx < 1010)
    alpha = alpha * np.where(lower_neck, fade, 1)
    inside = blur(nd.binary_dilation(opening, iterations=3), 1.2)[..., None]
    shade = 1 - .16 * blur(~opening, 7)[..., None]
    face = head * (1 - inside) + hi['white'] * shade * inside
    patch = np.maximum(polygon(((762, 898), (800, 896), (900, 922), (945, 930), (972, 965), (985, 1000), (960, 1016), (880, 1012), (800, 975), (766, 935)), blur=5),
                       polygon(((1078, 1000), (1110, 985), (1190, 990), (1222, 1000), (1212, 1040), (1186, 1078), (1120, 1076), (1076, 1045)), blur=4))
    patch = patch * (alpha > .9)
    # The layer over the irises is larger than the eyes, so that it also hides what of an iris is above the lid.
    around = np.maximum(polygon(((762, 840), (985, 840), (985, 1016), (880, 1030), (780, 1000)), blur=4), polygon(((1078, 920), (1240, 920), (1222, 1040), (1186, 1085), (1076, 1060)), blur=4)) * (alpha > .9)
    around = np.maximum(around, patch)
    eye = lambda name: head + (hi[name] - head) * patch[..., None]
    lids = {'open': (head, around * (1 - blur(opening, .9))), **{name: (eye(name), around) for name in ('half', 'closed')}}

    # Body: shirt, harness, waist leather, pouch and, from the key picture, the neck with the choker.
    colour, alpha = p['torso']
    k_neck = soft((426, 372), (434, 346), (470, 350), (516, 376), (540, 388), (560, 440), (600, 500), (640, 560), (600, 600), (520, 580), (450, 500), (424, 400))
    pouch = polygon(((440, 1435), (455, 1553), (461, 1568), (502, 1597), (513, 1608), (563, 1638), (605, 1643), (617, 1634), (684, 1458), (690, 1435)), blur=1)
    below = smoothed(yy / K, 889, 891)
    right = smoothed(xx / K, 655, 657) * smoothed(yy / K, 838, 842)
    alpha = np.maximum(alpha * np.maximum(1 - below, pouch) * (1 - right), k_neck)
    torso = shown((colour, alpha), key, nd.binary_dilation(hand | (bare), iterations=3))
    neck = k_neck[..., None]
    torso = torso[0] * (1 - neck) + key * neck, torso[1]

    visible_lower = nd.binary_dilation(hand | (p['arm_left'][1] > .5) & (yy > 870 * K) | (torso[1] > .5), iterations=3)
    lower = shown(p['lower'], key, visible_lower, 3, 8)
    cloth = lower[0], lower[1] * polygon(HEM, blur=1)      # skirt and legs are one picture here
    opened, thigh = slit(cloth, lower, *SLIT)
    lower = over(thigh, opened)
    wrist = nd.binary_erosion((gun > .5) | arm, iterations=2) | (yy < 945 * K) & (xx > 655 * K)
    left = p['arm_left'][0], p['arm_left'][1] * blur(wrist, .8)
    left = shown(left, key, nd.binary_dilation(hand | (torso[1] > .5), iterations=3))
    right_arm = shown(p['arm_right'], key, ~bare)
    cuff = polygon([(x * K, y * K) for x, y in SLEEVE], blur=1)
    near_arm = blur(nd.binary_dilation(arm, iterations=12), 2)[..., None]
    cuff = torso[0] * (1 - near_arm) + key * near_arm, torso[1] * cuff
    # Where the key picture shows the hair against the light wall and floor, its own strands are the outline.
    hidden = nd.binary_dilation((p['lower'][1] > .1) | (torso[1] > .1) | (gun > .1) | (p['arm_right'][1] > .1) | (p['arm_left'][1] > .1), iterations=4)
    free = ~hidden & (yy > 800) & (yy < 1965)
    strands = ((np.where(yy > 1830, 122, 158) - key @ LUMA) / 50).clip(0, 1) * nd.binary_dilation(p['hair_back'][1] > .3, iterations=40)
    labels, count = nd.label(strands > .15)
    sizes = nd.sum(strands > .15, labels, range(count + 1))
    strands *= sizes[labels] > 2500
    solid = (strands > .9) & (key @ LUMA < 95)      # no light of the wall in the thin strands
    near = nd.distance_transform_edt(~solid, return_indices=True)[1]
    use = blur(free, 1)
    hair = p['hair_back'][0] * (1 - use[..., None]) + np.where(solid[..., None], key, key[near[0], near[1]]) * use[..., None], p['hair_back'][1] * (1 - use) * (yy < 1940) + strands * use
    # Behind the head it ends a little further in, so that it does not look out when the head turns.
    depth = nd.distance_transform_edt(hair[1] > .5)
    hair = hair[0], hair[1] * ((depth - 16 * (1 - smoothed(yy, 380, 560))) / 3 + 1).clip(0, 1)

    ground = np.zeros((H, W))      # on the character canvas
    for x, y, rx, ry, depth in ((884, 2304, 440, 46, .42), (560, 2350, 190, 32, .3), (520, 2085, 150, 40, .25), (1080, 2290, 240, 42, .3)):
        ground = np.maximum(ground, depth * np.exp(-2.2 * (((xx - x) / rx) ** 2 + ((yy - y) / ry) ** 2)))
    ground[ground < .012] = 0

    at = lambda x, y: (round(LEFT + x * K * SIZE_IN_GAME), round(TOP + y * K * SIZE_IN_GAME))
    neck_at, hip, elbow = at(470, 385), at(520, 900), at(395, 860)
    bare_arm, holding, pistol_alone = load.held_low(placed(right_arm))
    layers = [
        ('shadow', (np.full((H, W, 3), (24., 16., 48.)), ground), hip, None, 0),
        ('cover_hair_back', placed(hair), at(500, 60), None, 1),
        ('cover_lower', placed(lower), hip, None, 1),
        ('cover_arm_left', placed(left), at(700, 640), None, 1),
        ('cover_torso', placed(torso), hip, None, 1),
        ('cover_arm_right', bare_arm, elbow, None, 1),
        ('cover_gun', pistol_alone, elbow, 'cover_arm_right', 1),
        ('cover_hand_right', holding, elbow, 'cover_arm_right', 1),
        ('cover_sleeve', placed(cuff), hip, None, 1),
        ('cover_head', placed((face, p['head'][1] * np.where(lower_neck, fade, 1)), True), neck_at, None, 1),
        ('cover_iris_right', placed(irises[0][:2], True), neck_at, 'cover_head', 1),
        ('cover_iris_left', placed(irises[1][:2], True), neck_at, 'cover_head', 1),
        ('cover_lids', placed(lids['open'], True), neck_at, 'cover_head', 1),
    ]
    return layers, {name: placed(image, True) for name, image in lids.items()}, placed((key, np.ones((H, W))))


def smoothed(value, low, high):
    t = ((value - low) / (high - low)).clip(0, 1)
    return t * t * (3 - 2 * t)


SLIT = ((1234, 1853), (1212, 1815), (1184, 1776), (1250, 1812), (1296, 1857))      # beside the long end of the waist chain
HEM = ((1100, 1690), (1330, 1690), (1346, 1862), (1330, 1858), (1270, 1849), (1190, 1847), (1100, 1851))
SLEEVE = ((262, 440), (330, 430), (396, 500), (402, 580), (399, 682.5), (352, 682), (302, 683), (304, 692), (311, 716), (304, 720), (248, 694), (252, 600))      # over the upper arm
FLOW = {'cover_hair_back': {'y': [1250, 2240], 'amplitude': 2.6, 'period': 4, 'phase': .4, 'ripple': [.002, .004], 'lag': 0, 'delay': .28}}
LENGTH = 8


def tracks():
    step = lambda a, b, t: smooth(a, b, t)
    look = lambda t: -step(1.3, 1.5, t) + 2 * step(3.0, 3.25, t) - step(5.0, 5.2, t)      # -1 left, 1 right
    turn = lambda t: -step(1.35, 1.9, t) + 2 * step(3.05, 3.75, t) - step(5.05, 5.7, t)
    side = lambda left, right: lambda t: max(0, look(t)) * right + min(0, look(t)) * left
    parts = {
        'cover_head.rotate': lambda t: 1.3 * turn(t),
        'cover_hair_back.rotate': lambda t: .12 * turn(t),
        'cover_iris_right.x': side(13, 3.5), 'cover_iris_right.y': side(5, 1.4),
        'cover_iris_left.x': side(8, 3), 'cover_iris_left.y': side(2, 1),
    }
    result = {name: curve(f, 7, .01 if name.endswith('rotate') else .05, LENGTH) for name, f in parts.items()}
    cue = [[0, 'auto']]
    for start in (.55, 3.0, 5.0, 6.6, 6.95):      # the eyes blink as they move on, and twice at rest
        cue += [[start, 'half'], [round(start + .05, 3), 'closed'], [round(start + .13, 3), 'half'], [round(start + .19, 3), 'auto']]
    result['rig.eyes'] = cue + [[LENGTH, 'auto']]
    return result


def main():
    layers, lids, key = build()
    if '--still' in sys.argv:
        image = np.full((H, W, 3), (236., 236., 246.)), np.ones((H, W))
        for _, layer, *_ in layers:
            image = over(image, layer)
        Image.fromarray(np.hstack([over((np.full((H, W, 3), 236.), np.ones((H, W))), key)[0], image[0]])[1000:].round().clip(0, 255).astype('uint8')).save(sys.argv[sys.argv.index('--still') + 1])
    write(layers, {'format': 'pkp-action/1', 'id': 'cops-cover', 'characterId': 'chunhyang', 'label': '엄폐', 'group': 'HD2Cops', 'order': 130,
                   'description': '권총을 내리고 앉아 눈을 깜빡이며 좌우를 살피기', 'duration': LENGTH, 'loop': True, 'tracks': tracks()}, FLOW,
          {'originY': 1060, 'span': 890, 'anchor': [1560, 1900], 'centerX': 830, 'chestWidth': .004, 'chestLift': 2.6, 'headLift': 3.2, 'period': 4}, 1060, ('cover_lids', lids))


if __name__ == '__main__':
    main()
