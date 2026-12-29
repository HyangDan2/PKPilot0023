#!/usr/bin/env python3
"""Build assets/characters/hyangdani/fall: startled, sit down at once, tearful, wipe, smile, bow and get up.

usage: build_hyangdani_fall.py      (run build_hyangdani.py and build_hyangdani_greet.py first)
The whole body goes down and up here, so the parts carry windows (seconds from the start) instead of cuts.
torso.y is the drop. Drawn legs stand on the floor and stretch a little. One skirt goes all the way by changing its shape.
The poses that matter are held, and the moves between them are quick with one middle drawing of the legs (PO 2026-12-27).
The other gemini-fall parts (up_*, down_low_3, down_low_4, down_arm_*, sit_arm_floor, face_shut, face_calm) were left out by the PO on
2026-12-27, who found faces and clothes changing too often. They stay in stock.
"""
import json

import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.interpolate import RBFInterpolator
from scipy.ndimage import gaussian_filter1d, label, map_coordinates, zoom
from scipy.optimize import fsolve

from build_hyangdani import H, OUT as IDLE, PAD, ROOT, SRC, W, fabric, key, picture, region, skin
from build_hyangdani_greet import IDLE_LAYERS, idle, masked, smile

OUT = ROOT / 'assets/characters/hyangdani/fall'
ART = {layer: item for item in json.loads((SRC / 'art.json').read_text())['art']
       if 'gemini-fall/' in item['file'] and item['use'] == 'part' for layer in item['layers']}
T1, T2 = 0.21, 2.4      # PO 2026-12-27; T2 proposed and approved with the skeleton
START = 0.1      # the startled hold before she drops
BOW, HELD = 0.12, 0.1      # at the end of T2: bow, and hold it
MOVE = 0.07      # getting up: move, hold, move
STAND, OPEN = 0.15, 0.25      # stand with the hands gathered, then let them go
RISE = 3 * MOVE
UP, STOOD, END = T1 + T2, T1 + T2 + RISE, round(T1 + T2 + RISE + STAND + OPEN, 3)
CALM = STOOD + 0.29      # back to the face of the idle loop
SEAT, FLOOR, BELT = 745, 2400, 1100

# Elbow and palm, on the canvas of the standing figure.
BONE = {'idle_l': ((608, 995), (482, 1268)), 'idle_r': ((1060, 1072), (1150, 872)),
        'lap_l': ((615, 1030), (930, 1270)), 'lap_r': ((1045, 1010), (1030, 1260)),
        'wipe': ((1190, 800), (950, 515)),}

LABELS = {'fall_body': '허리', 'fall_legs_2': '굽힌 다리', 'fall_leg_back': '접은 뒷다리', 'fall_leg_front': '접은 앞다리',
          'fall_skirt': '치마', 'fall_skirt_seated': '앉은 치마', 'fall_upper_left': '왼팔 위', 'fall_upper_right': '오른팔 위',
          'fall_idle_left': '왼팔 아래', 'fall_idle_right': '오른팔 아래', 'fall_lap_left': '무릎 위 왼손', 'fall_lap_right': '무릎 위 오른손',
          'fall_arm_wipe': '닦는 손', 'fall_upper_wipe': '든 팔 위', 'fall_round_eyes': '놀란 눈', 'fall_round_mouth': '놀란 입',
          'fall_cry_eyes': '우는 눈', 'fall_cry_mouth': '우는 입', 'fall_smile_eyes': '웃는 눈', 'fall_smile_mouth': '웃는 입',
          'fall_sleeve_right': '오른소매', 'fall_sleeve_tucked': '오른소매 뒤', 'fall_sleeve_rising': '드는 소매', 'fall_sleeve_rising_tucked': '드는 소매 뒤'}

CRY = T1 + 0.29
RAISE, LOWER = (T1 + 0.69, T1 + 0.95), (T1 + 1.64, T1 + 1.9)      # the wiping hand
SMILE = T1 + 1.79

parts, windows, tracks = [], {}, {}


# ---------- the motion of the body ----------
def smooth(u):
    u = np.clip(u, 0, 1)
    return u * u * (3 - 2 * u)


# Getting up: drop of the body, degrees of the bow, turn of the head against it. Bowed, middle pose, its end, standing.
GET_UP = np.array([(SEAT + 8, 15, 2), (235, 16, -3), (219, 14, -4), (-12, 0, 3)])


def rising(column, t):
    a, b, c, d = GET_UP[:, column]
    x = (np.asarray(t, float) - UP) / MOVE
    return np.where(x < 1, a + (b - a) * smooth(x), np.where(x < 2, b + (c - b) * (x - 1), c + (d - c) * (1 - (1 - np.clip(x - 2, 0, 1)) ** 2)))


def lean(t):
    """The bow, in degrees. She looks a little to the right of the picture, so forward is to the right and down."""
    return float(rising(1, t) if t >= UP else GET_UP[0, 1] * smooth((t - UP + HELD + BOW) / BOW))


def swing(t, late=0.0):
    """Getting up sways a little from side to side, from 1 (right) to -1 (left). late: how much later a part follows.
    The hips lead, then the upper body, the skirt, the head and the hands (PO 2026-12-27)."""
    x = t - late - UP
    beats = [(0, 0), (MOVE, 0.8), (2 * MOVE, 1), (RISE + 0.03, -0.9), (RISE + 0.15, 0.4), (RISE + 0.28, 0)]
    for (a, v), (b, w) in zip(beats, beats[1:]):
        if a <= x < b:
            return float(v + (w - v) * smooth((x - a) / (b - a)))
    return 0.0


