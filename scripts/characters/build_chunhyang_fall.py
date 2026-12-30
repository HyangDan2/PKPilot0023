#!/usr/bin/env python3
"""Build assets/characters/chunhyang/fall (꽈당) for the v2 outfit.

usage: build_chunhyang_fall.py      (run build_chunhyang.py first)
The body moves exactly as in the skeleton the PO approved: preview_chunhyang_fall_skeleton.py.
Slips, hands up in surprise -> sinks onto one hip, the left hand on the floor -> bows her head -> wipes her tears ->
hand on the lap, smile -> pushes herself up over her knees -> smooths the skirt -> idle.
Everything below the chin is one drawn picture per moment, so no joint can come apart. The head, the face and the
long hair stay the idle layers on top. Between two pictures the body's height and lean carry the drawing along.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

from build_chunhyang import H, OUT as IDLE, PAD, ROOT, SRC, W, face_diff, key, region, skin
from preview_chunhyang_fall_skeleton import END, STOOD, T1, UP, body

OUT = ROOT / 'assets/characters/chunhyang/fall'
IDLE_LAYERS = {layer['name']: layer for layer in json.loads((IDLE / 'manifest.json').read_text())['layers']}
ART = {item['layers'][0]: item for item in json.loads((SRC / 'art.json').read_text())['art'] if item.get('group', '').startswith('fall/')}

FLOOR, SOLE = 2430, 2440                       # the still height of `stretch`, and where the shoes touch
HIP, NECK = (865, 1180), (815, 404)            # of the idle body
PIVOT = (815, 425)

# Each drawn body: its size against the idle body, its tilt in degrees, its neck and its lowest shoe in the picture
CUTS = {
    'down_body_1': (1.01, 0.0, 816.0, 404.1, 2442),
    'down_body_2': (0.85, 14.0, 874.2, 766.6, 2445),
    'down_body_3': (0.92, 12.0, 911.6, 860.6, 2458),
    'down_body_4': (0.955, 12.5, 906.4, 1078.6, 2472),
    'down_body_5': (1.01, 9.0, 901.4, 1322.5, 2430),
    'down_body_4b': (1.065, 8.0, 895.6, 1315.8, 2410),
    'down_body_6': (1.285, -3.0, 783.7, 849.0, 2181),
    'down_body_7': (1.285, -3.0, 783.5, 849.3, 2183),
    'sit_body_2': (1.285, -3.0, 791.5, 849.3, 2181),
    'sit_body_1': (1.285, -3.0, 790.0, 850.5, 2184),
    'sit_body_4': (1.285, -3.0, 787.2, 847.7, 2184),
    'sit_body_3': (1.285, -3.0, 791.5, 853.3, 2187),
    'up_body_2': (0.98, 9.5, 938.1, 1344.2, 2398),
    'up_body_3': (0.975, 11.5, 932.2, 1182.3, 2463),
    'up_body_4': (0.93, 6.0, 870.1, 892.0, 2428),
    'up_body_4b': (0.84, 3.0, 844.2, 972.0, 2445),
    'up_body_5': (1.0, -0.5, 814.4, 402.0, 2443),
}

LABELS = {
    'down_body_1': '놀란 몸', 'down_body_2': '미끄러지는 몸 1', 'down_body_3': '미끄러지는 몸 2', 'down_body_4': '주저앉는 몸 1',
    'down_body_5': '주저앉는 몸 2', 'down_body_4b': '바닥에 닿는 몸', 'down_body_6': '앉은 몸, 팔 벌림', 'down_body_7': '앉은 몸, 팔 내림',
    'sit_body_2': '앉은 몸, 손은 무릎', 'sit_body_1': '앉은 몸, 손은 허리', 'sit_body_4': '앉은 몸, 손은 가슴', 'sit_body_3': '앉은 몸, 손은 눈',
    'up_body_2': '일어나는 몸 1', 'up_body_3': '일어나는 몸 2', 'up_body_4': '일어나는 몸 3', 'up_body_4b': '일어나는 몸 4', 'up_body_5': '치마를 매만지는 몸',
    'fall_wipe_hand': '눈물 닦는 손',
    'fall_round_eyes': '놀란 눈', 'fall_round_mouth': '놀란 입', 'fall_cry_eyes': '우는 눈', 'fall_cry_mouth': '우는 입',
    'fall_smile_eyes': '웃는 눈', 'fall_smile_mouth': '웃는 입',
}

parts, windows, tracks = [], {}, {}
WIDE = 500                                      # room beside the canvas for arms flung out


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


def rgba_img(col, alp):
    return Image.fromarray(np.dstack([col, alp * 255.0]).clip(0, 255).round().astype(np.uint8), 'RGBA')


def drawn(name):
    """A drawn body on the canvas of the idle body, neck on neck and as large, without its head. Also its key and its map to the picture."""
    item = ART[name]
    if item['use'] != 'part':
        raise SystemExit(f"{item['file']} is marked {item['use']} in art.json, so it cannot become an engine layer")
    size, turn, nx, ny, _ = CUTS[name]
    col, alp = skin(key(np.array(Image.open(SRC / item['file']).convert('RGB'), dtype=np.float32)))
    # Cut along the collar as the idle body is: the head brings its own neck
    a = np.radians(turn)
    yy, xx = np.mgrid[:H, :W].astype(np.float32)
    u = NECK[0] + ((xx - nx) * np.cos(a) + (yy - ny) * np.sin(a)) / size
    v = NECK[1] + ((yy - ny) * np.cos(a) - (xx - nx) * np.sin(a)) / size
    # Along the top of the choker, then down the collar on the right, where the drawn chin and earring end lower
    edge = np.where(u < 760, 377, np.where(u < 860, 387 + (u - 769) * 0.14, np.minimum(389 + (u - 860) * 0.65, 440)))
    line = np.clip((v - edge) / np.where((u > 760) & (u < 860), 8, 1.5) + 1, 0, 1)
    alp = alp * np.where(np.abs(u - NECK[0]) < 215, line, 1)          # a raised hand beside the head stays whole
    col[..., 1] = np.minimum(col[..., 1], 0.5 * col[..., 0] + 0.5 * col[..., 2] + 1)          # no green cast on the white shirt
    # Loose strands of the drawn hair are not joined to the body
    pieces, count = nd.label(alp > 0.15)
    body_piece = 1 + int(np.argmax(nd.sum(alp, pieces, range(1, count + 1))))
    alp = alp * nd.binary_dilation(pieces == body_piece, iterations=2)
    return rgba_img(col, alp)


def settle(img, name):
    size, _, nx, ny, _ = CUTS[name]
    way = (size, 0, nx - size * (NECK[0] + WIDE), 0, size, ny - size * NECK[1])
    pre = np.array(img).astype(np.float32)
    pre[..., :3] *= pre[..., 3:] / 255
    sigma = max(0.0, 0.42 * (size - 1))
    out = np.dstack([np.array(Image.fromarray(nd.gaussian_filter(pre[..., i], sigma)).transform((W + 2 * WIDE, H), Image.AFFINE, way, Image.BICUBIC)) for i in range(4)])
    out[..., :3] *= 255 / np.maximum(out[..., 3:], 1)
    return Image.fromarray(out.clip(0, 255).round().astype(np.uint8), 'RGBA')


def add(name, image, z, pivot, parent, when_shown, breath=1, shift=0):
    alpha = np.array(image)[..., 3] > 5
    ys, xs = np.where(alpha)
    x0, y0 = max(0, int(xs.min()) - PAD), max(0, int(ys.min()) - PAD)
    x1, y1 = min(image.width, int(xs.max()) + PAD), min(image.height, int(ys.max()) + PAD)
    # Steps of 4 in colour cannot be seen, and make the file a third smaller
    a = np.array(image.crop((x0, y0, x1, y1))).astype(np.int16)
    a[..., :3] = np.minimum((a[..., :3] + 2) // 4 * 4, 255) * (a[..., 3:] > 0)
    Image.fromarray(a.astype(np.uint8), 'RGBA').save(OUT / 'images' / f'{name}.png', optimize=True)
    entry = {'name': name, 'label': LABELS[name], 'src': f'images/{name}.png', 'rect': [x0 - shift, y0, x1 - x0, y1 - y0],
             'z': z, 'pivot': list(pivot), 'breath': breath}
    if parent is not None:
        entry['parent'] = parent
    parts.append(entry)
    windows[name] = [[round(a, 4), round(b, 4)] for a, b in when_shown]
    return entry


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


def neck(t):
    x, y, lean, _, _ = torso(t)
    a = np.radians(lean)
    px, py = NECK[0] - HIP[0], NECK[1] - HIP[1]
    return HIP[0] + x + px * np.cos(a) - py * np.sin(a), HIP[1] + y + px * np.sin(a) + py * np.cos(a)


def tall(name):
    size, _, _, ny, sole = CUTS[name]
    return (sole - ny) / size


def between(a, b, start, stop):
    """When the body is half way, in height, from one drawing to the next."""
    ts = np.linspace(start, stop, 2001)
    return round(float(ts[np.abs(np.array([SOLE - neck(t)[1] for t in ts]) - np.sqrt(tall(a) * tall(b))).argmin()]), 4)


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



if __name__ == '__main__':
    images = OUT / 'images'
    images.mkdir(parents=True, exist_ok=True)
    for old in images.glob('*.png'):
        old.unlink()

    START, BACK_TO_IDLE = 0.03, 3.215                # the idle body hands over, and takes over again
    LIFT, WIPE, DONE = 1.06, 1.2, 2.02               # right hand from the lap to the eye, and down again
    SAD, SMILE, CALM = 0.56, 2.04, 3.40
    STEP = 0.065

    # 1. When each drawn body is shown
    line = [('down_body_1', START), ('down_body_2', 0.092), ('down_body_3', between('down_body_2', 'down_body_3', 0.1, T1 * 0.75)),
            ('down_body_4', between('down_body_3', 'down_body_4', 0.1, 0.33)), ('down_body_5', between('down_body_4', 'down_body_5', 0.1, 0.33)),
            ('down_body_4b', 0.312), ('down_body_6', 0.345), ('down_body_7', 0.43), ('sit_body_2', 0.5),
            ('sit_body_1', LIFT), ('sit_body_4', LIFT + STEP), ('sit_body_3', WIPE), ('sit_body_4', DONE), ('sit_body_1', DONE + STEP), ('sit_body_2', DONE + 2 * STEP),
            ('up_body_2', UP), ('up_body_3', between('up_body_2', 'up_body_3', UP, STOOD)), ('up_body_4', between('up_body_3', 'up_body_4', UP, STOOD)),
            ('up_body_4b', between('up_body_4', 'up_body_4b', UP, STOOD)), ('up_body_5', between('up_body_4b', 'up_body_5', UP, STOOD)), (None, BACK_TO_IDLE)]
    shown = {}
    for (name, a), (_, b) in zip(line, line[1:]):
        shown.setdefault(name, []).append([a, b])

    # 2. The drawn bodies
    def follow(entry, name, when_shown, seated):
        """The shoes stay on the floor and the neck stays under the head: height by `stretch`, lean by `morph`."""
        x, y, w, h = entry['rect']
        high, rows_ = tall(name), 24
        foot, still = NECK[1] + high, 1.0 if not seated else 0.62
        lean = [np.clip(1 - (y + h * r / (rows_ - 1) - NECK[1]) / (high * still), 0, 1.15) ** (1.4 if seated else 1.0) for r in range(rows_)]
        entry['morph'] = {'columns': 2, 'rows': rows_, 'points': [v for k in lean for v in (round(float(k), 4), 0, round(float(k), 4), 0)]}
        mids = [neck((a + b) / 2)[0] for a, b in when_shown]
        base = (SEATED_X if seated else mids[0]) - NECK[0]
        size = lambda t: (SOLE - neck(t)[1]) / high
        for prop, value, tolerance in (('x', lambda t: base, 1), ('stretch', size, 0.0008), ('morph', lambda t: neck(t)[0] - NECK[0] - base, 0.3),
                                       ('y', lambda t: SOLE - (FLOOR + (foot - FLOOR) * size(t)), 0.3)):
            track = []
            for a, b in when_shown:
                track += [k for k in keys(value, a, b, tolerance) if not track or k[0] > track[-1][0]]
            tracks[f"{entry['name']}.{prop}"] = track

    SEATED_X = neck(0.75)[0]
    for name in CUTS:
        picture, seated = drawn(name), CUTS[name][0] == 1.285
        if name == 'sit_body_3':
            # The forearm goes in front of the face
            outline = [(962, 739), (975, 735), (1000, 737), (1025, 732), (1045, 736), (1062, 736), (1360, 900), (1360, 1190), (1290, 1176), (1226, 1144), (1200, 1118), (1180, 1088),
                       (1163, 1055), (1149, 1000), (1125, 950), (1098, 914), (1084, 905), (1076, 880), (1060, 858), (1030, 854), (1000, 836), (975, 815), (950, 797), (944, 793), (936, 789), (934, 780), (941, 765), (946, 752)]
            arm = region(outline, 0.8)
            item = SRC / ART[name]['file']
            col, alp = skin(key(np.array(Image.open(item).convert('RGB'), dtype=np.float32)))
            hair = nd.gaussian_filter((region([(945, 750), (978, 750), (978, 800), (945, 800)], 0) > 0.5).astype(np.float32) * (col.mean(axis=2) < 105), 0.8)
            hand = settle(rgba_img(col, alp * arm * (1 - np.clip(hair * 1.5, 0, 1))), name)
            yy, xx = np.mgrid[:H, :W]
            keep = np.clip(60 - np.hypot(xx - 1245, yy - 1115), 0, 1)
            a = np.array(picture).astype(np.float32)
            # The upper arm runs on a little under the forearm, without the forearm's outline
            gone = nd.binary_dilation(arm > 0.05, iterations=5)
            under = gone & (yy > 1012) & (xx < 1235) & (nd.distance_transform_edt(gone) < 30)
            near = nd.distance_transform_edt(gone, return_distances=False, return_indices=True)
            filled = nd.gaussian_filter(a[tuple(near)], (3, 3, 0))
            a = np.where((under & (keep < 0.5))[..., None], filled, a)
            a[..., 3] *= np.maximum(nd.gaussian_filter((~gone | under).astype(np.float32), 0.7), keep)
            picture = Image.fromarray(a.round().astype(np.uint8), 'RGBA')
            size, _, nx, ny, _ = CUTS[name]
            elbow = (NECK[0] + (1245 - nx) / size, NECK[1] + (1115 - ny) / size)
            follow(add('fall_wipe_hand', hand, 28.0, elbow, None, shown[name], 1, WIDE), name, shown[name], seated)
        follow(add(name, settle(picture, name), 8.0, NECK, None, shown[name], 1, WIDE), name, shown[name], seated)

    rub = lambda t: curve((WIPE, 3), (WIPE + 0.1, 0), (DONE - 0.1, 0), (DONE, 3))(t) + 2 * np.sin(2 * np.pi * (t - WIPE) / 0.295) * np.sin(np.pi * np.clip((t - WIPE) / (DONE - WIPE), 0, 1))
    tracks['fall_wipe_hand.rotate'] = keys(rub, WIPE, DONE, 0.1)

    # 3. Faces
    for name, lasts in (('round', [[0.0, SAD]]), ('cry', [[SAD, SMILE]]), ('smile', [[SMILE, CALM]])):
        eyes, mouth = extract_face_parts(f'fall_face_{name}.png')
        add(f'fall_{name}_eyes', eyes, 12.0, PIVOT, 'head', lasts)
        add(f'fall_{name}_mouth', mouth, 13.0, PIVOT, 'head', lasts)

    # 4. Idle layers. The body is hidden but still leads the head
    for layer in ('torso', 'leg_left', 'leg_right', 'arm_left', 'arm_right'):
        windows[layer] = [[0.0, START], [BACK_TO_IDLE, END]]
    windows['eyes'] = windows['mouth'] = [[CALM, END]]

    # 5. Tracks
    tracks['torso.x'] = keys(lambda t: torso(t)[0])
    tracks['torso.y'] = keys(lambda t: torso(t)[1], tolerance=0.6)
    tracks['torso.rotate'] = keys(lambda t: torso(t)[2], tolerance=0.06)
    tracks['head.rotate'] = keys(lambda t: torso(t)[3], tolerance=0.08)
    tracks['head.y'] = keys(lambda t: np.clip(0.4 * torso(t)[4], -4, 10), tolerance=0.2)
    for leg in ('leg_left', 'leg_right'):
        tracks[f'{leg}.x'] = keys(lambda t: torso(t)[0] if t < START or t > BACK_TO_IDLE else 0)
        tracks[f'{leg}.stretch'] = keys(lambda t: np.clip(1 - 0.5 * torso(t)[1] / (FLOOR - 1230), 0.99, 1.01) if t < START or t > BACK_TO_IDLE else 1, tolerance=0.002)
    # Arms: + turns the left hand outwards, - the right one
    tracks['arm_left.rotate'] = keys(curve((0, 0), (START, 9), (0.1, 9), (3.0, -9), (BACK_TO_IDLE, -9), (3.62, 0), (END, 0)), tolerance=0.1)
    tracks['arm_right.rotate'] = keys(curve((0, 0), (START, -9), (0.1, -9), (3.0, 9), (BACK_TO_IDLE, 9), (3.62, 0), (END, 0)), tolerance=0.1)

    low = lambda t: max(0.0, torso(t)[1]) / 985
    tracks['shadow.scale'] = keys(lambda t: 1.0 + 0.45 * low(t), tolerance=0.005)
    tracks['shadow.x'] = keys(lambda t: 0.5 * torso(t)[0] + 20 * low(t), tolerance=0.6)

    motion = {
        'format': 'pkp-action/1', 'id': 'fall', 'characterId': 'chunhyang', 'label': '꽈당',
        'description': '발이 미끄러져 폭 주저앉고, 바닥을 짚은 채 눈물을 닦다가 수줍게 웃으며 일어나기',
        'duration': END, 'states': {'T1': T1, 'T2': round(UP - T1, 3), 'T1R': round(END - UP, 3)}, 'floor': FLOOR,
        'keep': list(IDLE_LAYERS), 'windows': windows, 'parts': parts, 'tracks': tracks,
    }
    (OUT / 'motion.json').write_text(json.dumps(motion, ensure_ascii=False, indent=2) + '\n')
    print(f'Built chunhyang/fall: {len(parts)} parts, {sum(f.stat().st_size for f in images.glob("*.png")) // 1024} KB')
    for (name, a), (_, b) in zip(line, line[1:]):
        print(f'  {a:.3f}-{b:.3f} {name:13} stretch {(SOLE - neck(a)[1]) / tall(name):.2f}-{(SOLE - neck(b)[1]) / tall(name):.2f}')
