#!/usr/bin/env python3
"""Build assets/characters/hyangdani/fall: startled, sit down at once, tearful, wipe, smile, bow and get up.

usage: build_hyangdani_fall.py      (run build_hyangdani.py and build_hyangdani_greet.py first)
The whole body goes down and up here, so the parts carry windows (seconds from the start) instead of cuts.
torso.y is the drop. Drawn legs stand on the floor and stretch a little. One skirt goes all the way by changing its shape.
The other gemini-fall parts (up_*, down_low_4, down_arm_*, sit_arm_floor, face_shut, face_calm) were left out by the PO on
2026-12-27, who found faces and clothes changing too often. They stay in stock.
"""
import json

import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator, RBFInterpolator

from build_hyangdani import H, OUT as IDLE, PAD, ROOT, SRC, W, fabric, key, picture, region, skin
from build_hyangdani_greet import IDLE_LAYERS, idle, masked, smile

OUT = ROOT / 'assets/characters/hyangdani/fall'
ART = {layer: item for item in json.loads((SRC / 'art.json').read_text())['art']
       if 'gemini-fall/' in item['file'] and item['use'] == 'part' for layer in item['layers']}
T1, T2 = 0.21, 2.4      # PO 2026-12-27; T2 proposed and approved with the skeleton
BOW, RISE, SETTLE = 0.12, 0.3, 0.25      # getting up is a motion of its own (PO 2026-12-27): bow at the end of T2, rise, settle
UP, STOOD, END = T1 + T2, T1 + T2 + RISE, round(T1 + T2 + RISE + SETTLE, 3)
CALM = STOOD + 0.17      # back to the face of the idle loop
SEAT, FLOOR, BELT = 745, 2400, 1100
ARMS = (0.0, END)      # between these the idle arms are replaced by upper arms and drawn forearms

# Elbow and palm, on the canvas of the standing figure.
BONE = {'idle_l': ((608, 995), (482, 1268)), 'idle_r': ((1060, 1072), (1150, 872)),
        'lap_l': ((615, 1030), (930, 1270)), 'lap_r': ((1045, 1010), (1030, 1260)),
        'wipe': ((1190, 800), (950, 515)),}

CRY = T1 + 0.29
RAISE, LOWER = (T1 + 0.69, T1 + 0.95), (T1 + 1.64, T1 + 1.9)      # the wiping hand
SMILE = T1 + 1.79

parts, windows, tracks = [], {}, {}


# ---------- the motion of the body ----------
def smooth(u):
    u = np.clip(u, 0, 1)
    return u * u * (3 - 2 * u)


# Getting up: seconds, drop of the body, degrees of the bow, turn of the head against it.
GET_UP = np.array([(0, SEAT + 8, 15, 2), (0.08, 470, 20, -3), (0.17, 215, 14, -4), (0.24, 55, 6, -2), (0.3, -10, 0, 3)])


def rising(column, t):
    u = 1 - np.clip((np.asarray(t, float) - UP) / RISE, 0, 1)
    return PchipInterpolator(GET_UP[:, 0], GET_UP[:, column])(RISE * (1 - u ** 1.25))


def lean(t):
    """The bow, in degrees. She looks a little to the right of the picture, so forward is to the right and down."""
    return float(rising(2, t) if t >= UP else GET_UP[0, 2] * smooth((t - UP + BOW) / BOW))


def drop(t):
    t = np.asarray(t, float)
    late = np.clip(t - T1, 0, None)
    settle = 18 * np.exp(-9 * late) * np.sin(2 * np.pi * late / 0.3)
    sob = 6 * np.sin(2 * np.pi * (t - CRY) / 0.36) * smooth((t - CRY) / 0.1) * smooth((RAISE[0] + 0.1 - t) / 0.15)
    sink = 8 * smooth((t - UP + BOW) / BOW)
    x = (t - STOOD) / SETTLE
    rest = np.where(x < 0.4, -10 + 15 * smooth(x / 0.4), 5 * (1 - smooth((x - 0.4) / 0.6)))
    return np.select([t < T1, t < UP, t < STOOD], [SEAT * np.clip(t / T1, 0, 1) ** 1.4, SEAT + settle + sob + sink, rising(1, t)], rest)


def seated(t):
    """How far the skirt is in its seated shape. It spreads once more just after the landing."""
    late = max(0.0, t - T1)
    puff = 0.13 * np.exp(-8 * late) * np.sin(2 * np.pi * late / 0.32) if t < UP else 0
    if t > STOOD:
        puff = 0.12 * np.exp(-9 * (t - STOOD)) * np.sin(np.pi * (t - STOOD) / SETTLE)
    return float(np.clip(drop(t) / SEAT, 0, 1) + puff)


