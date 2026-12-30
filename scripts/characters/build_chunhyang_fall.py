#!/usr/bin/env python3
"""Build assets/characters/chunhyang/fall (꽈당) for the v2 outfit.

usage: build_chunhyang_fall.py      (run build_chunhyang.py first)
The body moves exactly as in the skeleton the PO approved: preview_chunhyang_fall_skeleton.py.
Slips, hands up in surprise -> sinks onto one hip, the left hand on the floor -> bows her head -> wipes her tears ->
hand on the lap, smile -> pushes herself up over her knees -> smooths the skirt -> idle.
The shirt, both sleeves and the skirt are separate pictures here, so a raised arm takes its sleeve along.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

from build_chunhyang import H, OUT as IDLE, PAD, ROOT, SRC, W, dark_cloth, face_diff, key, region, skin
from preview_chunhyang_fall_skeleton import END, STOOD, T1, UP, body, left, right

OUT = ROOT / 'assets/characters/chunhyang/fall'
IDLE_LAYERS = {layer['name']: layer for layer in json.loads((IDLE / 'manifest.json').read_text())['layers']}
ART = {item['layers'][0]: item for item in json.loads((SRC / 'art.json').read_text())['art'] if item.get('group', '').startswith('fall/')}

# key_fall_v2.png to the body of the idle picture: K * scale + (DX, DY)
K, DX, DY = 0.7626, 214.0, 768.3 - 985.0
FLOOR, SEAT, SHIFT = 2430, 985.0, -40.0       # how far she sits below, and to the left of, standing
HIP, SHOULDER_L, SHOULDER_R = (865, 1180), (650, 505), (1015, 510)

LABELS = {
    'fall_shirt': '블라우스 몸판', 'fall_skirt': '선 치마', 'fall_sleeve_left': '왼쪽 소매', 'fall_sleeve_right': '오른쪽 소매',
    'fall_legs_2': '굽힌 다리', 'fall_sit_legs': '앉은 다리', 'fall_sit_skirt': '앉은 치마',
    'fall_hand_left': '뻗은 왼팔', 'fall_throw_upper': '들어 올리는 오른팔 위', 'fall_throw_fore': '들어 올리는 오른손', 'fall_hand_right': '놀라 든 오른팔 위', 'fall_hand_right_fore': '놀라 든 오른손', 'fall_arm_floor': '바닥 짚은 왼팔',
    'fall_lap_upper': '무릎 위 오른팔 위', 'fall_lap_fore': '무릎 위 오른손',
    'fall_wipe_upper': '눈물 닦는 오른팔 위', 'fall_wipe_fore': '눈물 닦는 오른손', 'fall_wipe_sleeve': '든 오른쪽 소매',
    'fall_round_eyes': '놀란 눈', 'fall_round_mouth': '놀란 입', 'fall_cry_eyes': '우는 눈', 'fall_cry_mouth': '우는 입',
    'fall_smile_eyes': '웃는 눈', 'fall_smile_mouth': '웃는 입',
}

parts, windows, tracks = [], {}, {}


def smooth(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def curve(*points):
    """Eases from point to point."""
    def value(t):
        for (a, v), (b, w) in zip(points, points[1:]):
            if t < b:
                return v + (w - v) * float(smooth((t - a) / (b - a)))
        return points[-1][1]
    return value


def idle_img(name):
    layer = IDLE_LAYERS[name]
    full = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    full.alpha_composite(Image.open(IDLE / layer['src']).convert('RGBA'), tuple(layer['rect'][:2]))
    return full


def rgba_img(col, alp):
    return Image.fromarray(np.dstack([col, alp * 255.0]).clip(0, 255).round().astype(np.uint8), 'RGBA')


def cut(img, mask):
    a = np.array(img).astype(np.float32)
    a[..., 3] *= mask
    return Image.fromarray(a.round().astype(np.uint8), 'RGBA')


def rows(y, blur, below=True):
    """1 below (or above) a height, with a soft edge."""
    u = np.clip((np.arange(H, dtype=np.float32) - y) / blur + 0.5, 0, 1)[:, None]
    return u if below else 1 - u


def part_art(layer, clean):
    item = ART[layer]
    if item['use'] != 'part':
        raise SystemExit(f"{item['file']} is marked {item['use']} in art.json, so it cannot become an engine layer")
    col, alp = clean(key(np.array(Image.open(SRC / item['file']).convert('RGB'), dtype=np.float32)))
    return rgba_img(col, alp)


def place(img, scale, source, target, turn=0.0):
    """Scale, turn clockwise (degrees) and put the point `source` of the picture on `target` of the canvas."""
    a = np.radians(turn)
    c, s = np.cos(a) / scale, np.sin(a) / scale
    x, y = target
    way = (c, s, source[0] - c * x - s * y, -s, c, source[1] + s * x - c * y)
    # Shrink in two steps, or the line art turns jagged
    pre = np.array(img).astype(np.float32)
    pre[..., :3] *= pre[..., 3:] / 255
    sigma = max(0.0, 0.42 * (1 / scale - 1))
    planes = [Image.fromarray(nd.gaussian_filter(pre[..., i], sigma)).transform((W, H), Image.AFFINE, way, Image.BICUBIC) for i in range(4)]
    out = np.dstack([np.array(p) for p in planes])
    out[..., :3] *= 255 / np.maximum(out[..., 3:], 1)
    return Image.fromarray(out.clip(0, 255).round().astype(np.uint8), 'RGBA')


def from_key(x, y):
    return x * K + DX, y * K + DY


def add(name, image, z, pivot, parent, when_shown, breath=1):
    alpha = np.array(image)[..., 3] > 5
    ys, xs = np.where(alpha)
    x0 = max(0, int(xs.min()) - PAD)
    y0 = max(0, int(ys.min()) - PAD)
    x1 = min(W, int(xs.max()) + PAD)
    y1 = min(H, int(ys.max()) + PAD)
    image.crop((x0, y0, x1, y1)).save(OUT / 'images' / f'{name}.png', optimize=True)
    entry = {
        'name': name,
        'label': LABELS[name],
        'src': f'images/{name}.png',
        'rect': [x0, y0, x1 - x0, y1 - y0],
        'z': z,
        'pivot': list(pivot),
        'breath': breath,
    }
    if parent is not None:
        entry['parent'] = parent
    parts.append(entry)
    windows[name] = [[round(a, 4), round(b, 4)] for a, b in when_shown]


def keys(value, start=0.0, stop=END, tolerance=0.35):
    t = np.unique(np.round(np.append(np.arange(start, stop, 1 / 120), stop), 4))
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


# ---------- Motion: the approved skeleton ----------
def torso(t):
    x, y, lean, nod, sink = body(t)
    return x - 835, y - 1180, lean, nod, sink


def world(point, t):
    x, y, lean, _, _ = torso(t)
    a = np.radians(lean)
    px, py = point[0] - HIP[0], point[1] - HIP[1]
    return np.array([HIP[0] + x + px * np.cos(a) - py * np.sin(a), HIP[1] + y + px * np.sin(a) + py * np.cos(a)])


def when(level, start, stop):
    ts = np.linspace(start, stop, 4001)
    return round(float(ts[np.abs(np.array([torso(x)[1] for x in ts]) - level).argmin()]), 4)


# ---------- Art ----------
def extract_face_parts(fname):
    """Extract eyes & mouth via Key-Picture-First face_diff against head_blank_v2.png (0.00px blush-preserving!)."""
    blank_crop = Image.open(SRC / 'gemini-idle/head_blank_v2.png').convert('RGB').resize((600, 600), Image.LANCZOS)
    expr_crop = Image.open(SRC / f'gemini-fall/{fname}').convert('RGB').resize((600, 600), Image.LANCZOS)

    blank_full = Image.new('RGB', (W, H), (0, 255, 0))
    expr_full = Image.new('RGB', (W, H), (0, 255, 0))
    blank_full.paste(blank_crop, (540, 40))
    expr_full.paste(expr_crop, (540, 40))

    blank_col, blank_alp = skin(key(np.array(blank_full, dtype=np.float32)))
    expr_col, expr_alp = skin(key(np.array(expr_full, dtype=np.float32)))
    inner_head = nd.binary_erosion(blank_alp > 0.5, iterations=12).astype(np.float32)

    eyes_roi = np.maximum(
        region([(742, 200), (856, 200), (856, 315), (742, 315)], 5.0),
        region([(868, 210), (968, 210), (968, 325), (868, 325)], 5.0),
    )
    mouth_roi = region([(812, 312), (906, 312), (906, 376), (812, 376)], 4.0)

    e_col, e_alp = face_diff(expr_col, blank_col, eyes_roi, inner_head, thr=9.0, span=14.0)
    m_col, m_alp = face_diff(expr_col, blank_col, mouth_roi, inner_head, thr=9.0, span=14.0)
    return rgba_img(e_col, e_alp), rgba_img(m_col, m_alp)


def sit_legs():
    """Thighs, stockings and shoes of key_fall_v2.png. What the skirt covers may stay; hair and hand must go."""
    rgb = np.array(Image.open(SRC / 'key_fall_v2.png').convert('RGB'), dtype=np.float32)
    col, alp = skin(key(rgb))
    outline = [(165, 1900), (225, 1850), (276, 1797), (338, 1800), (350, 1768), (430, 1752), (441, 1709), (492, 1714), (545, 1728), (600, 1760), (700, 1650), (1000, 1560),
               (1060, 1586), (1130, 1622), (1195, 1645), (1290, 1698), (1410, 1800), (1410, 2010), (1000, 2080), (165, 2030)]
    mask = region([(x * 1664 / 1568, y * 1664 / 1568) for x, y in outline], blur=1.5)
    hand = region([(180, 1700), (420, 1700), (420, 1935), (180, 1935)], 1) * np.clip((rgb[..., 0] - 120) / 40, 0, 1) * (rgb[..., 0] > rgb[..., 1])
    hand = nd.gaussian_filter(nd.grey_dilation(hand, size=(9, 9)), 1)
    legs = place(rgba_img(col, alp * mask * (1 - hand)), K, (0, 0), (DX + SHIFT, DY + SEAT))
    specks = region([(520, 2140), (541, 2147), (536, 2160), (520, 2162)], 0.6) + region([(1149, 2100), (1200, 2100), (1200, 2130), (1172, 2127)], 0.6)
    legs = cut(legs, 1 - np.clip(specks, 0, 1))
    # The fingers of the key picture lay on the shoes. Close the edge they leave
    big = Image.new('RGBA', (W * 3, H * 3), (0, 0, 0, 0))
    pen = ImageDraw.Draw(big)
    for edge, floor in (([(452, 2212), (458, 2204), (468, 2198), (484, 2193), (502, 2192)], [(504, 2212), (470, 2222)]),
                        ([(403, 2226), (425, 2225), (448, 2226), (466, 2222), (482, 2221), (498, 2226)], [(504, 2236), (440, 2246), (408, 2240)])):
        pen.polygon([(x * 3, y * 3) for x, y in edge + floor], fill=(42, 42, 46, 255))
        pen.line([(x * 3, y * 3) for x, y in edge], fill=(12, 10, 12, 255), width=5, joint='curve')
    shoe = big.resize((W, H), Image.LANCZOS)
    shoe.alpha_composite(legs)
    return shoe


def crouch_legs():
    col, alp = skin(key(np.array(Image.open(SRC / 'gemini-fall/fall_down_legs.png').convert('RGB'), dtype=np.float32)))
    return place(rgba_img(col, alp), 0.52, (880, 2417), (HIP[0], FLOOR))


if __name__ == '__main__':
    images = OUT / 'images'
    images.mkdir(parents=True, exist_ok=True)
    for old in images.glob('*.png'):
        old.unlink()

    down_crouch, down_seat = when(215, 0, T1), when(880, 0, T1)
    up_crouch, up_stand = when(880, UP, STOOD), when(215, UP, STOOD)
    whole = [[0.0, END]]
    FLAIL, PLANT, REST = 0.045, 0.262, 0.325          # hands up, left hand to the floor, right hand to the lap
    THROW, UP_THERE = 0.012, 0.09                    # the straight arm swings up before the bent one takes over
    LIFT, SWAP, EYE = 1.0, 1.17, 1.36                # right hand from the lap to the eye
    DONE, BACK, DOWN = 1.95, 2.13, 2.32              # and down again
    FREE_L, FREE_R = 2.86, 2.95                      # the idle arms take over while she rises
    SAD, SMILE, CALM = 0.56, 2.04, 3.40

    # 1. Shirt, sleeves and skirt out of the idle body
    whole_body = idle_img('torso')
    left_seam = [(612, 440), (640, 462), (668, 500), (690, 556), (699, 620), (696, 670), (690, 716), (520, 720), (500, 560)]
    right_seam = [(1034, 440), (1006, 468), (1002, 520), (1010, 556), (1032, 604), (1041, 648), (1032, 704), (1120, 720), (1130, 560)]
    sleeve_l, sleeve_r = region(left_seam, 1.2), region(right_seam, 1.2)
    # The shirt keeps a wedge of cloth under each sleeve. It shows as the underarm fold when the arm goes up
    under_l = region([(612, 440), (598, 470), (590, 540), (612, 610), (650, 655), (697, 672), (720, 560), (668, 440)], 1.5)
    under_r = region([(1034, 440), (1052, 478), (1066, 540), (1070, 600), (1058, 640), (1038, 662), (1000, 560), (1000, 440)], 1.5)
    bare = np.maximum((1 - sleeve_l) * (1 - sleeve_r), np.maximum(under_l, under_r))
    # The skirt starts where the cloth turns dark, so the waistband does not stay behind on the shirt
    light = np.array(whole_body).astype(np.float32)[..., :3].mean(axis=2)
    xs = np.arange(745, 995)
    line = np.polyfit(xs, [812 + int(np.argmax(light[812:860, x] < 70)) for x in xs], 2)
    belt = np.clip(np.arange(H)[:, None] - np.polyval(line, np.arange(W))[None, :] + 1.5, 0, 1)
    add('fall_shirt', cut(whole_body, bare * (1 - belt)), 8.0, HIP, 'torso', whole)
    add('fall_skirt', cut(whole_body, belt), 7.9, HIP, 'torso', [[0.0, down_seat], [up_crouch, END]])
    add('fall_sleeve_left', cut(whole_body, sleeve_l), 8.6, SHOULDER_L, 'torso', whole)
    add('fall_sleeve_right', cut(whole_body, sleeve_r), 8.6, SHOULDER_R, 'torso', [[0.0, SWAP], [BACK, END]])

    # 2. Legs and the seated skirt
    add('fall_legs_2', crouch_legs(), 3.5, (HIP[0], 1500), None, [[down_crouch, down_seat], [up_crouch, up_stand]], 0)
    add('fall_sit_legs', sit_legs(), 3.5, (HIP[0], FLOOR), None, [[down_seat, up_crouch]], 0)
    skirt = part_art('sit_skirt', dark_cloth)
    skirt = place(skirt, 0.9596 * K, (908, 1646), from_key(908 + 3.1, 1646 + 3.7))
    # Its waist is a little narrower and lower than the shirt. Ease only the waistband onto the shirt
    yy, xx = np.mgrid[:H, :W].astype(np.float32)
    ease = smooth((965 - yy) / 125)
    near = [yy + 12 * ease, xx + ease * (24 * smooth((890 - xx) / 130) - 7 * smooth((xx - 880) / 110))]
    a = np.array(skirt).astype(np.float32)
    skirt = Image.fromarray(np.dstack([nd.map_coordinates(a[..., i], near, order=1) for i in range(4)]).round().astype(np.uint8), 'RGBA')
    add('fall_sit_skirt', skirt, 7.5, HIP, 'torso', [[down_seat, up_crouch]])

    # 3. Left arm: thrown out, then planted
    add('fall_hand_left', cut(place(part_art('down_hand_left', skin), 0.5, (1030, 1257), (500, 790)), 1 - region([(560, 380), (760, 380), (760, 520), (640, 520), (590, 545), (560, 545)], 1)), 6.0, SHOULDER_L, 'torso', [[FLAIL, PLANT]])
    elbow, grip = np.array(from_key(515, 1400)), 0.68 * K
    floor_arm = place(part_art('sit_arm_floor', skin), grip, (580, 1160), elbow, 8)
    add('fall_arm_floor', cut(floor_arm, rows(655, 20)), 3.2, SHOULDER_L, 'torso', [[PLANT, FREE_L]])
    a = np.radians(8)
    palm = elbow + grip * np.array([0 * np.cos(a) - 690 * np.sin(a), 0 * np.sin(a) + 690 * np.cos(a)])

    # 4. Right arm: up in surprise, on the lap, at the eye
    raised = place(part_art('down_hand_right', skin), 0.46, (674, 1684), (1128, 850))
    yy, xx = np.mgrid[:H, :W]
    joint = (1118, 836)
    side_of = np.clip(((xx - 1122) * (757 - 885) - (yy - 885) * (1143 - 1122)) / 130 * -1 + 0.5, 0, 1)     # 1 on the forearm side of the fold
    ball = np.clip(38 - np.hypot(xx - joint[0], yy - joint[1]), 0, 1)
    up = [[UP_THERE, REST]]
    straight, bend = idle_img('arm_right'), (1087, 920)
    way = np.array([bend[0] - 1010, bend[1] - 525]) / np.hypot(bend[0] - 1010, bend[1] - 525)
    past = (xx - bend[0]) * way[0] + (yy - bend[1]) * way[1]
    off = 43 - np.hypot(xx - bend[0], yy - bend[1])
    add('fall_throw_upper', cut(straight, np.maximum(np.clip(0.5 - past, 0, 1), np.clip(off, 0, 1))), 6.5, SHOULDER_R, 'torso', [[THROW, UP_THERE]])
    add('fall_throw_fore', cut(straight, np.maximum(np.clip(0.5 + past, 0, 1), np.clip(off / 14, 0, 1))), 6.6, bend, 'fall_throw_upper', [[THROW, UP_THERE]])
    add('fall_hand_right', cut(raised, np.maximum(1 - side_of, ball) * (1 - region([(960, 480), (1120, 480), (1120, 590), (960, 625)], 1))), 6.5, SHOULDER_R, 'torso', up)
    add('fall_hand_right_fore', cut(raised, np.maximum(side_of, np.clip(ball * 38 / 10, 0, 1) * np.clip((38 - np.hypot(xx - joint[0], yy - joint[1])) / 10, 0, 1))), 6.6, joint, 'fall_hand_right', up)
    lap = place(part_art('sit_arm_lap', skin), 0.7 * K, (850, 1190), from_key(1085, 1330))
    ex, ey = 1035.0, 797.0
    yy, xx = np.mgrid[:H, :W]
    knob = np.clip(37 - np.hypot(xx - ex, yy - ey), 0, 1)      # both halves end round at the elbow
    lapping = [[REST, SWAP], [BACK, FREE_R]]
    # The upper arm hangs behind the chest, the forearm comes forward over the lap
    add('fall_lap_upper', cut(lap, region([(1000, 690), (1034, 676), (1066, 664), (1086, 653), (1130, 651), (1130, 900), (900, 900), (900, 690)], 0.8) * np.maximum(rows(ey, 2, False), knob)), 7.95, SHOULDER_R, 'torso', lapping)
    add('fall_lap_fore', cut(lap, np.maximum(rows(ey, 2), knob)), 8.5, (ex, ey), 'fall_lap_upper', lapping)
    wipe = place(part_art('sit_arm_wipe', skin), K, (0, 0), (DX, DY))
    fore = region([from_key(*p) for p in [(880, 690), (1060, 690), (1360, 980), (1360, 1230), (1240, 1190), (1190, 1130), (1150, 1050), (1130, 960), (1000, 900), (880, 860)]], 1.2)
    wiping = [[SWAP, BACK]]
    # Out of the open cuff, in front of its inside. The forearm brings the fold of the elbow, so take it off here
    a = np.array(wipe).astype(np.float32)
    fold = region([(1078, 540), (1096, 540), (1112, 590), (1158, 655), (1140, 662), (1098, 615)], 0) > 0.5
    fold &= nd.binary_dilation(a[..., 1] < 196, iterations=4)
    near = nd.distance_transform_edt(fold, return_distances=False, return_indices=True)
    a[..., :3] = np.where(fold[..., None], nd.gaussian_filter(a[..., :3][tuple(near)], (3, 3, 0)), a[..., :3])
    bare_arm = Image.fromarray(a.round().astype(np.uint8), 'RGBA')
    add('fall_wipe_upper', cut(bare_arm, region([(1088, 541), (1072, 556), (1058, 576), (1048, 600), (1043, 628), (1040, 690), (1166, 690), (1166, 588)], 0.8)), 8.65, SHOULDER_R, 'torso', wiping)
    add('fall_wipe_fore', cut(wipe, fore), 28.0, from_key(1262, 1130), 'fall_wipe_upper', wiping)
    shirt = place(part_art('sit_upper_wipe', lambda p: p), 0.7008 * K, (816.8, 1211.5), from_key(816.8 + 0.3, 1211.5 - 114.4))
    add('fall_wipe_sleeve', cut(shirt, region([from_key(*p) for p in [(1000, 850), (985, 900), (1000, 960), (1030, 1010), (1062, 1060), (1085, 1130), (1200, 1130), (1200, 850)]], 1.5)), 8.6, SHOULDER_R, 'torso', wiping)

    # 5. Faces
    for name, shown in (('round', [[0.0, SAD]]), ('cry', [[SAD, SMILE]]), ('smile', [[SMILE, CALM]])):
        eyes, mouth = extract_face_parts(f'fall_face_{name}.png')
        add(f'fall_{name}_eyes', eyes, 12.0, (815, 425), 'head', shown)
        add(f'fall_{name}_mouth', mouth, 13.0, (815, 425), 'head', shown)

    # 6. Idle layers. The body is hidden but still leads everything that hangs from it
    windows['torso'] = [[round(END - 0.004, 4), END]]
    for leg in ('leg_left', 'leg_right'):
        windows[leg] = [[0.0, down_crouch], [up_stand, END]]
    windows['arm_left'] = [[0.0, FLAIL], [FREE_L, END]]
    windows['arm_right'] = [[0.0, THROW], [FREE_R, END]]
    windows['eyes'] = windows['mouth'] = [[CALM, END]]

    # 7. Tracks
    tracks['torso.x'] = keys(lambda t: torso(t)[0])
    tracks['torso.y'] = keys(lambda t: torso(t)[1], tolerance=0.6)
    tracks['torso.rotate'] = keys(lambda t: torso(t)[2], tolerance=0.06)
    tracks['head.rotate'] = keys(lambda t: torso(t)[3], tolerance=0.08)
    tracks['head.y'] = keys(lambda t: np.clip(0.4 * torso(t)[4], -4, 10), tolerance=0.2)
    leg_left = curve((0, 0), (0.13, 8), (down_crouch, 10), (UP, 4), (3.0, 4), (3.24, 0), (END, 0))
    leg_right = curve((0, 0), (0.13, 1), (down_crouch, 4), (UP, 5), (3.0, 5), (3.22, 0), (END, 0))
    for leg, turn in (('leg_left', leg_left), ('leg_right', leg_right)):
        tracks[f'{leg}.x'] = keys(lambda t: torso(t)[0] + (1.6 * turn(t) if leg == 'leg_left' else 0) if t < down_crouch or t > up_stand else 0)
        tracks[f'{leg}.rotate'] = keys(turn, tolerance=0.08)
        tracks[f'{leg}.stretch'] = keys(lambda t: np.clip(1 - 0.5 * min(torso(t)[1], 220) / (FLOOR - 1230), 0.75, 1.01) if t < T1 or t > UP else 0.91, tolerance=0.002)
    top, foot = np.array([HIP[0], 1493.0]), np.array([979.0, 2426.0])       # the toe that comes lowest

    def crouch(t):
        """The feet stay on the floor and slide away as the hips come down."""
        x, y = torso(t)[:2]
        turn = 4 + 36 * float(np.clip((y - 170) / 720, 0, 1)) ** 1.2
        a = np.radians(turn)
        c, n = np.cos(a), np.sin(a)
        dx = foot[0] - top[0]
        size = float(np.clip((FLOOR - 6 - (1160 + y) - dx * n) / ((foot[1] - top[1]) * c), 0.55, 1.08))
        at = lambda p: np.array([p[0] - HIP[0], FLOOR + (p[1] - FLOOR) * size - 1500])
        spin = lambda v: np.array([v[0] * c - v[1] * n, v[0] * n + v[1] * c])
        return HIP[0] + x - (HIP[0] + spin(at(top))[0]), FLOOR - 6 - (1500 + spin(at(foot))[1]), turn, size

    for a0, b0 in ((down_crouch, down_seat), (up_crouch, up_stand)):
        for k, prop in enumerate(('x', 'y', 'rotate', 'stretch')):
            tracks.setdefault(f'fall_legs_2.{prop}', []).extend([[round(float(x), 4), round(float(crouch(x)[k]), 4), 'linear'] for x in np.linspace(a0, b0, 19)])
    tracks['fall_sit_legs.y'] = keys(lambda t: min(0, torso(t)[1] - SEAT), down_seat, up_crouch)
    tracks['fall_sit_legs.x'] = keys(lambda t: 0.6 * (torso(t)[0] - SHIFT), down_seat, up_crouch)
    tracks['fall_sit_skirt.rotate'] = keys(lambda t: -0.65 * torso(t)[2], down_seat, up_crouch, 0.08)

    # Arms: + turns the left hand outwards, - the right one
    tracks['arm_left.rotate'] = keys(curve((0, 0), (0.05, 17), (0.1, 17), (FREE_L, 4), (3.04, -4), (3.22, -13), (3.45, -11), (END, 0)), tolerance=0.15)
    tracks['arm_right.rotate'] = keys(curve((0, 0), (0.05, -17), (0.1, -17), (FREE_R, 10), (3.04, 9), (3.22, 13), (3.45, 11), (END, 0)), tolerance=0.15)
    for side, sign in (('left', 1), ('right', -1)):
        lean_in = [(3.04, -1), (3.22, -4), (3.45, -3), (END, 0)]
        out = [(0, 0), (0.07, 17), (0.13, 27), (0.2, 24), (0.33, 10), (0.45, 2), (UP, 2)] if side == 'left' else [(0, 0), (0.07, 14), (0.13, 24), (0.24, 26), (0.3, 24), (REST, 20), (0.56, 0), (LIFT, 0), (SWAP, 20), (BACK, 20), (DOWN, 0), (UP, 0)]
        tracks[f'fall_sleeve_{side}.rotate'] = keys(lambda t: sign * curve(*out, *lean_in)(t), tolerance=0.15)
    # Where one picture of an arm hands over to the next, both have the elbow and the hand in about the same place
    tracks['fall_hand_left.rotate'] = keys(curve((FLAIL, -37), (0.135, 8), (0.17, 7), (PLANT, -24)), FLAIL, PLANT, 0.15)
    tracks['fall_hand_left.scale'] = keys(curve((FLAIL, 1.12), (0.12, 1), (PLANT, 1)), FLAIL, PLANT, 0.002)
    tracks['fall_throw_upper.rotate'] = keys(curve((0, 0), (0.05, -13), (UP_THERE, -15)), THROW, UP_THERE, 0.15)
    tracks['fall_throw_upper.scale'] = keys(curve((0, 1), (UP_THERE, 0.88)), THROW, UP_THERE, 0.002)
    tracks['fall_throw_fore.rotate'] = keys(curve((0, 0), (UP_THERE, -94)), THROW, UP_THERE, 0.3)
    tracks['fall_throw_fore.scale'] = keys(curve((0, 1), (UP_THERE, 1.08)), THROW, UP_THERE, 0.002)
    tracks['fall_hand_right.rotate'] = keys(curve((UP_THERE, -6), (0.14, -4), (0.24, -10), (0.29, -8), (REST, -4)), UP_THERE, REST, 0.15)
    tracks['fall_hand_right_fore.rotate'] = keys(curve((UP_THERE, 30), (0.145, -5), (0.2, 0), (0.27, 2), (REST, 26)), UP_THERE, REST, 0.3)

    seat = 1.6
    palm_world = world(palm, seat)

    def planted(t):
        """Turn and size of the arm that keep the palm on its place on the floor."""
        u = float(smooth(min((t - PLANT) / 0.075, (FREE_L - t) / 0.12)))
        shoulder, (_, _, lean, _, _) = world(SHOULDER_L, t), torso(t)
        now, was = palm_world - shoulder, palm - np.array(SHOULDER_L)
        turn = np.degrees(np.arctan2(now[1], now[0]) - np.arctan2(was[1], was[0])) - lean
        return turn * u + (6 * (1 - u) if t < 1 else 0), 1 + (np.clip(np.hypot(*now) / np.hypot(*was), 0.93, 1.08) - 1) * u

    tracks['fall_arm_floor.rotate'] = keys(lambda t: planted(t)[0], PLANT, FREE_L, 0.05)
    tracks['fall_arm_floor.scale'] = keys(lambda t: planted(t)[1], PLANT, FREE_L, 0.0008)
    tracks['fall_lap_upper.rotate'] = keys(curve((REST, -18), (0.56, 0), (LIFT, 0), (SWAP, -22), (BACK, -22), (DOWN, 0), (UP, 0), (FREE_R, -1)), REST, FREE_R, 0.1)
    tracks['fall_lap_upper.scale'] = keys(curve((REST, 1.1), (0.54, 1), (LIFT, 1), (SWAP, 0.8), (BACK, 0.8), (DOWN, 1), (FREE_R, 1)), REST, FREE_R, 0.002)
    tracks['fall_lap_fore.rotate'] = keys(curve((REST, -120), (0.59, 0), (LIFT, 0), (SWAP, 100), (BACK, 100), (DOWN, 0), (UP, 0), (FREE_R, -40)), REST, FREE_R, 0.15)
    tracks['fall_lap_fore.scale'] = keys(curve((LIFT, 1), (SWAP, 1.22), (BACK, 1.22), (DOWN, 1)), LIFT, DOWN, 0.002)
    lower = curve((SWAP, 16), (EYE - 0.03, 0), (DONE + 0.03, 0), (BACK, 16))
    tracks['fall_wipe_upper.rotate'] = tracks['fall_wipe_sleeve.rotate'] = keys(lower, SWAP, BACK, 0.1)

    def wiping_hand(t):
        base = curve((SWAP, -57), (EYE, 9), (DONE, 9), (BACK, -57))(t)
        return base + (4 * np.sin(2 * np.pi * (t - EYE) / 0.295) * np.sin(np.pi * (t - EYE) / (DONE - EYE)) if EYE < t < DONE else 0)

    tracks['fall_wipe_fore.rotate'] = keys(wiping_hand, SWAP, BACK, 0.12)

    for prop, far in (('x', -8), ('y', -5)):
        tracks[f'fall_wipe_fore.{prop}'] = keys(curve((SWAP, 0), (EYE, far), (DONE, far), (BACK, 0)), SWAP, BACK, 0.3)

    low = lambda t: max(0.0, torso(t)[1]) / SEAT
    tracks['shadow.scale'] = keys(lambda t: 1.0 + 0.45 * low(t), tolerance=0.005)
    tracks['shadow.x'] = keys(lambda t: 0.5 * torso(t)[0] + 20 * low(t), tolerance=0.6)

    motion = {
        'format': 'pkp-action/1', 'id': 'fall', 'characterId': 'chunhyang', 'label': '꽈당',
        'description': '발이 미끄러져 폭 주저앉고, 바닥을 짚은 채 눈물을 닦다가 수줍게 웃으며 일어나기',
        'duration': END, 'states': {'T1': T1, 'T2': round(UP - T1, 3), 'T1R': round(END - UP, 3)}, 'floor': FLOOR,
        'keep': list(IDLE_LAYERS), 'windows': windows, 'parts': parts, 'tracks': tracks,
    }
    (OUT / 'motion.json').write_text(json.dumps(motion, ensure_ascii=False, indent=2) + '\n')
    print(f'Built chunhyang/fall: {len(parts)} parts, {sum(f.stat().st_size for f in images.glob("*.png")) // 1024} KB; crouch {down_crouch}-{down_seat}, {up_crouch}-{up_stand}')