def drop(t):
    t = np.asarray(t, float)
    late = np.clip(t - T1, 0, None)
    settle = 18 * np.exp(-9 * late) * np.sin(2 * np.pi * late / 0.3)
    sob = 6 * np.sin(2 * np.pi * (t - CRY) / 0.36) * smooth((t - CRY) / 0.1) * smooth((RAISE[0] + 0.1 - t) / 0.15)
    sink = 8 * smooth((t - UP + HELD + BOW) / BOW) + 4 * np.sin(np.pi * np.clip((t - UP + HELD) / HELD, 0, 1))
    half = (T1 - START) / 2
    startled = -12 * (1 - (1 - np.clip(t / 0.035, 0, 1)) ** 2)
    fall = np.where(t < START + half, -12 + 312 * np.clip((t - START) / half, 0, 1) ** 1.6, 300 + (SEAT - 300) * (t - START - half) / half)
    rest = -12 + 17 * smooth((t - STOOD) / 0.1) - 5 * smooth((t - STOOD - STAND) / OPEN)
    return np.select([t < START, t < T1, t < UP, t < STOOD], [startled, fall, SEAT + settle + sob + sink, rising(0, t)], rest)


def seated(t):
    """How far the skirt is in its seated shape. It spreads once more just after the landing."""
    late = max(0.0, t - T1)
    puff = 0.13 * np.exp(-8 * late) * np.sin(2 * np.pi * late / 0.32) if t < UP else 0
    if START < t < T1:
        puff = 0.12 * np.sin(np.pi * (t - START) / (T1 - START))
    if UP < t < STOOD:
        puff = 0.1 * abs(np.sin(np.pi * (t - UP) / MOVE)) * (not MOVE < t - UP < 2 * MOVE)
    if t > STOOD:
        puff = 0.12 * np.exp(-9 * (t - STOOD)) * np.sin(np.pi * np.clip((t - STOOD) / 0.25, 0, 1))
    return float(np.clip(drop(max(UP, t - 0.02) if t > UP else t) / SEAT, 0, 1) + puff)


def when(level, start, stop):
    """The moment the drop passes a level."""
    t = np.linspace(start, stop, 4001)
    return round(float(t[np.abs(drop(t) - level).argmin()]), 3)


def shift(t):
    """The tilted and kneeling pictures stand 28 px to the side."""
    return np.interp(drop(t), [0, 170, 515, SEAT], [0, 28, 28, 0])


def keys(value, start=0.0, stop=END, tolerance=0.3):
    """Straight keys along a curve, as few as keep to it."""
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


# ---------- pictures ----------
def add(name, image, z, pivot, parent, when_shown, move=(0, 0)):
    """move brings a picture that was drawn lower back to the canvas of the standing figure."""
    alpha = np.array(image)[..., 3] > 5
    ys, xs = np.where(alpha)
    x0, y0, x1, y1 = max(0, xs.min() - PAD), max(0, ys.min() - PAD), min(W, xs.max() + PAD), min(H, ys.max() + PAD)
    image.crop((x0, y0, x1, y1)).save(OUT / 'images' / f'{name}.png', optimize=True)
    parts.append({'name': name, 'label': LABELS[name], 'src': f'images/{name}.png', 'rect': [int(x0 + move[0]), int(y0 + move[1]), int(x1 - x0), int(y1 - y0)],
                  'z': z, 'pivot': list(pivot), **({'parent': parent} if parent else {}), 'breath': 0})
    windows[name] = [[round(a, 4), round(b, 4)] for a, b in when_shown]


def palm(part, elbow, wrist):
    """The middle of the hand: everything drawn farther from the elbow than the wrist."""
    item = next(p for p in parts if p['name'] == part)
    y, x = np.where(np.array(Image.open(OUT / item['src']))[..., 3] > 127)
    x, y = x + item['rect'][0], y + item['rect'][1]
    (x0, y0), (x1, y1) = elbow, wrist
    hand = (x - x0) * (x1 - x0) + (y - y0) * (y1 - y0) > 1.04 * ((x1 - x0) ** 2 + (y1 - y0) ** 2)
    return round(float(x[hand].mean()), 1), round(float(y[hand].mean()), 1)


def skeleton():
    """The joints of every arm and leg of this action, for the skeleton view. The head keeps the ones of the idle loop."""
    hip, neck, chest = 1290, (800, 610), (830, 800)
    bones = {'fall_body': [(neck, chest, (835, hip)), ((657, 665), chest, (985, 700))],
             'fall_legs_2': [((820, hip + 170), (1006, 1825), (728, 2184)), ((1000, hip + 170), (1107, 1825), (875, 2198))],
             'fall_leg_back': [((930, hip + SEAT - 170), (1290, 2290), (865, 2248))], 'fall_leg_front': [((745, hip + SEAT - 110), (1077, 2345), (619, 2289))],
             'fall_upper_left': [((657, 665), BONE['lap_l'][0])], 'fall_upper_right': [((985, 700), BONE['lap_r'][0])],
             'fall_upper_wipe': [((985, 700), BONE['wipe'][0])]}
    for name, part in (('idle_l', 'fall_idle_left'), ('idle_r', 'fall_idle_right'), ('lap_l', 'fall_lap_left'), ('lap_r', 'fall_lap_right'), ('wipe', 'fall_arm_wipe')):
        bones[part] = [(*BONE[name], palm(part, *BONE[name]))]
    points = {f'{layer}_{i}_{j}': list(point) for layer, paths in bones.items() for i, path in enumerate(paths) for j, point in enumerate(path)}
    return {'joints': points, 'bones': [{'layer': layer, 'path': [f'{layer}_{i}_{j}' for j in range(len(path))]}
                                        for layer, paths in bones.items() for i, path in enumerate(paths)]}