def when(level, start, stop):
    """The moment the drop passes a level."""
    t = np.linspace(start, stop, 4001)
    return round(float(t[np.abs(drop(t) - level).argmin()]), 3)


def shift(t):
    """The tilted and kneeling pictures stand 28 px to the side."""
    return np.interp(drop(t), [0, 170, 515, SEAT], [0, 28, 28, 0])


def keys(value, start=0.0, stop=END, tolerance=0.3):
    """Straight keys along a curve, as few as keep to it."""
    t = np.unique(np.round(np.append(np.arange(start, stop, 1 / 60), stop), 4))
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
    parts.append({'name': name, 'src': f'images/{name}.png', 'rect': [int(x0 + move[0]), int(y0 + move[1]), int(x1 - x0), int(y1 - y0)],
                  'z': z, 'pivot': list(pivot), **({'parent': parent} if parent else {}), 'breath': 0})
    windows[name] = [[round(a, 4), round(b, 4)] for a, b in when_shown]


def rgba(colour, alpha):
    return Image.fromarray(np.dstack([colour, alpha * 255]).clip(0, 255).round().astype(np.uint8), 'RGBA')


def cloth(name):
    colour, alpha = key(picture(ART[name]))
    return rgba(*skin((fabric(colour), alpha)))


def flesh(name):
    return rgba(*skin(key(picture(ART[name]))))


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
1229 1290 1209 1324|1213 1317 1191 1354|1165 1251 1153 1270|1159 1279 1146 1302|1098 1392 1096 1470|1107 1259 1101 1276
1057 1254 1057 1266|1116 1184 1116 1184|1093 1342 1090 1398|1066 1414 1066 1488|1016 1378 1016 1450|1021 1396 1021 1470|935 1297 935 1310|1066 1220 1066 1222
926 1390 930 1424|903 1341 905 1362|846 1423 846 1432|844 1374 844 1380|812 1453 812 1453|1051 1242 1051 1250|959 1171 959 1171""")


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
    'sit_leg_back': """966 1840 824 2039 184 .8|1033 1894 891 2093 180 .8|1097 1953 964 2139 172 .85|1158 2015 1039 2182 158 .95|1219 2078 1123 2211 138 1
1175 2360 1185 2239 121 1|1075 2350 1087 2212 126 1|975 2335 985 2222 113 1|876 2320 884 2230 90 0|777 2303 783 2229 74 0|677 2291 683 2227 64 0""",
    'down_low_3': """996 1947 810 2040 170 0|1015 1988 838 2076 165 0|1031 2029 868 2111 157 0|1048 2071 898 2146 152 0|1063 2113 924 2183 149 0|1077 2157 946 2222 146 0
1160 1969 1022 1994 110 1|1170 2013 1039 2037 106 1|1178 2057 1055 2079 102 1|1185 2101 1069 2122 99 1|1191 2145 1082 2165 96 1|1196 2190 1096 2208 90 1
879 2297 916 2180 118 1|817 2272 856 2146 124 1|756 2242 790 2133 112 1|695 2212 722 2125 91 0|633 2185 656 2112 77 0|571 2159 593 2089 73 0"""}
PLACE = {
    'sit_leg_front': """1063 2201 1048 2212|1130 2290 1106 2298|1138 2335 1114 2338|1100 2405 1082 2402|1030 2430 1022 2430
300 2300 300 2300|400 2210 400 2210|400 2350 400 2350|480 2230 480 2230""",
    'sit_leg_back': """1278 2142 1260 2157|1355 2234 1328 2246|1366 2279 1338 2286|1336 2343 1316 2342|1272 2366 1262 2364
390 2300 390 2300|530 2130 530 2130|620 2150 620 2150|600 2220 600 2220""",
    'down_low_3': """1200 2230 1188 2232|1190 2280 1180 2280|1120 2320 1116 2320|1010 2340 1008 2340|1072 2250 1072 2250
