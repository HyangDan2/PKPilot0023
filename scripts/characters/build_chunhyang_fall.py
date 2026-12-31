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
HANG = 0.36                                                 # how far it falls inwards while she sits, per pixel of its length
SHOULDER = {'left': (655, 520), 'right': (1010, 525)}
# The arms lifted to the face are drawn on a close-up of the seated body: canvas = PIVOT of the torso + turned back (picture / ZOOM + CORNER - AT) / SIZE
ZOOM, CORNER, AT, SIZE, LEAN = 1024 / 520, (340, 270), (628.66, 1097.56), 0.8948, -0.036375

LABELS = {
    'sit_shirt': '셔츠 몸통', 'sit_sleeve_left': '왼쪽 소매', 'sit_sleeve_right': '오른쪽 소매',
    'w_up_sleeve_left': '든 왼쪽 소매', 'w_up_inner_left': '든 왼쪽 소매 속', 'w_up_upper_left': '든 왼쪽 위팔', 'w_up_fore_left': '왼쪽 아래팔, 입 가림',
    'w_up_sleeve_right': '든 오른쪽 소매', 'w_up_inner_right': '든 오른쪽 소매 속', 'w_up_upper_right': '든 오른쪽 위팔', 'w_up_fore_right': '오른쪽 아래팔, 입 가림',
    'sit_fore_wipe': '오른쪽 아래팔, 눈물 닦기',
    'fall_lap_upper_left': '왼쪽 위팔, 무릎', 'sit_lap_left': '왼쪽 아래팔, 무릎', 'fall_lap_upper_right': '오른쪽 위팔, 무릎', 'sit_lap_right': '오른쪽 아래팔, 무릎',
    'fall_skirt': '선 치마', 'w_bent_skirt': '굽힌 치마', 'w_deep_skirt': '깊게 굽힌 치마', 'w_wrap_front': '앉은 치마 앞판', 'w_low_hair': '앉은 뒷머리',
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
    col, alp = skin(key(np.array(Image.open(SRC / item['file']).convert('RGB'), dtype=np.float32), not name.startswith(('w_low', 'w_wrap', 'w_up'))))          # her shoe is where others have the mark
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


# Side seams that stood off the thighs: fixed edge, moving edge, and how far it comes in at each height
FIT = {
    'bent': [(612, 1024, [(1440, 0), (1560, 7), (1733, 5)])],
    'deep': [(610, 1042, [(1730, 0), (1860, 16), (2004, 14)]), (1030, 610, [(1730, 0), (1860, 8), (1960, 0)])],
    'wrap': [(1034, 594, [(1985, 0), (2076, 8), (2116, 16), (2156, 26), (2196, 36), (2236, 40)])],
}


def fitted(img, pose):
    """The skirt lies close to the thighs, as it does when she stands."""
    a = np.array(img).astype(np.float32)
    a[..., :3] *= a[..., 3:] / 255
    for still, edge, rows in FIT[pose]:
        by = nd.gaussian_filter1d(np.interp(yy[:, 0], *zip(*rows)), 10)[:, None]
        at = still + (xx - still) / (1 - by / abs(edge - still))
        a = np.dstack([nd.map_coordinates(a[..., i], [yy, at], order=1) for i in range(4)])
    a[..., :3] *= 255 / np.maximum(a[..., 3:], 1)
    return Image.fromarray(a.clip(0, 255).round().astype(np.uint8), 'RGBA')


def leather(a):
    """0..1: the black leather, without chain, stones and stitches."""
    grey = a[..., :3].mean(axis=2)
    fine = (nd.white_tophat(grey, 11) > 38) | (a[..., 0] - a[..., 1:3].max(axis=2) > 45)
    return (1 - nd.gaussian_filter(nd.binary_dilation(fine, iterations=2).astype(np.float32), 1.2)) * (a[..., 3] / 255)


def tanned(img, worn):
    """The leather of a drawn skirt takes the colours of the one she stands in: same black, same soft grey shine."""
    a, b = (np.array(i).astype(np.float32) for i in (img, worn))
    soft, there = leather(a), leather(b) > 0.95
    here, q = soft > 0.95, np.concatenate([np.linspace(1, 90, 30), np.linspace(91, 99.7, 15)])
    new = a[..., :3].copy()
    for i in range(3):
        p, r = np.percentile(a[..., i][here], q), np.percentile(b[..., i][there], q)
        new[..., i] = np.interp(a[..., i], np.concatenate([[0], np.maximum.accumulate(p + np.arange(len(p)) * 1e-3), [256]]), np.concatenate([[0], r, [max(r[-1], 215)]]))
    a[..., :3] += (new - a[..., :3]) * soft[..., None]
    # Shine next to the chain: no pink either, only the stones stay red
    grey = a[..., :3].mean(axis=2, keepdims=True)
    pink = np.clip((45 - (a[..., 0] - a[..., 1:3].max(axis=2))) / 15, 0, 1)[..., None]
    a[..., :3] += 0.6 * pink * np.clip((grey - 60) / 40, 0, 1) * (grey + np.array([1.5, -2.5, 1.0]) - a[..., :3])
    return Image.fromarray(a.clip(0, 255).round().astype(np.uint8), 'RGBA')


# Thighs drawn much thicker than hers: inner and outer edge at the hem, and how far the outer side with calf and shoe comes in
SLIM = {'w_wrap_leg_left': (880, 650, 32), 'w_deep_leg_right': (800, 1010, 22)}


def slimmed(img, inner, outer, by):
    a = np.array(img).astype(np.float32)
    a[..., :3] *= a[..., 3:] / 255
    way, wide = np.sign(outer - inner), abs(outer - inner)
    out = (xx - inner) * way
    at = inner + way * np.where(out < 0, out, np.where(out < wide - by, out * wide / (wide - by), out + by))
    a = np.dstack([nd.map_coordinates(a[..., i], [yy, at], order=1) for i in range(4)])
    a[..., :3] *= 255 / np.maximum(a[..., 3:], 1)
    return Image.fromarray(a.clip(0, 255).round().astype(np.uint8), 'RGBA')


# Calves drawn too short next to their shoes: knee, direction towards the ankle, from and to where along it, and how much longer
CALF = {
    'w_wrap_leg_left': ((760, 2370), (-0.9, 0.44), 50, 260, 90), 'w_wrap_leg_right': ((945, 2370), (0.9, 0.44), 50, 260, 90),
    'w_deep_leg_left': ((740, 2150), (-0.84, 0.54), 15, 205, 60), 'w_deep_leg_right': ((910, 2150), (0.84, 0.54), 15, 205, 60),
}


def longer(img, knee, way, first, last, by):
    """The calf grows sideways between knee and ankle; thigh and shoe keep their size, the shoe its height."""
    a = np.array(img).astype(np.float32)
    a[..., :3] *= a[..., 3:] / 255
    s = np.linspace(-1500, 1500, 6001)
    e = np.clip((s - first) / (last - first), 0, 1)
    grown = s + abs(way[0]) * by * (0.75 * e + 0.25 * e * e * (3 - 2 * e))       # where a point at s ends up
    here = (xx - knee[0]) * way[0] + (yy - knee[1]) * way[1]
    back = (here - np.interp(here, grown, s)) / abs(way[0])
    a = np.dstack([nd.map_coordinates(a[..., i], [yy, xx - np.sign(way[0]) * back], order=1) for i in range(4)])
    a[..., :3] *= 255 / np.maximum(a[..., 3:], 1)
    return Image.fromarray(a.clip(0, 255).round().astype(np.uint8), 'RGBA')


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


def matched(img, shift=None):
    """The received cloth takes the colours of the idle blouse, measured where both have it, or by `shift`."""
    a, b = (np.array(i).astype(np.float32) for i in (img, idle_layer('torso')))
    if shift is None:
        same = (a[..., 3] > 250) & (b[..., 3] > 250) & (a[..., :3].min(axis=2) > 150) & (b[..., :3].min(axis=2) > 150)
        shift = b[same][:, :3].mean(axis=0) - a[same][:, :3].mean(axis=0)
    a[..., :3] = np.where(a[..., :3].min(axis=2, keepdims=True) > 90, a[..., :3] + shift, a[..., :3])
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


def hanging(img):
    """Her own back hair while she sits: as it is down to the shoulder, so it stays on the head, and from there on falling straight
    down behind her instead of out to the side."""
    a = np.array(img).astype(np.float32)
    a[..., :3] *= a[..., 3:] / 255
    fall = HANG * np.clip(yy - 300, 0, None) ** 2 / (np.clip(yy - 300, 0, None) + 260)
    a = np.dstack([nd.map_coordinates(a[..., i], [yy, xx - fall], order=1) for i in range(4)])
    a[..., :3] *= 255 / np.maximum(a[..., 3:], 1)
    return Image.fromarray(a.clip(0, 255).round().astype(np.uint8), 'RGBA')


def close_up(point):
    """From the close-up of the lifted arms into the canvas."""
    x, y = ((point[i] / ZOOM + CORNER[i] - AT[i]) / SIZE for i in (0, 1))
    px, py = IDLE_LAYERS['torso']['pivot']
    return np.array([px + np.cos(LEAN) * x + np.sin(LEAN) * y, py - np.sin(LEAN) * x + np.cos(LEAN) * y])


def lifted(name, keep=None):
    """A part of the lifted arms, in the canvas. Skin takes the tone of the idle arm."""
    pre = np.array(drawn(name, None if keep is None else keep[:1536, :1024])).astype(np.float32)
    if 'sleeve' not in name:
        bare = lambda a: (a[..., 3] > 250) & (a[..., :3].min(axis=2) > 170) & (a[..., 0] - a[..., 2] > 12)
        idle = np.array(idle_layer('arm_left')).astype(np.float32)
        # Only the skin moves: lines and bracelet keep their colour
        soft = np.clip((pre[..., :3].min(axis=2) - 110) / 60, 0, 1)[..., None] * np.clip((pre[..., 0] - pre[..., 2] - 4) / 10, 0, 1)[..., None]
        pre[..., :3] += soft * (np.median(idle[bare(idle)][:, :3], axis=0) - np.median(pre[bare(pre)][:, :3], axis=0))
        # Its outline is thinner than elsewhere on her: one pixel more
        line = nd.minimum_filter(np.where(pre[..., 3] > 140, pre[..., :3].mean(axis=2), 255), 3)
        dark = np.clip((150 - line) / 70, 0, 1)[..., None] * (pre[..., :3].mean(axis=2) > 90)[..., None]
        if name == 'w_up_fore_right':          # but not on the bracelet
            dark[300:490, 545:690] = 0
        pre[..., :3] += 0.75 * dark * (np.array([74, 50, 50]) - pre[..., :3])
    pre[..., :3] = pre[..., :3].clip(0, 255) * pre[..., 3:] / 255
    px, py = IDLE_LAYERS['torso']['pivot']
    k, c, d = ZOOM * SIZE, np.cos(LEAN), np.sin(LEAN)
    way = (k * c, -k * d, ZOOM * (AT[0] - CORNER[0]) - k * (c * px - d * py), k * d, k * c, ZOOM * (AT[1] - CORNER[1]) - k * (d * px + c * py))
    # Twice as fine as the canvas: soften first, so that lines do not break
    pre = nd.gaussian_filter(pre, (0.55, 0.55, 0))
    out = np.dstack([np.array(Image.fromarray(pre[..., i]).transform((W, H), Image.AFFINE, way, Image.BICUBIC)) for i in range(4)])
    out[..., :3] *= 255 / np.maximum(out[..., 3:], 1)
    return Image.fromarray(out.clip(0, 255).round().astype(np.uint8), 'RGBA')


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
        add(f'sit_sleeve_{side}', matched(drawn(f'sit_sleeve_{side}', fade[side])), 8.6 if side == 'left' else 7.7, SHOULDER[side], 'torso', [[START, RAISE], [LAP[side], OPEN]])

    # 2. Lifted arms. Of the sleeve, the inside and the lower rim of the cuff lie behind the arm, the rest before it
    MOUTH = {'left': ((152, 621), (87, 69)), 'right': ((813.5, 550), (50.5, 54))}
    BEND = {'left': close_up((240, 835)), 'right': close_up((805, 775))}          # the elbows
    # Below the crease of the elbow forearm and upper arm are one: no line between them
    MELT = {'left': [(160, 812), (190, 806), (200, 845), (222, 884), (205, 900), (160, 880)], 'right': [(852, 752), (885, 740), (890, 800), (852, 812)]}
    for side, z in (('left', 8.3), ('right', 8.1)):
        up = [[RAISE, LAP[side]]]
        (cx, cy), (rx, ry) = MOUTH[side]
        inside = np.clip((1 - np.hypot((xx - cx) / rx, (yy - cy) / ry)) * rx / 1.5 + 0.5, 0, 1)
        back = np.maximum(inside, np.clip((yy - cy) / 1.5 + 0.5, 0, 1))
        add(f'w_up_sleeve_{side}', lifted(f'w_up_sleeve_{side}', (1 - back) * (1 if side == 'left' else np.clip((xx - 728) / 16, 0, 1))), z + 0.2, SHOULDER[side], 'torso', up)
        add(f'w_up_inner_{side}', lifted(f'w_up_sleeve_{side}', back), z, SHOULDER[side], f'w_up_sleeve_{side}', up)
        add(f'w_up_upper_{side}', lifted(f'w_up_upper_{side}', np.clip((yy - {'left': 505, 'right': 476 + 0.6 * np.clip(xx - 805, 0, None)}[side]) / 4, 0, 1)), z + 0.1, SHOULDER[side], 'torso', up)
        add(f'w_up_fore_{side}', lifted(f'w_up_fore_{side}', 1 - region(MELT[side], 2.5)), 28.0, BEND[side].tolist(), f'w_up_upper_{side}',
            up if side == 'left' else [[RAISE, WIPE], [WIPED, LAP[side]]])

    # 3. The forearm that wipes the eye, elbow on elbow
    def no_shirt(but):
        return lambda col: 1 - nd.gaussian_filter(((col.min(axis=2) > 120) & (col[..., 0] - col[..., 2] < 16) & (but < 0.5)).astype(np.float32), 0.6)

    add('sit_fore_wipe', drawn('sit_fore_wipe', no_shirt(region([(895, 1540), (985, 1540), (985, 1660), (895, 1660)], 0)),
        tuple(int(round(BEND['right'][i] - (1044, 1806)[i])) for i in (0, 1))), 28.0, BEND['right'].tolist(), 'w_up_upper_right', [[WIPE, WIPED]])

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
        'w_bent_skirt': (tanned(fitted(w_skirt('bent', band), 'bent'), standing), w_waist('bent'), [[BENT, DEEP], [KNEES, STAND]]),
        'w_deep_skirt': (tanned(fitted(w_skirt('deep', band), 'deep'), standing), w_waist('deep'), [[DEEP, SEAT], [LIFT, KNEES]]),
        'w_wrap_front': (tanned(fitted(w_skirt('wrap', band), 'wrap'), standing), w_waist('wrap'), [[SEAT, LIFT]]),
    }
    for name, (image, pivot, when) in skirts.items():
        add(name, image, 8.0, pivot, None, when)
        move(name, 'x', lambda t, p=pivot: body(t)[0] - p[0], when[0][0], when[-1][1])
        if name == 'fall_skirt':
            move(name, 'y', lambda t, p=pivot: body(t)[1] - p[1], when[0][0], when[-1][1], 0.6)
        else:          # tight over the thighs: it changes height together with its legs, so they stay fitted
            move(name, 'stretch', lambda t, p=pivot: (FLOOR - body(t)[1]) / (FLOOR - p[1]), when[0][0], when[-1][1], 0.001)

    # The skirt follows the body late and swings out
    late = lambda t: body(max(0.0, t - 0.03))[2]
    move('fall_skirt', 'rotate', lambda t: (0.7 if t < BENT else 0.3) * late(t), START, OPEN, 0.06)
    move('w_wrap_front', 'rotate', curve((SEAT, 0), (0.34, 0), (0.4, -1), (0.5, 0.8), (0.62, -0.3), (0.76, 0), (UP, 0)), SEAT, LIFT, 0.05)

    # 6. Legs: the shoes stay on the floor, `stretch` brings the hip to the skirt
    def legs(pose, when):
        waist = w_waist(pose)
        for name, depth in ((f'w_{pose}_leg_right', 3), (f'w_{pose}_leg_left', 4)):
            leg = w_part(name)
            if name in SLIM:
                leg = slimmed(leg, *SLIM[name])
            if name in CALF:
                leg = longer(leg, *CALF[name])
            if pose == 'wrap':          # the tight skirt presses the thigh in: nothing of it shows beside the cloth
                cloth = np.array(skirts['w_wrap_front'][0])[..., 3] > 128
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

    # 7. Arms. The lifted ones are drawn as they cover the mouth. `turn` swings the upper arm out at the shoulder, `reach` brings the elbow where it belongs
    def arm(side, turn, reach, bend, fores):
        s, e, stop = np.array(SHOULDER[side], float), BEND[side], LAP[side]

        def shift(t):
            a, (dx, dy) = np.radians(turn(t)), e - s
            return reach(t) * (WIPING - s - (dx * np.cos(a) - dy * np.sin(a), dx * np.sin(a) + dy * np.cos(a)))
        name = f'w_up_upper_{side}'
        move(name, 'rotate', turn, RAISE, stop, 0.1)
        move(name, 'x', lambda t: shift(t)[0], RAISE, stop)
        move(name, 'y', lambda t: shift(t)[1], RAISE, stop)
        move(f'w_up_sleeve_{side}', 'rotate', turn, RAISE, stop, 0.08)
        for i, axis in enumerate('xy'):
            move(f'w_up_sleeve_{side}', axis, lambda t, i=i: 0.6 * shift(t)[i], RAISE, stop)
        for fore in fores:
            move(fore, 'rotate', lambda t: bend(t) - turn(t), RAISE, stop, 0.15)

    # The breath of a shy, trembling cover, and the rub at the eye
    shake = lambda t: 0.9 * np.sin(2 * np.pi * (t - 0.5) / 0.42) * np.clip((t - 0.45) / 0.15, 0, 1) * np.clip((1.05 - t) / 0.1, 0, 1)
    WIPING = np.array([1122.0, 640.0])          # the elbow while the hand is at the eye
    eye = lambda t: 2.4 * np.sin(2 * np.pi * (t - 1.2) / 0.25) * np.clip((t - 1.18) / 0.08, 0, 1) * np.clip((1.7 - t) / 0.06, 0, 1)
    arm('left', curve((RAISE, 4), (0.15, 0), (0.34, -2), (0.4, 1.5), (0.5, 0), (1.0, 0), (LAP['left'], 4)), lambda t: 0.0,
        lambda t: curve((RAISE, 72), (0.15, 4), (0.19, -3), (0.34, -3), (0.41, 3), (0.5, -1), (0.6, 0), (1.0, 0), (1.06, 18), (LAP['left'], 76))(t) + shake(t),
        ['w_up_fore_left'])
    arm('right', curve((RAISE, -4), (0.14, 0), (0.34, 2), (0.4, -1.5), (0.5, 0), (1.0, 0), (WIPE, -26), (1.2, -41), (1.68, -41), (WIPED, -26), (LAP['right'], -4)),
        curve((RAISE, 0), (1.0, 0), (WIPE, 0.6), (1.2, 1), (1.68, 1), (WIPED, 0.6), (LAP['right'], 0)),
        lambda t: curve((RAISE, -72), (0.14, -8), (0.18, 2), (0.34, 3), (0.41, -3), (0.5, 1), (0.6, 0), (1.0, 0), (WIPE, 12), (1.2, 0), (1.68, 0), (WIPED, -14), (LAP['right'], -76))(t) - shake(t) + eye(t),
        ['w_up_fore_right', 'sit_fore_wipe'])
    for side, sign in (('left', 1), ('right', -1)):
        a = LAP[side]
        rest = curve((a, 58), (a + 0.05, 14), (a + 0.09, -5), (a + 0.17, 1.5), (a + 0.27, 0), (UP, 0))         # how far the forearm is still up
        # The hands stay together on the skirt until she stands, then open
        gather = curve((UP, 0), (2.51, 6), (2.68, 14), (2.78, 12), (OPEN, 3))
        elbow = curve((UP, 0), (2.51, 2), (2.78, 2), (OPEN, 3))
        up = curve((START, 8), (0.068, 30), (RAISE, 72))
        move(f'sit_lap_{side}', 'rotate', lambda t, f=rest, u=up, s=sign: -s * (u(t) if t < a else f(t) if t < UP else gather(t)), START, OPEN, 0.1)
        move(f'fall_lap_upper_{side}', 'rotate', lambda t, f=rest, s=sign: s * (0 if t < a else 0.05 * f(t) if t < UP else elbow(t)), START, OPEN, 0.06)
        move(f'sit_sleeve_{side}', 'rotate', lambda t, s=sign, a=a: s * 1.5 if t > a else 0, START, OPEN, 0.08)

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
    # Long hair is one picture throughout. While she sits the same hair falls straight down her back, held by the head at the crown
    trail = curve((0, 0), (0.1, 3), (0.2, -3), (0.3, 0), (LIFT, 0), (KNEES, 1), (2.57, 1), (2.64, 5), (2.72, 1), (2.79, -0.4), (2.92, 1.6), (END, 0))
    windows['hair_back'] = [[0.0, DEEP], [KNEES, END]]
    move('hair_back', 'rotate', trail, tolerance=0.08)
    add('w_low_hair', hanging(idle_layer('hair_back')), IDLE_LAYERS['hair_back']['z'], CROWN, 'head', [[DEEP, KNEES]])
    parts[-1]['flow'] = IDLE_LAYERS['hair_back']['flow']
    settle = curve((DEEP, -1), (SEAT, 2), (0.36, -1.5), (0.46, 1), (0.58, -0.4), (0.7, 0), (UP, 0), (LIFT, 1), (KNEES, 1))
    move('w_low_hair', 'rotate', settle, DEEP, KNEES, 0.08)
    # The shadow lies under both shoes, however far apart they are
    wide = curve((0, 1), (0.1, 1.05), (BENT, 1.38), (DEEP, 1.72), (SEAT, 2.45), (LIFT, 2.45), (KNEES, 1.65), (2.51, 1.38), (STAND, 1.36), (2.68, 1.02), (END, 1))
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