def rgba(colour, alpha):
    return Image.fromarray(np.dstack([colour, alpha * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA')


def cloth(name):
    colour, alpha = key(picture(ART[name]))
    return rgba(*skin((fabric(colour), alpha)))


def flesh(name):
    return rgba(*skin(key(picture(ART[name]))))


def warmer(image, shift=(1, -2, 5)):
    """The whole arm came a little more yellow than the upper arm it joins."""
    rgba = np.array(image).astype(int)
    rgba[..., :3] = (rgba[..., :3] + shift).clip(0, 255)
    return Image.fromarray(rgba.astype(np.uint8), 'RGBA')


# The seated calves were drawn longer than the standing ones: knee, ankle, wanted length, the box around
# the shoe, and how much of the calf next to the knee keeps its place.
CALF = {'sit_leg_front': ((1050, 2330), (535, 2285), 430, (290, 2180, 540, 2400), 0),
        'sit_leg_back': ((1275, 2270), (640, 2255), 405, (370, 2110, 660, 2320), 0.36)}
SHOE = 0.9
table = lambda text: np.array([line.split() for line in text.replace('\n', '|').split('|')], float)

# The same points on the standing and on the seated skirt: belt, chains, folds, lace and hem.
SKIRT = """739 1073 741 1072|850 1112 849 1107|897 1128 899 1130|955 1126 955 1125|1019 1076 1023 1075|929 1100 928 1100|931 1146 931 1151
932 1202 933 1204|899 1174 898 1177|959 1174 959 1171|829 1222 828 1220|1022 1216 1032 1213|611 1216 613 1204|561 1270 548 1252
508 1334 502 1300|539 1374 516 1334|607 1372 597 1360|593 1334 585 1322|695 1370 692 1365|722 1358 720 1351|691 1316 689 1308
755 1302 749 1300|816 1280 816 1279|792 1240 791 1240|836 1200 836 1202|523 1404 500 1356|579 1446 552 1403|629 1474 591 1424
597 1448 591 1412|695 1484 686 1452|765 1490 790 1423|744 1462 772 1403|781 1302 778 1300|511 1440 478 1385|559 1482 527 1423
639 1514 588 1462|667 1522 652 1476|759 1534 699 1485|787 1526 812 1453|839 1526 846 1423|799 1458 844 1374|859 1480 903 1341
919 1492 1016 1378|887 1526 926 1390|915 1544 1021 1396|971 1532 1066 1414|979 1498 1093 1342|1071 1472 1213 1317|1027 1532 1098 1392
1097 1518 1202 1342|1099 1484 1229 1331|1143 1452 1242 1335|1151 1492 1251 1362|1199 1450 1283 1347|1187 1414 1261 1319|901 1348 935 1297
1099 1192 1116 1184|1198 1334 1231 1258|1169 1370 1229 1290|1113 1340 1159 1279|1139 1304 1165 1251|1099 1290 1107 1259|1047 1276 1057 1254
1037 1260 1051 1242|1057 1228 1066 1220|1025 1196 1031 1197|993 1102 998 1100"""
SKIRT = table(SKIRT)
# With the thinner legs the right end of the seated skirt hung in the air. It is let down onto the thigh.
# The middle of the hem comes down too, over the place where the thighs cross (PO 2026-12-27).
HANG = table("""1283 1347 1262 1404|1251 1362 1228 1412|1242 1335 1220 1382|1261 1319 1240 1366|1231 1258 1214 1290|1202 1342 1180 1384|1229 1331 1207 1374
1229 1290 1209 1324|1213 1317 1191 1354|1165 1251 1153 1270|1159 1279 1146 1302|1098 1392 1098 1494|1107 1259 1101 1276
1057 1254 1057 1266|1116 1184 1116 1184|1093 1342 1091 1412|1066 1414 1068 1506|1016 1378 1016 1450|1021 1396 1022 1480|935 1297 935 1310|1066 1220 1066 1222
926 1390 930 1424|903 1341 905 1362|846 1423 846 1432|844 1374 844 1380|812 1453 812 1453|1051 1242 1051 1250|959 1171 959 1171""")
# Its right end lies over the thigh and past it, so the thigh only comes out from under the hem (PO 2026-12-27).
_over = np.interp(HANG[:, 2], [1100, 1150, 1185, 1225], [0, 0.35, 0.8, 1]) * np.interp(HANG[:, 3], [1240, 1350], [0, 1])
HANG[:, 2:] += _over[:, None] * (52, 20)
# As in the key picture: the hem lies flat across the left thigh, and the middle tip hangs between the thighs, not over the left one.
for (_x, _y), (_dx, _dy), (_w, _h) in (((895, 1375), (0, 38), (85, 75)), ((1050, 1490), (36, -26), (55, 75))):
    HANG[:, 2:] += np.exp(-((HANG[:, 2] - _x) / _w) ** 2 - ((HANG[:, 3] - _y) / _h) ** 2)[:, None] * (_dx, _dy)


def bend(old, new, step=16):
    """Where each pixel of the bent picture comes from. The corners stay."""
    corners = np.array([(0, 0), (W, 0), (0, H), (W, H)], float)
    y, x = np.mgrid[0:H + step:step, 0:W + step:step]
    field = RBFInterpolator(np.vstack([new, corners]), np.vstack([old - new, corners * 0]), kernel='linear')(np.stack([x.ravel(), y.ravel()], 1).astype(float))
    return (nd.zoom(field[:, i].reshape(x.shape), step, order=1, grid_mode=True, mode='nearest')[step // 2:H + step // 2, step // 2:W + step // 2] for i in (0, 1))


def bent(image, old, new):
    dx, dy = bend(old, new)
    y, x = np.mgrid[:H, :W]
    rgba = np.array(image).astype(float)
    rgba[..., :3] *= rgba[..., 3:] / 255
    out = np.stack([nd.map_coordinates(rgba[..., c], [y + dy, x + dx], order=1) for c in range(4)], -1)
    out[..., :3] *= 255 / np.maximum(out[..., 3:], 1)
    return Image.fromarray(out.clip(0, 255).round().astype(np.uint8))


# The seated landmarks move along.
SKIRT[:, 2:] += RBFInterpolator(np.vstack([HANG[:, :2], [(400, 1500), (400, 1000), (850, 1050)]]), np.vstack([HANG[:, 2:] - HANG[:, :2], np.zeros((3, 2))]), kernel='linear')(SKIRT[:, 2:])
PINS = np.array([(760, 975), (870, 985), (1000, 975), (760, 1030), (1005, 1030), (880, 1050)], float)


def reshape(picture_rect, points, towards):
    """The grid that carries one drawn shape to the other."""
    x, y, w, h = picture_rect
    grid = np.array([(x + w * i / 23, y + h * j / 23) for j in range(24) for i in range(24)])
    a, b = np.vstack([points, PINS]), np.vstack([towards, PINS])
    moved = RBFInterpolator(a, b - a, kernel='thin_plate_spline', smoothing=20)(grid)
    # The body above the belt stays as it is.
    moved *= smooth((grid[:, 1:] - 1045) / 60)
    j = (grid + moved).reshape(24, 24, 2)
    du, dv = np.gradient(j, axis=1), np.gradient(j, axis=0)
    print('skirt grid, smallest cell against its own size:', round(float((du[..., 0] * dv[..., 1] - du[..., 1] * dv[..., 0]).min() / (w * h / 529)), 2))
    return {'columns': 24, 'rows': 24, 'points': [round(float(v), 1) for v in moved.ravel()]}


# One thickness for every leg (PO 2026-12-27), read off the standing legs: 118 above the knee, 175 at the hem, calf 122.
# WIDTH: outline point on one side, on the other side, wanted width, how much of the change the first side takes.
# PLACE: other outline points and where they go. Shoes stay.
# Where a thigh rests on a calf both share one line, so that line stays and only the outer sides move.
WIDTH = {
    'sit_leg_front': """865 2003 726 2182 178 .8|910 2036 770 2217 174 .85|951 2074 821 2242 163 1|989 2115 882 2254 143 1|1027 2157 934 2277 132 1
951 2414 970 2302 114 1|870 2402 895 2262 126 1|791 2386 815 2246 126 1|712 2365 732 2250 110 1|633 2343 648 2260 85 0|553 2328 566 2256 74 0""",
    'sit_leg_back': """966 1840 824 2039 184 .8|1033 1894 891 2093 180 .8|1097 1953 964 2139 172 1|1158 2015 1039 2182 158 1|1219 2078 1123 2211 138 1
1175 2360 1185 2239 121 1|1075 2350 1087 2212 126 1|975 2335 985 2222 113 1|876 2320 884 2230 90 0|777 2303 783 2229 74 0|677 2291 683 2227 64 0"""}
PLACE = {
    'sit_leg_front': """1063 2201 1048 2212|1130 2290 1106 2298|1138 2335 1114 2338|1100 2405 1082 2402|1030 2430 1022 2430
300 2300 300 2300|400 2210 400 2210|400 2350 400 2350|480 2230 480 2230""",
    'sit_leg_back': """1278 2142 1260 2157|1355 2234 1328 2246|1366 2279 1338 2286|1336 2343 1316 2342|1272 2366 1262 2364
390 2300 390 2300|530 2130 530 2130|620 2150 620 2150|600 2220 600 2220"""}


def slim(name, image):
    """Gives drawn legs the wanted width across the bone. The outline moves, and what lies between follows."""
    if name not in WIDTH:
        return image
    pairs, others = table(WIDTH[name]), table(PLACE[name])
    a, b, width, share = pairs[:, :2], pairs[:, 2:4], pairs[:, 4:5], pairs[:, 5:]
    across = np.hypot(*(b - a).T)[:, None]
    less = (b - a) * (1 - width / across)
    old, new = np.vstack([a, b, others[:, :2]]), np.vstack([a + less * share, b - less * (1 - share), others[:, 2:]])
    knee, ankle, length, (x0, y0, x1, y1), still = CALF[name]
    knee, ankle = np.array(knee, float), np.array(ankle, float)
    was = np.hypot(*(ankle - knee))
    along = (ankle - knee) / was
    shoe = np.array([(x, y) for x in np.arange(x0, x1 + 1, 25) for y in np.arange(y0, y1 + 1, 22)], float)
    inside = (old[:, 0] > x0) & (old[:, 0] < x1) & (old[:, 1] > y0)
    old, new = old[~inside], new[~inside]
    share = np.clip(((old - knee) @ along / was - still) / (1 - still), 0, 1)
    aside = np.abs((old - knee) @ np.array([-along[1], along[0]]))
    new = new - (was - length) * (share * (1 - smooth((aside - 60) / 70)))[:, None] * along
    landed = ankle - (was - length) * along
    return bent(image, np.vstack([old, shoe]), np.vstack([new, landed + (shoe - ankle) * SHOE]))


def shade(image, now, wanted, where):
    """Gives skin of one shade another one."""
    a = np.array(image).astype(float)
    is_skin = np.clip((a[..., 0] - a[..., 2] - 8) / 12, 0, 1)
    gain = np.array(wanted, float) / np.array(now, float) - 1
    a[..., :3] *= 1 + gain * (where * is_skin)[..., None]
    return Image.fromarray(a.clip(0, 255).round().astype(np.uint8))


def legs(image, hem, left, right, knee, longer):
    """Only the legs of a drawn lower body. The thighs, between their left and right outline, are made longer
    towards the hip, so they reach up behind the skirt."""
    image = np.array(image)
    y, x = np.mgrid[:H, :W].astype(float)
    side = lambda line, rows: line[0][0] + (rows - line[0][1]) * (line[1][0] - line[0][0]) / (line[1][1] - line[0][1])
    sy = np.where(y < knee, knee - (knee - y) / longer, y)
    u = (x - side(left, y)) / (side(right, y) - side(left, y))
    sx = np.where(y < knee, side(left, sy) + u * (side(right, sy) - side(left, sy)), x)
    points = np.array(hem, float)
    thigh = (u > -0.012) & (u < 1.03) & (sy > np.interp(sx, points[:, 0], points[:, 1]))
    out = np.stack([nd.map_coordinates(image[..., c].astype(float), [sy, sx], order=1) for c in range(4)], -1)
    keep = (y >= knee) | thigh
    out[..., 3] *= keep
    return Image.fromarray(out.round().astype(np.uint8))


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


def pass_on(a, b, start, stop, front=False, nearer=0, lift=0):
    """From one forearm to the next: both follow one moving bone and change places half way.
    nearer: how much shorter it looks half way, where it points at the viewer. lift: how far the elbow rises half way, into the sleeve."""
    (pa, ta, la), (pb, tb, lb) = bone(a), bone(b)
    turn = (tb - ta + 180) % 360 - 180
    if front and np.cos(np.radians(ta + turn / 2)) > 0:      # in front of the body, not out to the side
        turn -= np.sign(turn) * 360
    middle = (start + stop) / 2

    def follow(own, theta, length):
        def value(t):
            u = smooth((t - start) / (stop - start))
            p = pa + (pb - pa) * u - own
            r = (ta + turn * u - theta + 180) % 360 - 180
            return [p[0], p[1] - lift * np.sin(np.pi * u), r, ((la + (lb - la) * u) / length) ** 0.5 * (1 - nearer * np.sin(np.pi * u))]
        return value
    moves.setdefault(a, []).append((start, middle, follow(pa, ta, la)))
    moves.setdefault(b, []).append((middle, stop, follow(pb, tb, lb)))
    return middle


def elbow_cap(image, elbow, top, radius=44):
    """A round elbow, so a turned forearm shows no cut edge above it."""
    y, x = np.mgrid[:H, :W]
    disc = np.clip(radius - np.hypot(x - elbow[0], y - elbow[1]) + 0.5, 0, 1)
    return masked(image, np.maximum(np.clip((y - top) / 3, 0, 1), disc))


def one_piece(image):
    """Without the loose specks around it."""
    pieces, _ = label(np.array(image)[..., 3] > 5)
    return masked(image, (pieces == np.bincount(pieces.ravel())[1:].argmax() + 1).astype(float))


def even_line(image, start, amount=5):
    """Smooths the steps of a nearly upright outline, down its length only. Shortening the arm would crowd them."""
    p = np.array(image).astype(float)
    p[..., :3] *= p[..., 3:] / 255
    soft = gaussian_filter1d(p, amount, axis=0, mode='nearest')
    much = smooth((np.arange(H) - start) / 40)[:, None, None]
    p = p + (soft - p) * much
    p[..., :3] /= np.maximum(p[..., 3:], 1) / 255
    return Image.fromarray(p.clip(0, 255).round().astype(np.uint8), 'RGBA')


def lifted(t, rise, fall):
    """How far wiping has lifted the upper arm, 0 to 1. The elbow moves in a straight line with it."""
    return float(smooth((t - rise[0]) / (rise[1] - rise[0])) - smooth((t - fall[0]) / (fall[1] - fall[0])))


def wiping_arm():
    """The lifted shoulder, upper arm and sleeve, taken from the key image (PO 2026-12-27)."""
    raw = picture(ART['sit_upper_wipe'])
    colour, alpha = skin(key(raw))
    # The lace was painted sheer over the green. Take the green out by its share, and what is left is thin lavender.
    red, green, blue = np.moveaxis(raw, -1, 0)
    thin = np.clip(1 - (green - 0.93 * (0.55 * red + 0.45 * blue)) / 255, 0, 1)
    clear = raw / np.maximum(thin, 0.25)[..., None]
    clear[..., 1] = np.minimum(clear[..., 1], 0.93 * (0.55 * clear[..., 0] + 0.45 * clear[..., 2]))
    at = lambda points: [(850 + x * 480 / 832, 1180 + y * 720 / 1248) for x, y in points]      # points of the picture as it was drawn
    lace = region(at([(265, 470), (300, 380), (420, 380), (580, 430), (590, 545), (500, 560), (545, 700), (560, 780), (380, 780), (320, 640)]), 2)
    lace = lace * np.clip((0.93 - thin) / 0.08, 0, 1)
    clear = clear * (1.1, 1.085, 1.107)       # as light as the lace of the other sleeve
    colour = colour + (clear.clip(0, 255) - colour) * lace[..., None]
    alpha = alpha + (np.where(thin < 0.1, 0, thin) - alpha) * lace
    # The forearm is a picture of its own, so the arm ends under it.
    end = region(at([(512, 545), (570, 546), (820, 600), (820, 820), (552, 820), (546, 706), (505, 640)]), 2)
    # What the forearm hides stays, so the elbow is whole while the forearm is still level.
    hidden = nd.binary_erosion(key(picture(ART['sit_arm_wipe']))[1] > 0.9, iterations=14).astype(np.float32)
    alpha = alpha * np.maximum(1 - end, gaussian_filter1d(gaussian_filter1d(hidden, 1, axis=0), 1, axis=1))
    # The key image has the shoulder 20 px above the body she has here. Bring its inner end down to the neck line.
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    ease = np.clip((1060 - xs) / 100, 0, 1)
    ys -= 20 * ease * ease * (3 - 2 * ease)
    whole = np.dstack([colour * alpha[..., None], alpha])
    whole = np.dstack([map_coordinates(whole[..., i], (ys, xs), order=1, mode='nearest') for i in range(4)])
    return rgba(whole[..., :3] / np.maximum(whole[..., 3:], 1e-3), whole[..., 3])


def lift_arm(picture_rect, cells=24, back=None):
    """The grid that lifts the upper arm to the wiping elbow (PO 2026-12-27). The round shoulder stays on the body,
    the arm bends out below it, and gets shorter only along the bone.
    back: the elbow to bend the drawn lifted arm back to."""
    x, y, w, h = picture_rect
    grid = np.array([(x + w * i / (cells - 1), y + h * j / (cells - 1)) for j in range(cells) for i in range(cells)], float)
    shoulder, rest, wipe = np.array(IDLE_LAYERS['arm_right']['pivot'], float), np.array(BONE['lap_r'][0], float), np.array(BONE['wipe'][0], float)
    if back is not None:
        rest, wipe = wipe, np.array(back, float)
    shoulder = shoulder - 0.1 * (rest - shoulder)      # the bend starts where the round of the shoulder ends
    length = np.hypot(*(rest - shoulder))
    start = np.arctan2(*(rest - shoulder)[::-1])
    along = np.linspace(0, 1.3, 1301)
    bent = smooth((along + 0.05) / 0.33)

    def bone(turn, short):
        angle = start + turn * bent
        step = length * (1 + (short - 1) * bent)[:, None] * np.stack([np.cos(angle), np.sin(angle)], 1) / 1000
        return shoulder + np.vstack([[0, 0], np.cumsum(step, 0)[:-1]]), angle
    # The bend follows the upper outline, so that line stays smooth. The other side stretches, behind the body.
    edge = -46
    axis = np.array([np.cos(start), np.sin(start)])
    side = lambda a: np.stack([-np.sin(a), np.cos(a)], -1)

    def middle(turn, short):
        line, angle = bone(turn, short)
        return line + edge * (side(start) - side(angle)), angle
    turn, short = fsolve(lambda v: middle(*v)[0][1000] - wipe, (-1.0, 0.7) if back is None else (0.5, 1.0))
    line, angle = middle(turn, short)
    s = (grid - shoulder) @ axis / length
    aside = (grid - shoulder) @ np.array([-axis[1], axis[0]])
    a = np.interp(s, along, angle)
    if back is None:
        # The drawn arm is a third thinner than the left one: the body hid that. Lifted, it gets the left one's thickness (PO 2026-12-27).
        outline = -20
        fuller = np.interp(s, [0, 0.12, 0.28, 0.6, 1], [1, 1.25, 1.48, 1.36, 1.25])
        aside = np.where(aside > outline, outline + (aside - outline) * fuller, aside)
        aside = np.where((aside < -45) & (s > 0.55), -45 + (aside + 45) * 0.35, aside)      # the flare of the sleeve stays behind the elbow
        aside = aside - np.interp(s, [0, 0.12, 0.3, 0.5, 0.8, 1], [0, 9, 22, 22, 10, 0])      # a round upper line, no hollow below the shoulder
    near = np.maximum(aside, -78)      # the empty corner outside the arm keeps its shape: folded, it left a dot
    to = np.stack([np.interp(s, along, line[:, k]) for k in (0, 1)], 1) + near[:, None] * side(a) + (aside - near)[:, None] * side(start)
    moved = np.where((s > 0)[:, None], to - grid, 0)
    return {'columns': cells, 'rows': cells, 'points': [round(float(v), 1) for v in moved.ravel()]}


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

    # The legs change where the drop is half way between two drawings, on the way down and up.
    down = [when(level, START, T1) for level in (85, 540)]
    up = [when(level, UP, STOOD) for level in (85, 540)]
    seat = [[down[1], up[1]]]

    torso = np.array(idle('torso'))
    line = np.interp(np.arange(W), [746, 930, 1023], [1074, 1136, 1070])
    below = np.clip(line[None] - np.arange(H)[:, None] + 1, 0, 1)
    add('fall_body', masked(idle('torso'), below), IDLE_LAYERS['torso']['z'], IDLE_LAYERS['torso']['pivot'], 'torso', [[0, END]])

    # The left calf is dark while standing and nearly as light as the thigh once folded (PO 2026-12-27). The crouch lies between.
    DARK, FOLDED, LIGHT = (246, 212, 203), (250, 225, 213), (254, 227, 216)
    right_calf = region([(1140, 1840), (1016, 1866), (962, 1935), (912, 1996), (848, 2175), (820, 2430), (1030, 2430), (960, 2150), (1100, 1960)], 3)
    under_knee = smooth((np.arange(H) - 1850) / 90)[:, None]
    crouch = shade(cloth('down_low_2'), (227, 184, 179), LIGHT, right_calf * under_knee)
    crouch = shade(crouch, (251, 223, 212), DARK, (1 - right_calf) * under_knee)
    left_calf = region([(270, 2170), (530, 2236), (830, 2243), (895, 2262), (985, 2302), (1080, 2330), (1080, 2450), (270, 2450)], 3) * smooth((1060 - np.arange(W)) / 160)[None]
    front = slim('sit_leg_front', shade(flesh('sit_leg_front'), (254, 234, 220), FOLDED, left_calf))
    lower('fall_legs_2', legs(crouch, [(797, 1660), (865, 1644), (910, 1636), (965, 1632), (1000, 1648), (1012, 1672), (1070, 1664), (1105, 1652), (1128, 1648)],
                               ((797, 1652), (900, 1780)), ((1125, 1635), (1134, 1785)), 1780, 1.8),
          7.5, 170, 28, [[down[0], down[1]], [up[1], up[0]]])
    back = np.array(slim('sit_leg_back', flesh('sit_leg_back')))
    unit = lambda x, y: (round(135 + x * 1400 / W), round(600 + y * 2100 / H))
    x, y = unit(640, 1640)
    back[:y, :x] = 0
    x, y = unit(780, 1530)
    back[:y, :x] = 0
    hidden = unit(0, 1480)[1]
    lower('fall_leg_back', rows(Image.fromarray(back), hidden), 8.4, SEAT, 0, seat)
    lower('fall_leg_front', rows(front, hidden), 8.5, SEAT, 0, seat)

    # One skirt all the way: the standing drawing bends into the seated shape, and hands over to the seated drawing in the same shape.
    down_mid, up_mid, blend = when(400, START, T1), when(400, UP, STOOD), 0.017
    a, b, c, d = down_mid - blend, down_mid + blend, up_mid - blend, up_mid + blend
    add('fall_skirt', idle('skirt'), 9, IDLE_LAYERS['skirt']['pivot'], 'skirt', [[0, b], [c, END]])
    parts[-1].update(breath=1, flow=IDLE_LAYERS['skirt']['flow'], morph=reshape(parts[-1]['rect'], SKIRT[:, :2], SKIRT[:, 2:]))
    tracks['fall_skirt.morph'] = keys(seated, tolerance=0.004)
    # Its belt was drawn with a strip of the waist above it, which fades into the torso behind.
    sitting = bent(cloth('sit_skirt'), HANG[:, :2] + (0, SEAT), HANG[:, 2:] + (0, SEAT))
    top = int(np.where((np.array(sitting)[..., 3] > 128).sum(1) > 60)[0][0])
    add('fall_skirt_seated', masked(sitting, smooth((np.arange(H) - top) / 40)[:, None]), 9.1, IDLE_LAYERS['skirt']['pivot'], 'skirt', [[a, d]], (0, -SEAT))
    parts[-1].update(flow={**IDLE_LAYERS['skirt']['flow'], 'amplitude': 0}, morph=reshape(parts[-1]['rect'], SKIRT[:, 2:], SKIRT[:, :2]))
    tracks['fall_skirt_seated.morph'] = keys(lambda t: 1 - seated(t), tolerance=0.004)
    tracks['fall_skirt_seated.opacity'] = [[a, 0], [b, 1, 'linear'], [c, 1, 'step'], [d, 0, 'linear']]

    # Forearms, by the bone they follow: picture, side, height, how far it was drawn below the standing figure.
    c1 = pass_on('idle_l', 'lap_l', START, T1)
    c2 = pass_on('idle_r', 'lap_r', START, T1, front=True)
    w1 = pass_on('lap_r', 'wipe', *RAISE)
    w2 = pass_on('wipe', 'lap_r', *LOWER)
    # The hands stay gathered until she stands. Then the right one opens to the side, not across the body.
    o1 = pass_on('lap_l', 'idle_l', STOOD + STAND - 0.03, END - 0.04)
    o2 = pass_on('lap_r', 'idle_r', STOOD + STAND + 0.02, END, nearer=0.2, lift=40)
    left, right = 11.5, 11.6
    shoulder = {'left': (657, 665), 'right': (985, 700)}
    for side in ('left', 'right'):
        upper = idle(f'arm_{side}')
        if side == 'right':
            upper = even_line(one_piece(upper), 715)
        upper = masked(upper, np.clip((985 - np.arange(H)) / 3, 0, 1)[:, None])
        add(f'fall_upper_{side}', upper, IDLE_LAYERS[f'arm_{side}']['z'], shoulder[side], f'arm_{side}', [[0, END]])
    add('fall_idle_left', rows(idle('arm_left'), 930), left, BONE['idle_l'][0], 'torso', [[0, c1], [o1, END]])
    fore = rows(idle('arm_right'), 985)
    fore.alpha_composite(idle('arm_right_front'))
    add('fall_idle_right', fore, right, BONE['idle_r'][0], 'torso', [[0, c2], [o2, END]])
    lift = (0, -SEAT)
    add('fall_lap_left', rows(flesh('sit_arm_lap_left_v2'), 945 + SEAT), left, BONE['lap_l'][0], 'torso', [[c1, o1]], lift)
    add('fall_lap_right', elbow_cap(warmer(flesh('sit_arm_lap_right_v2')), (1045, 1010 + SEAT), 1005 + SEAT), right, BONE['lap_r'][0], 'torso', [[c2, w1], [w2, o2]], lift)
    add('fall_arm_wipe', flesh('sit_arm_wipe'), 30, BONE['wipe'][0], 'torso', [[w1, w2]], lift)
    wipes = [[RAISE[1] + step, turn] for step, turn in ((0.16, 9), (0.33, -2), (0.52, 9))]
    arm_tracks('wipe', 'fall_arm_wipe', wipes)
    for name, part in (('idle_l', 'fall_idle_left'), ('idle_r', 'fall_idle_right'), ('lap_l', 'fall_lap_left'), ('lap_r', 'fall_lap_right')):
        arm_tracks(name, part)
    # While wiping, the drawn lifted arm. It takes over halfway up, bent back to where the elbow is, and straightens.
    add('fall_upper_wipe', wiping_arm(), IDLE_LAYERS['sleeve_right']['z'], shoulder['right'], 'arm_right', [[w1, w2]], lift)
    half_way = np.array(BONE['lap_r'][0]) + (np.array(BONE['wipe'][0]) - np.array(BONE['lap_r'][0])) * lifted(w1, RAISE, LOWER)
    parts[-1]['morph'] = lift_arm(parts[-1]['rect'], back=half_way)
    tracks['fall_upper_wipe.morph'] = keys(lambda t: (1 - lifted(t, RAISE, LOWER)) / (1 - lifted(w1, RAISE, LOWER)), w1, w2, 0.003)
    windows['fall_upper_right'] = [[0, w1], [w2, END]]
    for part in parts:
        if part['name'] == 'fall_upper_right':
            part['morph'] = lift_arm(part['rect'])
    tracks['fall_upper_right.morph'] = keys(lambda t: lifted(t, RAISE, LOWER), tolerance=0.003)

    # Eyes and mouth, cut like the smile of the greeting.
    head = np.array(idle('head'))[..., 3] / 255
    eyes = np.maximum(region([(745, 318), (875, 318), (886, 440), (850, 492), (750, 492)], 5),
                      region([(880, 360), (992, 370), (996, 530), (900, 530), (884, 470)], 5))
    mouth = region([(790, 465), (884, 468), (884, 552), (790, 548)], 4)
    faces = {'round': [[0, CRY]], 'cry': [[CRY, SMILE]]}      # one face for one feeling (PO 2026-12-27)
    for name, shown in faces.items():
        colour, alpha = key(picture(ART[f'face_{name}']))
        for part, mask in (('eyes', eyes), ('mouth', mouth)):
            add(f'fall_{name}_{part}', rgba(colour, alpha * mask * head), IDLE_LAYERS[part]['z'], (870, 440), 'head', shown)
    for part, image in zip(('eyes', 'mouth'), smile()):
        add(f'fall_smile_{part}', image, IDLE_LAYERS[part]['z'], (870, 440), 'head', [[SMILE, CALM]])

    for leg in ('leg_left', 'leg_right'):
        windows[leg] = [[0, down[0]], [up[0], END]]
        tracks[f'{leg}.stretch'] = keys(lambda t: (FLOOR - BELT - drop(t)) / (FLOOR - BELT), tolerance=0.0004)
        tracks[f'{leg}.x'] = keys(shift)
    # Their pictures are taken over by the parts, but their motion is still followed.
    hide = {name: [[END - 0.001, END]] for name in ('torso', 'skirt', 'arm_left', 'arm_right', 'arm_right_front')}
    hide.update({name: [[CALM, END]] for name in ('eyes', 'mouth')})
    windows.update(hide)
    tracks['torso.y'] = keys(drop)
    # The bow turns about the hip. The waist stays over the legs, and the skirt gives way to only part of the turn.
    tracks['torso.x'] = keys(lambda t: shift(t) - 0.6 * (1290 - 1040) * np.sin(np.radians(lean(t))) + 17 * swing(t))
    tracks['torso.rotate'] = keys(lambda t: lean(t) + 2.2 * swing(t, 0.03), tolerance=0.1)
    # Seated, the skirt lies on the thighs and does not turn with the body. It is free again as she rises.
    tracks['skirt.rotate'] = keys(lambda t: -(0.25 + 0.7 * np.clip((drop(t) - 540) / (SEAT - 540), 0, 1)) * lean(t) - 2.2 * swing(t, 0.03) + 3 * swing(t, 0.07), tolerance=0.1)
    tracks['head.y'] = keys(lambda t: 1.2 * lean(max(0, t - 0.03)))
    tracks['shadow.scale'] = keys(lambda t: 1 + 0.42 * max(0, drop(t)) / SEAT, tolerance=0.004)
    tracks['shadow.x'] = keys(lambda t: 45 * max(0, drop(t)) / SEAT)
    # The right sleeve stays behind the body, as in the idle loop, yet over the forearm in front of the body:
    # so it is drawn in front without what the body hides. While wiping lifts it away, the whole sleeve is back.
    hides = 1 - np.array(idle('torso'))[..., 3] / 255
    sleeve, joint = one_piece(idle('sleeve_right')), IDLE_LAYERS['arm_right']['pivot']
    behind = IDLE_LAYERS['sleeve_right']['z']
    # What the body hides changes while the arm rises, so the cut is made twice: for the hanging and for the half lifted arm.
    half = 0.36
    grid = lift_arm((0, 0, W, H), 97)
    body = np.array(idle('torso'))[..., 3] / 255
    ys, xs = np.mgrid[:H, :W].astype(float)
    shift_x, shift_y = (zoom(np.array(grid['points']).reshape(97, 97, 2)[..., k], (H / 97, W / 97), order=1, grid_mode=False) for k in (0, 1))
    raised = 1 - map_coordinates(body, [ys + half * shift_y, xs + half * shift_x], order=1)
    t1, t2 = (round(a + 0.345 * (b - a), 4) for a, b in (RAISE, LOWER[::-1]))
    kept = len(parts)
    add('fall_sleeve_right', masked(sleeve, hides), 12.2, joint, 'arm_right', [[START, t1], [t2, END - 0.03]])
    add('fall_sleeve_tucked', masked(sleeve, 1 - hides), behind, joint, 'arm_right', [[RAISE[0], t1], [t2, LOWER[1]]])      # what the body hid comes out
    add('fall_sleeve_rising', masked(sleeve, raised), 12.2, joint, 'arm_right', [[t1, w1], [w2, t2]])
    add('fall_sleeve_rising_tucked', masked(sleeve, 1 - raised), behind, joint, 'arm_right', [[t1, w1], [w2, t2]])
    for part in parts[kept:]:      # it stays with the arm: trailing behind the quick wipe, it came off the body
        part.update(breath=1, flow={**IDLE_LAYERS['sleeve_right']['flow'], 'lag': 0}, morph=lift_arm(part['rect']))
        tracks[f"{part['name']}.morph"] = tracks['fall_upper_right.morph']
    windows['sleeve_right'] = [[0, START], [END - 0.03, END]]
    tracks['fall_idle_right.z'] = [[0, 6.5], [START, right, 'step'], [END - 0.03, 6.5, 'step']]
    tracks['head.rotate'] = [[t, v] for t, v in (
        (0, 0), (0.035, -5), (START, -5), (T1 + 0.06, 4), (T1 + 0.2, 0), (CRY, 0), (T1 + 0.52, -6), (RAISE[1], 0), (T1 + 1.11, 4), (T1 + 1.28, 0),
        (T1 + 1.47, 4), (SMILE, 4), (T1 + 2.05, 10), (UP - HELD - BOW, 9), (UP - HELD, 2), (UP, 2))]

    def nod(t):
        still = float(rising(2, t)) if t < STOOD else np.interp(t, [STOOD, STOOD + 0.1, STOOD + STAND, END], [3, 5, 5, 0])
        return still - 2.2 * swing(t, 0.03) + 4 * swing(t, 0.09)
    tracks['head.rotate'] += keys(nod, UP, END, 0.1)[1:]
    motion = {
        'format': 'pkp-action/1', 'id': 'fall', 'characterId': 'hyangdani', 'label': '꽈당',
        'description': '깜짝 놀라 폭 주저앉고, 울먹이며 눈물을 닦다가 웃으며 몸을 숙여 일어나기', 'order': 10, 'duration': END,
        'states': {'T1': T1, 'T2': T2, 'T1R': round(RISE + STAND + OPEN, 3)}, 'floor': FLOOR,
        'keep': list(IDLE_LAYERS), 'windows': windows, 'parts': parts, 'skeleton': skeleton(),
        'tracks': {name: [[round(k[0], 4), *k[1:]] for k in track] for name, track in tracks.items()},
    }
    (OUT / 'motion.json').write_text(json.dumps(motion, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(len(parts), 'parts', sum(f.stat().st_size for f in images.glob('*.png')) // 1024, 'KB,', (OUT / 'motion.json').stat().st_size // 1024, 'KB of motion')
    print('legs change at', down, up)