400 2100 400 2100|480 2320 480 2320|600 2060 600 2060|620 2200 620 2200|680 2300 680 2300|640 2040 640 2040|780 2060 780 2060"""}


def slim(name, image):
    """Gives drawn legs the wanted width across the bone. The outline moves, and what lies between follows."""
    if name not in WIDTH:
        return image
    pairs, others = table(WIDTH[name]), table(PLACE[name])
    a, b, width, share = pairs[:, :2], pairs[:, 2:4], pairs[:, 4:5], pairs[:, 5:]
    across = np.hypot(*(b - a).T)[:, None]
    less = (b - a) * (1 - width / across)
    old, new = np.vstack([a, b, others[:, :2]]), np.vstack([a + less * share, b - less * (1 - share), others[:, 2:]])
    return bent(image, old, new)


def legs(name, hem, left, right, knee, longer, shoes=None):
    """Only the legs of a drawn lower body. The thighs, between their left and right outline, are made longer
    towards the hip, so they reach up behind the skirt. shoes: what lies beside the thighs stays from the first
    row on, and right of the column from the second row on."""
    image = np.array(slim(name, cloth(name)))
    y, x = np.mgrid[:H, :W].astype(float)
    side = lambda line, rows: line[0][0] + (rows - line[0][1]) * (line[1][0] - line[0][0]) / (line[1][1] - line[0][1])
    sy = np.where(y < knee, knee - (knee - y) / longer, y)
    u = (x - side(left, y)) / (side(right, y) - side(left, y))
    sx = np.where(y < knee, side(left, sy) + u * (side(right, sy) - side(left, sy)), x)
    points = np.array(hem, float)
    thigh = (u > -0.012) & (u < 1.03) & (sy > np.interp(sx, points[:, 0], points[:, 1]))
    out = np.stack([nd.map_coordinates(image[..., c].astype(float), [sy, sx], order=1) for c in range(4)], -1)
    keep = (y >= knee) | thigh
    if shoes:
        beside = (y < knee) & (y >= np.where(x > shoes[1], shoes[2], shoes[0])) & (u <= -0.012)
        out[beside] = image[beside]
        keep |= beside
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


def upper_follow(t, rise, fall):
    """The upper arm and its sleeve keep pointing at the elbow while wiping lifts it: degrees and length."""
    level = smooth((t - rise[0]) / (rise[1] - rise[0])) - smooth((t - fall[0]) / (fall[1] - fall[0]))
    shoulder = np.array(IDLE_LAYERS['arm_right']['pivot'])
    rest, wipe = (np.array(BONE[name][0]) - shoulder for name in ('lap_r', 'wipe'))
    now = rest + (wipe - rest) * level
    return np.degrees(np.arctan2(now[1], now[0]) - np.arctan2(rest[1], rest[0])), np.hypot(*now) / np.hypot(*rest)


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
    down = [when(level, 0, T1) for level in (85, 400, 610)]
    up = [when(level, UP, STOOD) for level in (85, 400, 610)]
    seat = [[down[2], up[2]]]

    torso = np.array(idle('torso'))
    line = np.interp(np.arange(W), [746, 930, 1023], [1074, 1136, 1070])
    below = np.clip(line[None] - np.arange(H)[:, None] + 1, 0, 1)
    add('fall_body', masked(idle('torso'), below), IDLE_LAYERS['torso']['z'], IDLE_LAYERS['torso']['pivot'], 'torso', [[0, END]])

    lower('fall_legs_2', legs('down_low_2', [(797, 1660), (865, 1644), (910, 1636), (965, 1632), (1000, 1648), (1012, 1672), (1070, 1664), (1105, 1652), (1128, 1648)],
                               ((797, 1652), (900, 1780)), ((1125, 1635), (1134, 1785)), 1780, 1.8),
          7.5, 170, 28, [[down[0], down[1]], [up[1], up[0]]])
    lower('fall_legs_3', legs('down_low_3', [(782, 2005), (822, 1988), (850, 1962), (880, 1960), (905, 1935), (950, 1925), (980, 1950), (1010, 1975), (1035, 2000), (1100, 1986), (1127, 1972), (1160, 1964)],
                               ((845, 2022), (924, 2183)), ((1130, 1975), (1178, 2148)), 2140, 2.1, (2024, 795, 2081)),
          7.5, 515, 28, [[down[1], down[2]], [up[2], up[1]]], 85)
    back = np.array(slim('sit_leg_back', flesh('sit_leg_back')))
    unit = lambda x, y: (round(135 + x * 1400 / W), round(600 + y * 2100 / H))
    x, y = unit(640, 1640)
    back[:y, :x] = 0
    x, y = unit(780, 1530)
    back[:y, :x] = 0
    hidden = unit(0, 1480)[1]
    lower('fall_leg_back', rows(Image.fromarray(back), hidden), 8.4, SEAT, 0, seat)
    lower('fall_leg_front', rows(slim('sit_leg_front', flesh('sit_leg_front')), hidden), 8.5, SEAT, 0, seat)

    # One skirt all the way: the standing drawing bends into the seated shape, and hands over to the seated drawing in the same shape.
    down_mid, up_mid, blend = when(400, 0, T1), when(400, UP, STOOD), 0.025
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
    c1 = pass_on('idle_l', 'lap_l', 0, T1)
    c2 = pass_on('idle_r', 'lap_r', 0, T1, front=True)
    w1 = pass_on('lap_r', 'wipe', *RAISE)
    w2 = pass_on('wipe', 'lap_r', *LOWER)
    # The hands stay gathered until she stands. Then the right one opens to the side, not across the body.
    o1 = pass_on('lap_l', 'idle_l', STOOD, END)
    o2 = pass_on('lap_r', 'idle_r', STOOD, END, nearer=0.2, lift=40)
    left, right = 11.5, 11.6
    shoulder = {'left': (657, 665), 'right': (985, 700)}
    for side in ('left', 'right'):
        upper = masked(idle(f'arm_{side}'), np.clip((985 - np.arange(H)) / 3, 0, 1)[:, None])
        add(f'fall_upper_{side}', upper, IDLE_LAYERS[f'arm_{side}']['z'], shoulder[side], f'arm_{side}', [[0, END]])
    add('fall_idle_left', rows(idle('arm_left'), 930), left, BONE['idle_l'][0], 'torso', [[0, c1], [o1, END]])
    fore = rows(idle('arm_right'), 985)
    fore.alpha_composite(idle('arm_right_front'))
    add('fall_idle_right', fore, right, BONE['idle_r'][0], 'torso', [[0, c2], [o2, END]])
    lift = (0, -SEAT)
    add('fall_lap_left', rows(flesh('sit_arm_lap_left'), 945 + SEAT), left, BONE['lap_l'][0], 'torso', [[c1, o1]], lift)
    add('fall_lap_right', elbow_cap(flesh('sit_arm_lap_right'), (1045, 1010 + SEAT), 1005 + SEAT), right, BONE['lap_r'][0], 'torso', [[c2, w1], [w2, o2]], lift)
    add('fall_arm_wipe', flesh('sit_arm_wipe'), 30, BONE['wipe'][0], 'torso', [[w1, w2]], lift)
    wipes = [[RAISE[1] + step, turn] for step, turn in ((0.16, 9), (0.33, -2), (0.52, 9))]
    arm_tracks('wipe', 'fall_arm_wipe', wipes)
    for name, part in (('idle_l', 'fall_idle_left'), ('idle_r', 'fall_idle_right'), ('lap_l', 'fall_lap_left'), ('lap_r', 'fall_lap_right')):
        arm_tracks(name, part)
    for i, what in enumerate(('rotate', 'scale')):
        tracks[f'arm_right.{what}'] = keys(lambda t: upper_follow(t, RAISE, LOWER)[i], tolerance=(0.2, 0.003)[i])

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
    tracks['torso.x'] = keys(lambda t: shift(t) - 0.6 * (1290 - 1040) * np.sin(np.radians(lean(t))))
    tracks['torso.rotate'] = keys(lean, tolerance=0.1)
    tracks['skirt.rotate'] = keys(lambda t: -0.25 * lean(t), tolerance=0.1)
    tracks['head.y'] = keys(lambda t: 1.2 * lean(t))
    tracks['shadow.scale'] = keys(lambda t: 1 + 0.42 * max(0, drop(t)) / SEAT, tolerance=0.004)
    tracks['shadow.x'] = keys(lambda t: 45 * max(0, drop(t)) / SEAT)
    # In front of the body only while the forearms are.
    aside = IDLE_LAYERS['sleeve_right']['z']
    tracks['sleeve_right.z'] = [[0, aside], [0.04, 12.2, 'step'], [END - 0.03, aside, 'step']]
    tracks['fall_idle_right.z'] = [[0, 6.5], [0.04, right, 'step'], [END - 0.03, 6.5, 'step']]
    tracks['head.rotate'] = [[t, v] for t, v in (
        (0, 0), (T1 * 0.5, -5), (T1 + 0.06, 4), (T1 + 0.2, 0), (CRY, 0), (T1 + 0.52, -6), (RAISE[1], 0), (T1 + 1.11, 4), (T1 + 1.28, 0),
        (T1 + 1.47, 4), (SMILE, 4), (T1 + 2.05, 10), (UP - BOW, 9), *((UP + t, float(rising(3, UP + t))) for t in (0, 0.05, 0.1, 0.15, 0.2, 0.25, RISE)), (STOOD + 0.1, 4), (END, 0))]
    motion = {
        'format': 'pkp-action/1', 'id': 'fall', 'characterId': 'hyangdani', 'label': '꽈당',
        'description': '깜짝 놀라 폭 주저앉고, 울먹이며 눈물을 닦다가 웃으며 몸을 숙여 일어나기', 'duration': END,
        'states': {'T1': T1, 'T2': T2, 'T1R': RISE + SETTLE}, 'floor': FLOOR,
        'keep': list(IDLE_LAYERS), 'windows': windows, 'parts': parts,
        'tracks': {name: [[round(k[0], 4), *k[1:]] for k in track] for name, track in tracks.items()},
    }
    (OUT / 'motion.json').write_text(json.dumps(motion, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(len(parts), 'parts', sum(f.stat().st_size for f in images.glob('*.png')) // 1024, 'KB,', (OUT / 'motion.json').stat().st_size // 1024, 'KB of motion')
    print('legs change at', down, up)
