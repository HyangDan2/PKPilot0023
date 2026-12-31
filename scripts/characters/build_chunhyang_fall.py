#!/usr/bin/env python3
"""Build assets/characters/chunhyang/fall (꽈당) from separated parts.

usage: build_chunhyang_fall.py      (run build_chunhyang.py first)
Timing and acting: preview_chunhyang_fall_skeleton_v5.py, which the PO approved. Slips, both hands over her mouth ->
sinks to the floor with her knees together and her feet apart (a slight W), still covering it -> the right hand wipes a tear -> both hands on the skirt, a smile ->
two held drawings of the rise -> idle.
Shirt, two sleeves, upper arms, forearms, skirts and legs are parts of their own, each drawn on past its joint, and
turn at shoulder, elbow and waist. The parts lie in the picture where the whole-body key picture has them.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator

from build_chunhyang import H, OUT as IDLE, PAD, ROOT, SRC, W, face_diff, key, region, skin

OUT = ROOT / 'assets/characters/chunhyang/fall'
IDLE_LAYERS = {layer['name']: layer for layer in json.loads((IDLE / 'manifest.json').read_text())['layers']}
ART = {item['layers'][0]: item for item in json.loads((SRC / 'art.json').read_text())['art'] if item.get('group', '').startswith('fall/') and item['layers']}

FLOOR = 2430
T1, UP, LIFT, KNEES, STAND, OPEN, END = 0.42, 2.4, 2.435, 2.475, 2.615, 2.86, 3.14      # off the floor, deep bend, bent knees, upright, hands open
FAST = 2.1                                                  # speed of the falling and the rising part
START = 0.05                                                # the idle layers hand over to the parts
PIVOT, WAIST = (815, 425), (866, 826)                       # of the head, and the middle of the waistband of the idle body
CROWN = (775, 95)                                           # where the long back hair hangs from: it turns there, so it never leaves the head
SHOULDER = {'left': (655, 520), 'right': (1010, 525)}
UPPER = {'left': 'fall_upper_left', 'right': 'sit_upper_right'}     # the left one is the idle arm, cut at the elbow
ELBOW = {'left': (607, 868), 'right': (1060, 868)}

LABELS = {
    'sit_shirt': '셔츠 몸통', 'sit_sleeve_left': '왼쪽 소매', 'sit_sleeve_right': '오른쪽 소매', 'fall_upper_left': '왼쪽 위팔', 'sit_upper_right': '오른쪽 위팔',
    'sit_fore_left': '왼쪽 아래팔, 입 가림', 'sit_fore_right': '오른쪽 아래팔, 입 가림', 'sit_fore_wipe': '오른쪽 아래팔, 눈물 닦기',
    'fall_lap_upper_left': '왼쪽 위팔, 무릎', 'sit_lap_left': '왼쪽 아래팔, 무릎', 'fall_lap_upper_right': '오른쪽 위팔, 무릎', 'sit_lap_right': '오른쪽 아래팔, 무릎',
    'fall_skirt': '선 치마', 'w_bent_skirt': '굽힌 치마', 'w_deep_skirt': '깊게 굽힌 치마', 'w_wrap_front': '앉은 치마 앞판', 'w_wrap_back': '앉은 치마 뒤판', 'w_low_hair': '앉은 뒷머리',
    'w_bent_leg_left': '굽힌 왼다리', 'w_bent_leg_right': '굽힌 오른다리', 'w_deep_leg_left': '깊게 굽힌 왼다리', 'w_deep_leg_right': '깊게 굽힌 오른다리',
    'w_wrap_leg_left': '앉은 왼다리', 'w_wrap_leg_right': '앉은 오른다리',
    'fall_round_eyes': '놀란 눈', 'fall_round_mouth': '놀란 입', 'fall_cry_eyes': '우는 눈', 'fall_cry_mouth': '우는 입',
    'fall_smile_eyes': '웃는 눈', 'fall_smile_mouth': '웃는 입',
}

parts, windows, tracks = [], {}, {}


def curve(*points):
    """Runs through every point without stopping at it."""
    t, v = zip(*points)
    f = PchipInterpolator(t, v)
    return lambda x: float(f(np.clip(x, t[0], t[-1])))


def rgba_img(col, alp):
    return Image.fromarray(np.dstack([col, alp * 255.0]).clip(0, 255).round().astype(np.uint8), 'RGBA')


def drawn(name, keep=None, move=(0, 0), size=1.0, about=(0, 0), tall=1.0):
    """A received part, keyed, cut to `keep` (0..1 per pixel of the picture), then moved into the idle canvas."""
    item = ART[name]
    if item['use'] != 'part':
        raise SystemExit(f"{item['file']} is marked {item['use']} in art.json, so it cannot become an engine layer")
    col, alp = skin(key(np.array(Image.open(SRC / item['file']).convert('RGB'), dtype=np.float32), not name.startswith(('w_low', 'w_wrap'))))          # her shoe is where others have the mark
    col[..., 1] = np.minimum(col[..., 1], 0.5 * col[..., 0] + 0.5 * col[..., 2] + 1)          # no green cast
    if name.startswith('sit_fore'):
        col[..., 2] = np.minimum(col[..., 2], col[..., 0])          # nor the blue of the head they were drawn over
    pieces, count = nd.label(alp > 0.15)
    alp = alp * nd.binary_dilation(pieces == 1 + int(np.argmax(nd.sum(alp, pieces, range(1, count + 1)))), iterations=2)
    if keep is not None:
        alp = alp * (keep(col) if callable(keep) else keep)
    return shifted(rgba_img(col, alp), move, size, about, tall)


def shifted(img, move, size=1.0, about=(0, 0), tall=1.0):
    if size == tall == 1.0:
        out = Image.new('RGBA', (W, H))
        out.paste(img, (int(move[0]), int(move[1])))
        return out
    pre = np.array(img).astype(np.float32)
    pre[..., :3] *= pre[..., 3:] / 255
    s, v = 1 / size, 1 / (size * tall)
    way = (s, 0, about[0] - s * (about[0] + move[0]), 0, v, about[1] - v * (about[1] + move[1]))
    out = np.dstack([np.array(Image.fromarray(pre[..., i]).transform((W, H), Image.AFFINE, way, Image.BICUBIC)) for i in range(4)])
    out[..., :3] *= 255 / np.maximum(out[..., 3:], 1)
    return Image.fromarray(out.clip(0, 255).round().astype(np.uint8), 'RGBA')


# The W poses. waist: top edge of the waistband in the key picture, and floor: its lowest point there. size: of the key body against the idle one
W_POSE = {
    'wrap': dict(waist=[(672, 1942), (723, 1950), (799, 1952), (861, 1947), (924, 1930)], floor=2432, on=2432, size=1.0),      # already in canvas place
    'deep': dict(waist=[(731, 1704), (800, 1725), (876, 1734), (965, 1721)], floor=2468, on=2432, size=1.06),
    'bent': dict(waist=[(735, 1458), (793, 1473), (869, 1477), (955, 1463)], floor=2468, on=2432, size=1.10),
}
# Size and place that lay each received picture on its key picture
W_FIT = {
    'w_wrap_leg_left': (0.988, (-1.5, 24.8)), 'w_wrap_leg_right': (1.0115, (-21.9, -31.9)),
    'w_deep_leg_left': (0.9767, (-0.7, 46.2)), 'w_deep_leg_right': (0.987, (0.6, 32.9)),
    'w_bent_leg_left': (0.9902, (-1.7, 19.5)), 'w_bent_leg_right': (1.0149, (-22.5, -36.0)),
}

# The skirts are drawn in canvas place: size and place against the thighs, and the hem as received (x, y) where it has to be brought level
SKIRT = {'wrap': (0.9697, (14.4, 62.9), None), 'bent': (0.8807, (90.4, 188.5), None),
         'deep': (0.8835, (92.0, 229.0), [(606, 2015), (640, 2030), (700, 2036), (800, 2015), (900, 1992), (960, 1985), (1060, 1988)])}


def w_place(pose, point):
    """From the key picture into the canvas."""
    p = W_POSE[pose]
    cx = (p['waist'][0][0] + p['waist'][-1][0]) / 2
    return cx + p['size'] * (point[0] - cx), p['on'] + p['size'] * (point[1] - p['floor'])


def w_waist(pose):
    p = W_POSE[pose]['waist']
    return w_place(pose, ((p[0][0] + p[-1][0]) / 2, max(y for _, y in p)))


def nylon(a):
    """The stocking: brown, neither skin nor shoe."""
    r, g, b = (a[..., i].astype(np.float32) for i in range(3))
    return (r < 205) & (r > 45) & (r - b > 7) & (r > g + 3) & (r + g + b < 480)


def w_skirt(pose, band):
    """The tight skirt of a pose, up to the top of the waistband, which is `band` wide."""
    size, move, hem = SKIRT[pose]
    img = drawn('w_wrap_front' if pose == 'wrap' else f'w_{pose}_skirt', None, (0, 0))
    if hem:          # from the waist seam down, every column ends at the same height
        seam, level = 1660, 2005
        end = np.interp(xx[0], *zip(*hem))[None]
        a = np.array(img).astype(np.float32)
        a[..., :3] *= a[..., 3:] / 255
        at = np.where(yy > seam, seam + (yy - seam) * (end - seam) / (level - seam), yy)
        a = np.dstack([nd.map_coordinates(a[..., i], [at, xx], order=1) for i in range(4)])
        a[..., :3] *= 255 / np.maximum(a[..., 3:], 1)
        img = Image.fromarray(a.clip(0, 255).round().astype(np.uint8), 'RGBA')
    x, y = zip(*(w_place(pose, q) for q in W_POSE[pose]['waist']))
    img = shifted(img, move, size)
    # The waistband is as wide as the shirt, easing into the hips
    a = np.array(img).astype(np.float32)
    top, (px, _) = int(max(y)) + 4, w_waist(pose)
    on = np.where(a[top, :, 3] > 128)[0]
    mid, wide = (on[0] + on[-1]) / 2, (band + 2) / (on[-1] - on[0])
    ease = np.clip((yy - top) / 190, 0, 1)
    ease = 1 - ease * ease * (3 - 2 * ease)
    a[..., :3] *= a[..., 3:] / 255
    at = mid + (xx - (mid + (px - mid) * ease)) / (1 + (wide - 1) * ease)
    a = np.dstack([nd.map_coordinates(a[..., i], [yy, at], order=1) for i in range(4)])
    a[..., :3] *= 255 / np.maximum(a[..., 3:], 1)
    img = Image.fromarray(a.clip(0, 255).round().astype(np.uint8), 'RGBA')
    return masked(img, np.clip(yy - np.interp(xx[0], x, y)[None] + 1, 0, 1))


def w_part(name):
    pose = name.split('_')[1]
    size, (mx, my) = W_FIT[name]
    ox, oy = w_place(pose, (0, 0))
    f = W_POSE[pose]['size']
    img = drawn(name, None, (ox + f * mx, oy + f * my), size * f)
    # The stocking takes the colours it has in the key picture
    a = np.array(img).astype(np.float32)
    k = a if pose == 'wrap' else np.array(shifted(Image.open(SRC / f'gemini-fall/w/w_key_{pose}.png').convert('RGBA'), (ox, oy), f)).astype(np.float32)
    here = nylon(a) & (a[..., 3] > 200)
    both = nd.binary_erosion(here, iterations=2) & nylon(k)
    if pose == 'deep':           # the key picture has no band there
        both &= yy > w_place(pose, (0, 2090))[1]
    idle = np.array(idle_layer('leg_left' if name.endswith('left') else 'leg_right')).astype(np.float32)
    worn = nylon(idle) & (idle[..., 3] > 200)
    q = np.linspace(1, 99, 25)
    soft = nd.gaussian_filter(here.astype(np.float32), 1.2)[..., None]
    new = a[..., :3].copy()
    for i in range(3):
        p, r = (np.percentile(a[..., i][here], q), np.percentile(idle[..., i][worn], q)) if pose == 'wrap' else (np.percentile(a[..., i][both], q), np.percentile(k[..., i][both], q))
        new[..., i] += np.interp(a[..., i], np.concatenate([[0], p]), np.concatenate([[0], r - p]))
    # and on the whole those of the standing legs, so it does not change when the poses do
    new += idle[worn][:, :3].mean(axis=0) - new[here].mean(axis=0)
    a[..., :3] = a[..., :3] * (1 - soft) + new * soft
    # The bare thigh too: the received skin is whiter than hers
    skin = lambda p: (p[..., 3] > 200) & (p[..., :3].min(axis=2) > 150)
    if skin(a).sum() > 50:
        tone = nd.gaussian_filter(skin(a).astype(np.float32), 1.2)[..., None]
        a[..., :3] += tone * (np.median(idle[skin(idle)][:, :3], axis=0) - np.median(a[skin(a)][:, :3], axis=0))
    return Image.fromarray(a.clip(0, 255).round().astype(np.uint8), 'RGBA')


def idle_layer(name):
    out = Image.new('RGBA', (W, H))
    out.paste(Image.open(IDLE / IDLE_LAYERS[name]['src']).convert('RGBA'), tuple(IDLE_LAYERS[name]['rect'][:2]))
    return out


def matched(img):
    """The received cloth takes the colours of the idle blouse, measured where both have it."""
    a, b = (np.array(i).astype(np.float32) for i in (img, idle_layer('torso')))
    same = (a[..., 3] > 250) & (b[..., 3] > 250) & (a[..., :3].min(axis=2) > 150) & (b[..., :3].min(axis=2) > 150)
    a[..., :3] = np.where(a[..., :3].min(axis=2, keepdims=True) > 90, a[..., :3] + b[same][:, :3].mean(axis=0) - a[same][:, :3].mean(axis=0), a[..., :3])
    return Image.fromarray(a.clip(0, 255).round().astype(np.uint8), 'RGBA')


def masked(img, keep):
    a = np.array(img).astype(np.float32)
    a[..., 3] *= keep
    return Image.fromarray(a.round().astype(np.uint8), 'RGBA')


yy, xx = np.mgrid[:H, :W].astype(np.float32)


def necked(img):
    """Her neck goes on under the chin, so that no hair shows between head and collar when she turns her head."""
    head = np.array(idle_layer('head'))
    solid = 372          # the last row where the neck of the head layer is whole
    x = np.where(head[solid, 760:870, 3] > 200)[0] + 760
    a = np.zeros((H, W, 4), np.uint8)
    a[352:408, x[0]:x[-1] + 1] = head[solid, x[0]:x[-1] + 1]
    a[352:408, x[0]:x[-1] + 1, 3] = 255
    out = Image.fromarray(a, 'RGBA')
    out.alpha_composite(img)
    return out


def crowned(img):
    """The back hair comes out from under the head: at the crown it stays inside its outline, and leaves it further down."""
    head = np.maximum(*(np.array(idle_layer(n))[..., 3] for n in ('head', 'hair_front'))) > 128
    a = np.array(img).astype(np.float32)
    a[..., :3] *= a[..., 3:] / 255
    side = lambda m, y: float(np.where(m[y])[0][0])
    rows = np.arange(75, 340, 5)
    ease = np.clip((rows - 90) / 150, 0, 1)
    gap = [(side(head, y) + 7 - side(a[..., 3] > 128, y)) * (1 - e * e * (3 - 2 * e)) for y, e in zip(rows, ease)]
    push = np.interp(yy[:, 0], rows, gap)[:, None] * np.clip((840 - xx) / 120, 0, 1)
    a = np.dstack([nd.map_coordinates(a[..., i], [yy, xx - push], order=1) for i in range(4)])
    a[..., :3] *= 255 / np.maximum(a[..., 3:], 1)
    top = np.where(head.any(axis=0), head.argmax(axis=0), 90)[None]
    a[..., 3] *= np.clip((yy - top - 6) / 3, 0, 1) * (1 - (yy < 90) * ~head.any(axis=0)[None])
    return Image.fromarray(a.clip(0, 255).round().astype(np.uint8), 'RGBA')


def below(point, way, round_):
    """1 on the far side of a joint, closed by a round end of that radius about the joint."""
    n = np.array(way, float) / np.hypot(*way)
    along = (xx - point[0]) * n[0] + (yy - point[1]) * n[1]
    return np.clip(np.maximum(along, round_ - np.hypot(xx - point[0], yy - point[1])) / 7 + 0.5, 0, 1)      # soft, so the joint shows no line


def add(name, image, z, pivot, parent, when_shown):
    alpha = np.array(image)[..., 3] > 5
    ys, xs = np.where(alpha)
    x0, y0 = max(0, int(xs.min()) - PAD), max(0, int(ys.min()) - PAD)
    x1, y1 = min(W, int(xs.max()) + PAD), min(H, int(ys.max()) + PAD)
    # Steps of 4 in colour cannot be seen, and make the file a third smaller
    a = np.array(image.crop((x0, y0, x1, y1))).astype(np.int16)
    a[..., :3] = np.minimum((a[..., :3] + 2) // 4 * 4, 255)
    # Clear pixels next to the picture keep its colour, or its cut edges would be drawn with a dark line
    far, near = nd.distance_transform_edt(a[..., 3] == 0, return_indices=True)
    a[..., :3] = a[..., :3][tuple(near)] * (far < 3)[..., None]
    Image.fromarray(a.astype(np.uint8), 'RGBA').save(OUT / 'images' / f'{name}.png', optimize=True)
    entry = {'name': name, 'label': LABELS[name], 'src': f'images/{name}.png', 'rect': [x0, y0, x1 - x0, y1 - y0],
             'z': z, 'pivot': list(pivot), 'breath': 1}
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


# ---------- Motion ----------
# time: middle of the waistband x, y, lean of the body, turn of the head on it
BODY = [(0, 866, 826, 0, 0), (0.06, 872, 812, 2.5, -2), (0.14, 866, 960, 5, -4), (0.19, 852, 1250, 6, -4), (0.24, 848, 1600, 5, -2), (0.28, 832, 1850, 3, 1), (0.33, 816, 1945, 0, 5), (0.4, 811, 1981, -3, 9),
        (0.52, 811, 1952, -2.5, 8), (0.64, 811, 1962, -2, 8), (0.82, 811, 1959, -2.3, 8.5), (1.0, 811, 1960, -2, 9), (1.18, 813, 1960, 0, 5), (1.7, 813, 1960, 0, 6),
        (1.95, 811, 1961, -2, 8), (2.15, 811, 1959, -2.3, 7), (2.3, 811, 1961, -2, 8),
        # Rising as Hyangdan does: leaning forward off the floor, a short stay on bent knees, then up and a little past upright
        (UP, 812, 1968, 4, 5), (LIFT, 834, 1800, 8, 1), (KNEES, 848, 1480, 10, -2), (2.51, 850, 1310, 10, -4), (2.585, 852, 1272, 9, -3), (STAND, 866, 1050, 7, 0),
        (2.66, 878, 862, 4, 3), (2.7, 866, 812, 0, 7), (2.75, 853, 822, -2, 6), (2.84, 869, 829, 0.9, 2), (2.95, 865, 825.5, -0.2, 1.5), (END, 866, 826, 0, 0)]
path = PchipInterpolator(np.array(BODY)[:, 0], np.array(BODY)[:, 1:])


def body(t):
    return path(min(t, END))


def torso(t):
    """The body turns about its waistband. The same as x, y, rotate of the idle torso about its own pivot."""
    x, y, lean, nod = body(t)
    a, (px, py) = np.radians(lean), IDLE_LAYERS['torso']['pivot']
    dx, dy = px - WAIST[0], py - WAIST[1]
    return x + dx * np.cos(a) - dy * np.sin(a) - px, y + dx * np.sin(a) + dy * np.cos(a) - py, lean, nod


STEPS = (UP, STAND)


def move(name, prop, value, start=0.0, stop=END, tolerance=0.35):
    """Keys of a track; at the steps of the rise it jumps instead of sliding."""
    track, cuts = [], [start, *[s for s in STEPS if start < s < stop], stop]
    for a, b in zip(cuts, cuts[1:]):
        track += keys(value, a, b - (0.0004 if b != stop or b in STEPS else 0), tolerance)
    tracks[f'{name}.{prop}'] = [k for i, k in enumerate(track) if not i or k[0] > track[i - 1][0]]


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

    BENT, DEEP, SEAT = 0.151, 0.222, 0.268          # when the legs change on the way down
    WIPE, WIPED = 1.13, 1.74                        # the right forearm at the eye
    LAP = {'left': 1.14, 'right': 1.8}              # the resting arm takes over on its way down to the skirt
    RAISE = 0.085                                   # and hands over on the way up to the mouth
    SAD, SMILE, CALM = 0.56, 1.9, 2.9

    # 1. Shirt and sleeves
    hem = region([(400, 300), (1300, 300), (1300, 820), (1001, 822), (976, 846), (762, 846), (733, 822), (400, 820)], 0.8)
    # On the right the sleeve comes out from behind the bust, as on the idle body, so the shirt ends at its seam there
    seam = region([(1005, 440), (1005, 552), (1022, 580), (1045, 615), (1047, 668), (1034, 700), (1200, 700), (1200, 440)], 0.8)
    add('sit_shirt', necked(drawn('sit_shirt', hem * (1 - seam))), 7.9, IDLE_LAYERS['torso']['pivot'], 'torso', [[START, OPEN]])
    # The inner side of a sleeve has no outline: it melts into the shirt
    fade = {'left': np.clip((716 - xx) / 24, 0, 1), 'right': 1.0}
    for side in ('left', 'right'):
        add(f'sit_sleeve_{side}', matched(drawn(f'sit_sleeve_{side}', fade[side])), 8.6 if side == 'left' else 7.7, SHOULDER[side], 'torso', [[START, OPEN]])

    # 2. Upper arms: short pieces that slide into the sleeve when the elbow points at us
    SEEN = {'left': [[RAISE, 0.13], [1.07, LAP['left']]], 'right': [[RAISE, 0.13], [1.755, LAP['right']]]}      # else it is inside the sleeve
    for side, image in (('left', idle_layer('arm_left')), ('right', drawn('sit_upper_right'))):
        s, e = np.array(SHOULDER[side], float), np.array(ELBOW[side], float)
        top = s + (e - s) * 0.42
        keep = below(top, e - s, 40) * below(e, s - e, 41)
        add(UPPER[side], masked(image, keep), 7.5, SHOULDER[side], 'torso', SEEN[side])

    # 3. Forearms, elbow on elbow
    def forearm(name, elbow, side, keep, when, z=28.0):
        add(name, drawn(name, keep, (ELBOW[side][0] - elbow[0], ELBOW[side][1] - elbow[1])), z, ELBOW[side], UPPER[side], when)

    def no_shirt(but):
        return lambda col: 1 - nd.gaussian_filter(((col.min(axis=2) > 120) & (col[..., 0] - col[..., 2] < 16) & (but < 0.5)).astype(np.float32), 0.6)

    stub = 1 - region([(500, 1780), (566, 1780), (566, 1803), (552, 1825), (541, 1850), (536, 1868), (500, 1868)], 0.6)
    forearm('sit_fore_left', (572, 1853), 'left', lambda col: no_shirt(np.zeros((H, W)))(col) * stub, [[RAISE, LAP['left']]])
    forearm('sit_fore_right', (972, 1834), 'right', None, [[RAISE, WIPE], [WIPED, LAP['right']]])
    forearm('sit_fore_wipe', (1044, 1806), 'right', no_shirt(region([(895, 1540), (985, 1540), (985, 1660), (895, 1660)], 0)), [[WIPE, WIPED]])

    # 4. Resting arms, one picture parted at the elbow
    for side, elbow, way in (('left', (566, 1962), (0.3, 1)), ('right', (987, 1935), (0.12, 1))):
        to, LAPS = (78, -1187), [[START, RAISE], [LAP[side], OPEN]]
        at = (elbow[0] + to[0], elbow[1] + to[1])
        source = np.array(way, float)
        add(f'fall_lap_upper_{side}', drawn(f'sit_lap_{side}', below(np.add(elbow, 16 * source), -source, 36) * below((elbow[0], elbow[1] - 105), source, 36), to), 7.5, SHOULDER[side], 'torso', LAPS)
        add(f'sit_lap_{side}', drawn(f'sit_lap_{side}', below(elbow, source, 36), to), 9.5, at, f'fall_lap_upper_{side}', LAPS)

    # 5. Skirts: over the shirt, up to the top of the waistband
    line = np.interp(xx[0], [700, 733, 800, 866, 930, 998, 1040], [820, 824, 832, 835, 834, 827, 822])
    standing = masked(idle_layer('torso'), np.clip(yy - line[None] + 1.5, 0, 1))
    across = np.where(np.array(standing)[int(WAIST[1]) + 12, :, 3] > 128)[0]
    band = int(across[-1] - across[0])
    skirts = {
        'fall_skirt': (standing, WAIST, [[START, BENT], [STAND, OPEN]]),
        'w_bent_skirt': (w_skirt('bent', band), w_waist('bent'), [[BENT, DEEP], [KNEES, STAND]]),
        'w_deep_skirt': (w_skirt('deep', band), w_waist('deep'), [[DEEP, SEAT], [LIFT, KNEES]]),
        'w_wrap_front': (w_skirt('wrap', band), w_waist('wrap'), [[SEAT, LIFT]]),
        # The same skirt goes on round her: behind the thighs, and under her where she sits on it
        'w_wrap_back': (drawn('w_wrap_back', None, (17, 17.4), 0.972, tall=1.0203), w_waist('wrap'), [[SEAT, LIFT]]),
    }
    for name, (image, pivot, when) in skirts.items():
        add(name, image, 2.5 if name == 'w_wrap_back' else 8.0, pivot, None, when)
        move(name, 'x', lambda t, p=pivot: body(t)[0] - p[0], when[0][0], when[-1][1])
        if name == 'fall_skirt':
            move(name, 'y', lambda t, p=pivot: body(t)[1] - p[1], when[0][0], when[-1][1], 0.6)
        else:          # tight over the thighs: it changes height together with its legs, so they stay fitted
            move(name, 'stretch', lambda t, p=pivot: (FLOOR - body(t)[1]) / (FLOOR - p[1]), when[0][0], when[-1][1], 0.001)

    # The skirt follows the body late and swings out
    late = lambda t: body(max(0.0, t - 0.03))[2]
    move('fall_skirt', 'rotate', lambda t: (0.7 if t < BENT else 0.3) * late(t), START, OPEN, 0.06)
    for panel in ('w_wrap_front', 'w_wrap_back'):
        move(panel, 'rotate', curve((SEAT, 0), (0.34, 0), (0.4, -1), (0.5, 0.8), (0.62, -0.3), (0.76, 0), (UP, 0)), SEAT, LIFT, 0.05)

    # 6. Legs: the shoes stay on the floor, `stretch` brings the hip to the skirt
    def legs(pose, when):
        waist = w_waist(pose)
        for name, depth in ((f'w_{pose}_leg_right', 3), (f'w_{pose}_leg_left', 4)):
            leg = w_part(name)
            if pose == 'wrap':          # the tight skirt presses the thigh in: nothing of it shows beside the cloth
                cloth = np.maximum(*(np.array(skirts[k][0])[..., 3] for k in ('w_wrap_front', 'w_wrap_back'))) > 128
                edge = [np.where(row)[0][[0, -1]] if row.any() else (0, W) for row in cloth]
                left, right = np.array(edge, float).T[..., None]
                free = np.clip((yy - 2214) / 14, 0, 1)
                leg = masked(leg, np.maximum(np.clip((xx - left - 5) / 2, 0, 1) * np.clip((right - 5 - xx) / 2, 0, 1), free))
            add(name, leg, depth, waist, None, when)
            a, b = when[0][0], when[-1][1]
            move(name, 'stretch', lambda t: (FLOOR - body(t)[1]) / (FLOOR - waist[1]), a, b, 0.001)
            move(name, 'x', lambda t: body(t)[0] - waist[0], a, b)

    legs('bent', [[BENT, DEEP], [KNEES, STAND]])
    legs('deep', [[DEEP, SEAT], [LIFT, KNEES]])
    legs('wrap', [[SEAT, LIFT]])
    slip = curve((0, 0), (0.05, 2.2), (0.1, 3.6), (BENT, 5.5))
    planted = lambda t: np.degrees(np.arcsin((body(t)[0] - WAIST[0]) / 1170))          # the hip sways over shoes that stay
    for name, first in (('leg_left', 0), ('leg_right', 0.02)):
        still = lambda t: t < BENT or t >= STAND
        high = lambda t: (FLOOR - body(t)[1]) / (FLOOR - WAIST[1]) if still(t) else 1.0
        move(name, 'stretch', high, tolerance=0.0008)
        move(name, 'x', lambda t: body(t)[0] - WAIST[0] if still(t) else 0.0)
        # The leg turns at the hip, which `stretch` has moved
        turn = lambda t, f=first: slip(max(0, t - f)) if t < BENT else planted(t) if t >= STAND else 0.0
        move(name, 'rotate', turn, tolerance=0.04)
        # Turning lifts the shoe off the floor, or pushes it in: bring it back
        (px, py), sx = IDLE_LAYERS[name]['pivot'], {'left': 700, 'right': 962}[name[4:]]
        move(name, 'y', lambda t, r=turn, px=px, py=py, sx=sx: FLOOR - py - np.sin(np.radians(r(t))) * (sx - px) - np.cos(np.radians(r(t))) * (FLOOR - py))

    # 7. Arms. Seen from the front, + turns the left elbow outwards and the right one inwards. `slide` shortens the upper arm
    def arm(side, turn, slide, bend, others):
        way = np.array(SHOULDER[side], float) - ELBOW[side]
        way /= np.hypot(*way)
        name, stop = UPPER[side], LAP[side]
        value = lambda t: turn(t) - 0
        along = lambda t: (lambda a: (way[0] * np.cos(a) - way[1] * np.sin(a), way[0] * np.sin(a) + way[1] * np.cos(a)))(np.radians(turn(t)))
        move(name, 'rotate', value, RAISE, stop, 0.1)
        move(name, 'x', lambda t: along(t)[0] * slide(t), RAISE, stop)
        move(name, 'y', lambda t: along(t)[1] * slide(t), RAISE, stop)
        for fore, off in others:
            move(fore, 'rotate', lambda t, o=off: bend(t) - turn(t) + o, RAISE, stop, 0.15)

    # The turn that lays the elbow of the key picture under the shoulder, and the breath of a shy, trembling cover
    shake = lambda t: 0.9 * np.sin(2 * np.pi * (t - 0.5) / 0.42) * np.clip((t - 0.45) / 0.15, 0, 1) * np.clip((1.05 - t) / 0.1, 0, 1)
    arm('left', curve((RAISE, -5), (0.15, -7), (0.34, -11), (0.4, -5), (0.5, -8.5), (1.0, -8), (LAP['left'], -5)),
        curve((RAISE, 93), (0.14, 178), (0.4, 184), (1.0, 182), (1.07, 160), (LAP['left'], 93)),
        lambda t: curve((RAISE, 72), (0.15, 4), (0.19, -3), (0.34, -5), (0.41, 5), (0.5, -1), (0.6, 0), (1.0, 0), (1.06, 18), (LAP['left'], 76))(t) + shake(t),
        [('sit_fore_left', 0)])
    eye = lambda t: 2.4 * np.sin(2 * np.pi * (t - 1.2) / 0.25) * np.clip((t - 1.18) / 0.08, 0, 1) * np.clip((1.7 - t) / 0.06, 0, 1)
    arm('right', curve((RAISE, -6), (0.14, 3), (0.34, 9), (0.4, 3), (0.5, 6), (1.0, 5.5), (WIPE, -22), (1.2, -36), (1.68, -36), (WIPED, -22), (LAP['right'], -6)),
        curve((RAISE, 122), (0.14, 186), (0.4, 192), (1.0, 190), (WIPE, 188), (1.2, 186), (1.68, 186), (WIPED, 170), (LAP['right'], 122)),
        lambda t: curve((RAISE, -84), (0.14, -8), (0.18, 2), (0.34, 5), (0.41, -5), (0.5, 1), (0.6, 0), (1.0, 0), (WIPE, 12), (1.2, 0), (1.68, 0), (WIPED, -14), (LAP['right'], -99))(t) - shake(t) + eye(t),
        [('sit_fore_right', 0), ('sit_fore_wipe', 0)])
    for side, sign in (('left', 1), ('right', -1)):
        a = LAP[side]
        rest = curve((a, 58), (a + 0.05, 14), (a + 0.09, -5), (a + 0.17, 1.5), (a + 0.27, 0), (UP, 0))         # how far the forearm is still up
        # The hands stay together on the skirt until she stands, then open
        gather = curve((UP, 0), (2.51, 6), (2.68, 14), (2.78, 12), (OPEN, 3))
        elbow = curve((UP, 0), (2.51, 2), (2.78, 2), (OPEN, 3))
        up = curve((START, 8), (0.068, 30), (RAISE, 72))
        move(f'sit_lap_{side}', 'rotate', lambda t, f=rest, u=up, s=sign: -s * (u(t) if t < a else f(t) if t < UP else gather(t)), START, OPEN, 0.1)
        move(f'fall_lap_upper_{side}', 'rotate', lambda t, f=rest, s=sign: s * (0 if t < a else 0.05 * f(t) if t < UP else elbow(t)), START, OPEN, 0.06)
        tilt = tracks[f'{UPPER[side]}.rotate']
        inner = lambda t, k=tilt: float(np.interp(t, [p[0] for p in k], [p[1] for p in k]))
        # The sleeve goes part of the way with the arm, a little later
        move(f'sit_sleeve_{side}', 'rotate', lambda t, s=sign, f=inner, a=a: 0.75 * f(max(RAISE, t - 0.02)) + (s * 1.5 if t > a else 0), START, OPEN, 0.08)

    # 8. Faces
    for name, lasts in (('round', [[0.0, SAD]]), ('cry', [[SAD, SMILE]]), ('smile', [[SMILE, CALM]])):
        eyes, mouth = extract_face_parts(f'fall_face_{name}.png')
        add(f'fall_{name}_eyes', eyes, 12.0, PIVOT, 'head', lasts)
        add(f'fall_{name}_mouth', mouth, 13.0, PIVOT, 'head', lasts)

    # 9. Idle layers. The hidden idle body still leads the shirt, the arms and the head
    for layer in ('torso', 'arm_left', 'arm_right'):
        windows[layer] = [[0.0, START], [OPEN, END]]
    for layer in ('leg_left', 'leg_right'):
        windows[layer] = [[0.0, BENT], [STAND, END]]
    windows['eyes'] = windows['mouth'] = [[CALM, END]]
    move('torso', 'x', lambda t: torso(t)[0])
    move('torso', 'y', lambda t: torso(t)[1], tolerance=0.6)
    move('torso', 'rotate', lambda t: torso(t)[2], tolerance=0.06)
    move('head', 'rotate', lambda t: torso(t)[3], tolerance=0.08)
    swing = curve((0, 0), (START, -3), (0.1, -3), (2.4, -11), (OPEN, -11), (2.97, 4), (3.07, -1.5), (END, 0))
    # What hangs swings after the body while she rises
    behind = lambda t, by: (body(max(STAND, t - by))[2] - body(t)[2]) * np.clip((END - t) / 0.12, 0, 1) if t >= STAND else 0.0
    move('arm_left', 'rotate', lambda t: swing(t) + 1.1 * behind(t, 0.05), tolerance=0.1)
    move('arm_right', 'rotate', lambda t: -swing(t) + 1.1 * behind(t, 0.05), tolerance=0.1)
    # Long hair hangs: it does not turn with the head and the body. While she sits it is its own picture, straight down her back
    hang = lambda t: -0.85 * (body(t)[2] + body(t)[3])
    trail = curve((0, 0), (0.1, 3), (0.2, -3), (0.3, 0), (LIFT, 0), (KNEES, 1), (2.57, 1), (2.64, 5), (2.72, 1), (2.79, -0.4), (2.92, 1.6), (END, 0))
    windows['hair_back'] = [[0.0, DEEP], [KNEES, END]]
    move('hair_back', 'rotate', trail, tolerance=0.08)
    add('w_low_hair', crowned(drawn('w_low_hair')), IDLE_LAYERS['hair_back']['z'], CROWN, 'head', [[DEEP, KNEES]])
    parts[-1]['flow'] = IDLE_LAYERS['hair_back']['flow']
    settle = curve((DEEP, 4), (SEAT, 7), (0.36, -3), (0.46, 2), (0.58, -0.8), (0.7, 0), (UP, 0), (LIFT, 3), (KNEES, 6))
    move('w_low_hair', 'rotate', lambda t: hang(t) + settle(t), DEEP, KNEES, 0.08)
    # The shadow lies under both shoes, however far apart they are
    wide = curve((0, 1), (0.1, 1.05), (BENT, 1.38), (DEEP, 1.5), (SEAT, 2.1), (LIFT, 2.1), (KNEES, 1.5), (2.51, 1.38), (STAND, 1.36), (2.68, 1.02), (END, 1))
    move('shadow', 'scale', wide, tolerance=0.005)
    move('shadow', 'x', lambda t: 0.5 * (body(t)[0] - WAIST[0]) if body(t)[1] < 1000 else 3.0, tolerance=0.6)

    # The falling and the rising part run faster than they are written above
    ends = [0, T1, UP, END], np.round(np.cumsum([0, T1 / FAST, UP - T1, (END - UP) / FAST]), 3)
    warp = lambda t: round(float(np.interp(t, *ends)), 4)
    for name in windows:
        windows[name] = [[warp(a), warp(b)] for a, b in windows[name]]
    for name in tracks:
        track = [[warp(t), v, way] for t, v, way in tracks[name]]
        tracks[name] = [k for i, k in enumerate(track) if not i or k[0] > track[i - 1][0]]
    down, up, end = (warp(t) for t in (T1, UP, END))

    motion = {
        'format': 'pkp-action/1', 'id': 'fall', 'characterId': 'chunhyang', 'label': '꽈당',
        'description': '발이 미끄러져 두 손으로 입을 가린 채 주저앉고, 눈물을 닦다가 수줍게 웃으며 일어나기',
        'duration': round(end, 3), 'states': {'T1': down, 'T2': round(up - down, 3), 'T1R': round(end - up, 3)}, 'floor': FLOOR,
        'keep': list(IDLE_LAYERS), 'windows': windows, 'parts': parts, 'tracks': tracks,
    }
    (OUT / 'motion.json').write_text(json.dumps(motion, ensure_ascii=False, indent=2) + '\n')
    print(f'Built chunhyang/fall: {len(parts)} parts, {sum(f.stat().st_size for f in images.glob("*.png")) // 1024} KB')
