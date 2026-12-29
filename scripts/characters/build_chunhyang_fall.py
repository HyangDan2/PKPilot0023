#!/usr/bin/env python3
"""Build assets/characters/chunhyang/fall (꽈당) for the v2 outfit.

usage: build_chunhyang_fall.py      (run build_chunhyang.py first)
Story (referencing Hyangdani's fall):
  Startled (round eyes/mouth) -> quick drop through crouched legs -> plop down seated on floor ->
  tearful expression (cry eyes/mouth) with gentle sob -> raise right hand to wipe tears (3 wipes) ->
  shy happy smile (smile eyes/mouth) -> slight forward bow -> rise through crouched legs with gentle sway -> return to idle.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as nd

from build_chunhyang import H, OUT as IDLE, PAD, ROOT, SRC, W, face_diff, key, region, skin

OUT = ROOT / 'assets/characters/chunhyang/fall'
IDLE_LAYERS = {layer['name']: layer for layer in json.loads((IDLE / 'manifest.json').read_text())['layers']}

# Exact crown-to-choker scale aligning key_fall_v2.png (1664x2496) to key_idle_v2.png
FALL_SCALE = 0.7626
FLOOR = 2430
FALL_DX = 214.0
FALL_DY = FLOOR - 2179.0 * FALL_SCALE  # ~768.3
SEAT = 985.0  # Vertical drop of torso when seated on floor

# Timing (seconds): readable, smooth transitions (matching PO feedback on transition pacing)
START = 0.14
T1 = 0.40       # startled + drop to seated
T2 = 2.40       # seated: settle -> cry -> raise/wipe -> smile -> bow
UP = T1 + T2    # 2.80
RISE = 0.36     # rise from seated -> crouched -> standing
STAND = 0.18    # standing settle with hands returning
OPEN = 0.24     # smooth return to idle
STOOD = UP + RISE
END = round(STOOD + STAND + OPEN, 3)  # 3.58s
CALM = STOOD + 0.26

CRY = T1 + 0.28
RAISE = (T1 + 0.58, T1 + 0.90)
LOWER = (T1 + 1.48, T1 + 1.80)
SMILE = T1 + 1.76
BOW, HELD = 0.16, 0.12

LABELS = {
    'fall_legs_2': '굽힌 다리',
    'fall_sit_legs': '앉은 다리',
    'fall_sit_left': '앉은 왼팔',
    'fall_upper_wipe': '든 오른팔 위',
    'fall_arm_wipe': '눈물 닦는 오른팔',
    'fall_round_eyes': '놀란 눈',
    'fall_round_mouth': '놀란 입',
    'fall_cry_eyes': '우는 눈',
    'fall_cry_mouth': '우는 입',
    'fall_smile_eyes': '웃는 눈',
    'fall_smile_mouth': '웃는 입',
}

parts, windows, tracks = [], {}, {}


def smooth(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def idle_img(name):
    layer = IDLE_LAYERS[name]
    full = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    full.alpha_composite(Image.open(IDLE / layer['src']).convert('RGBA'), tuple(layer['rect'][:2]))
    return full


def rgba_img(col, alp):
    return Image.fromarray(np.dstack([col, alp * 255.0]).clip(0, 255).round().astype(np.uint8), 'RGBA')


def scale_place(img, scale, dx, dy):
    """Scale an RGBA image by `scale` and place at `(dx, dy)` on a (W, H) canvas."""
    nw, nh = max(1, int(round(img.width * scale))), max(1, int(round(img.height * scale)))
    resized = img.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    canvas.paste(resized, (int(round(dx)), int(round(dy))), resized)
    return canvas


def add(name, image, z, pivot, parent, when_shown, breath=0):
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


# ---------- Motion curves ----------
def drop(t):
    t = float(t)
    if t < START:
        # Startled micro-hop upward
        return -14.0 * (1.0 - (1.0 - min(1.0, t / 0.05)) ** 2)
    if t < T1:
        u = (t - START) / (T1 - START)
        # Accelerating plop down to SEAT
        return -14.0 + (SEAT + 14.0) * (u ** 1.55)
    if t < UP:
        late = t - T1
        settle = 22.0 * np.exp(-8.5 * late) * np.sin(2.0 * np.pi * late / 0.30)
        sob = 6.0 * np.sin(2.0 * np.pi * (t - CRY) / 0.36) * smooth((t - CRY) / 0.10) * smooth((RAISE[0] + 0.10 - t) / 0.15)
        sink = 10.0 * smooth((t - (UP - HELD - BOW)) / BOW)
        return SEAT + settle + sob + sink
    if t < STOOD:
        u = (t - UP) / RISE
        return SEAT * (1.0 - smooth(u)) - 10.0 * np.sin(np.pi * u)
    # Soft landing back to standing
    return -10.0 * (1.0 - smooth((t - STOOD) / 0.14))


def lean(t):
    t = float(t)
    if t < UP - HELD - BOW:
        return 0.0
    if t < UP:
        return 11.0 * smooth((t - (UP - HELD - BOW)) / BOW)
    if t < STOOD:
        u = (t - UP) / RISE
        return 11.0 * (1.0 - smooth(u))
    return 0.0


def swing(t, late=0.0):
    x = float(t) - late - UP
    if x <= 0 or x >= 0.72:
        return 0.0
    beats = [(0.0, 0.0), (0.14, 0.8), (0.28, 1.0), (0.44, -0.75), (0.58, 0.3), (0.72, 0.0)]
    for (a, v), (b, w) in zip(beats, beats[1:]):
        if a <= x < b:
            return float(v + (w - v) * smooth((x - a) / (b - a)))
    return 0.0


def when(level, start, stop):
    ts = np.linspace(start, stop, 4001)
    vals = np.array([drop(x) for x in ts])
    return round(float(ts[np.abs(vals - level).argmin()]), 4)


# ---------- Art extractors ----------
def extract_sit_legs():
    """Extract cleanly folded thigh-high stocking legs + heels from key_fall_v2.png and align to FLOOR."""
    rgb = np.array(Image.open(SRC / 'key_fall_v2.png').convert('RGB'), dtype=np.float32)
    col, alp = skin(key(rgb))
    # Keep lower folded legs & heels cleanly below the leather mini skirt hem, excluding left hand & back hair
    leg_poly = region([
        (170, 1960), (260, 1900), (355, 1875), (445, 1825), (575, 1790),
        (680, 1890), (880, 1740), (1100, 1715), (1245, 1735), (1490, 1875),
        (1490, 2220), (160, 2220),
    ], blur=3.0)
    # Trim any stray hair tips behind the upper-left heel
    hair_trim = region([(90, 1650), (390, 1650), (370, 1875), (210, 1920), (90, 1920)], blur=2.0)
    mask = np.clip(alp * leg_poly * (1.0 - hair_trim), 0.0, 1.0)
    raw = rgba_img(col, mask)
    return scale_place(raw, FALL_SCALE, FALL_DX, FALL_DY)


def extract_down_legs():
    """Extract mid-drop crouched legs from fall_down_legs.png, scaled to match idle leg width and planted on FLOOR."""
    rgb = np.array(Image.open(SRC / 'gemini-fall/fall_down_legs.png').convert('RGB'), dtype=np.float32)
    col, alp = skin(key(rgb))
    raw = rgba_img(col, alp)
    # fall_down_legs spans y=615..2417 (h=1802px). Standing legs are 1150px -> crouched legs ~920px (scale=0.52)
    s = 0.52
    dx = 845.0 - 877.0 * s
    dy = FLOOR - 2417.0 * s
    return scale_place(raw, s, dx, dy)


def extract_sit_arms():
    """Extract viewer-left seated arm and viewer-right wiping arm from fall_sit_arms.png in idle torso local space."""
    rgb = np.array(Image.open(SRC / 'gemini-fall/fall_sit_arms.png').convert('RGB'), dtype=np.float32)
    col, alp = skin(key(rgb))
    lbl, _ = nd.label(alp > 0.1)
    sizes = np.bincount(lbl.ravel())
    out = {}
    for k in np.argsort(sizes[1:])[::-1][:2] + 1:
        near = nd.binary_dilation(lbl == k, iterations=3)
        cx = np.where(near)[1].mean()
        raw = rgba_img(col, alp * near)
        if cx < 800:
            placed = scale_place(raw, FALL_SCALE, FALL_DX, FALL_DY - SEAT)
            out['left'] = placed
        else:
            # Shift wiping forearm slightly inward/upward so hand sits close to right eye & elbow meets sleeve cuff
            placed = scale_place(raw, FALL_SCALE, FALL_DX - 26.0, FALL_DY - SEAT - 24.0)
            out['right'] = placed
    # Bridge right upper arm from white short-sleeve cuff into wiping elbow
    arm_r = idle_img('arm_right')
    cut = np.clip((705 - np.arange(H, dtype=np.float32)) / 20.0, 0.0, 1.0)[:, None]
    arr = np.array(arm_r, dtype=np.float32)
    arr[..., 3] *= cut
    arr[..., :3] *= arr[..., 3:] / 255.0
    planes = [np.array(Image.fromarray(arr[..., i]).rotate(32.0, center=(1010, 525), resample=Image.BICUBIC)) for i in range(4)]
    a = planes[3].clip(0, 255)
    c = np.stack(planes[:3], -1) / np.maximum(a, 1.0)[..., None] * 255.0
    upper_wipe = Image.fromarray(np.dstack([c, a]).clip(0, 255).round().astype(np.uint8), 'RGBA')
    return out['left'], upper_wipe, out['right']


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

    # Exact transition moments between standing -> crouched -> seated and back
    down_crouch = when(220, START, T1)
    down_seat = when(640, START, T1)
    up_crouch = when(640, UP, STOOD)
    up_stand = when(220, UP, STOOD)

    # 1. Lower body parts (crouched legs & seated folded legs)
    down_legs = extract_down_legs()
    sit_legs = extract_sit_legs()
    add('fall_legs_2', down_legs, 3.5, (845, FLOOR), None, [[down_crouch, down_seat], [up_crouch, up_stand]])
    add('fall_sit_legs', sit_legs, 3.5, (845, FLOOR), None, [[down_seat, up_crouch]])

    # 2. Seated arms (viewer-left lowered arm & viewer-right wiping arm + upper-arm bridge)
    sit_left, upper_wipe, arm_wipe = extract_sit_arms()
    add('fall_sit_left', sit_left, 6.2, (655, 520), 'torso', [[down_seat, up_crouch]])
    add('fall_upper_wipe', upper_wipe, 6.5, (1010, 525), 'torso', [[RAISE[0], LOWER[1]]])
    add('fall_arm_wipe', arm_wipe, 28.0, (1120, 620), 'torso', [[RAISE[0], LOWER[1]]])

    # 3. Facial expressions (startled round -> tearful cry -> shy smile -> back to idle)
    for key_name, fname, shown in (
        ('round', 'fall_face_round.png', [[0.0, CRY]]),
        ('cry', 'fall_face_cry.png', [[CRY, SMILE]]),
        ('smile', 'fall_face_smile.png', [[SMILE, CALM]]),
    ):
        e_img, m_img = extract_face_parts(fname)
        add(f'fall_{key_name}_eyes', e_img, 12.0, (815, 425), 'head', shown)
        add(f'fall_{key_name}_mouth', m_img, 13.0, (815, 425), 'head', shown)

    # 4. Windows for Idle layers
    windows['leg_left'] = [[0.0, down_crouch], [up_stand, END]]
    windows['leg_right'] = [[0.0, down_crouch], [up_stand, END]]
    windows['arm_left'] = [[0.0, down_seat], [up_crouch, END]]
    windows['arm_right'] = [[0.0, RAISE[0]], [LOWER[1], END]]
    windows['eyes'] = [[CALM, END]]
    windows['mouth'] = [[CALM, END]]

    # 5. Tracks (whole-body drop, bow, sway, head tilt, tear-wiping hand motion, shadow)
    tracks['torso.y'] = keys(drop)
    tracks['torso.x'] = keys(lambda t: -16.0 * np.sin(np.radians(lean(t))) + 18.0 * swing(t))
    tracks['torso.rotate'] = keys(lambda t: lean(t) + 2.4 * swing(t, 0.03), tolerance=0.12)
    tracks['head.y'] = keys(lambda t: 1.0 * lean(max(0.0, t - 0.03)))
    tracks['head.rotate'] = [
        [0.0, 0.0], [0.05, -6.0], [START, -6.0], [T1 + 0.08, 5.0], [CRY, 2.0],
        [T1 + 0.55, -5.0], [RAISE[1], -2.0], [T1 + 1.15, 3.0], [T1 + 1.35, -1.0],
        [T1 + 1.55, 3.0], [SMILE, 5.0], [T1 + 2.08, 8.0], [UP - HELD, 3.0],
        [UP, 2.0], [STOOD, -2.0], [END, 0.0],
    ]

    # Standing legs compress slightly as she starts dropping and stretches back as she stands
    for leg in ('leg_left', 'leg_right'):
        tracks[f'{leg}.stretch'] = keys(
            lambda t: max(0.75, (FLOOR - 1230.0 - min(220.0, max(-14.0, drop(t)))) / (FLOOR - 1230.0)),
            tolerance=0.002,
        )

    # Wiping hand gentle 3-wipe motion + soft entry/exit
    def wipe_rot(t):
        t = float(t)
        if t < RAISE[0] or t > LOWER[1]:
            return 0.0
        if t < RAISE[1]:
            u = (t - RAISE[0]) / (RAISE[1] - RAISE[0])
            return 22.0 * (1.0 - smooth(u))
        if t > LOWER[0]:
            u = (t - LOWER[0]) / (LOWER[1] - LOWER[0])
            return 22.0 * smooth(u)
        # 3 gentle tear-wipes
        w = (t - RAISE[1]) / (LOWER[0] - RAISE[1])
        return 7.0 * np.sin(3.0 * 2.0 * np.pi * w) * np.sin(np.pi * w)

    tracks['fall_arm_wipe.rotate'] = keys(wipe_rot, RAISE[0], LOWER[1], tolerance=0.2)
    tracks['fall_arm_wipe.opacity'] = [
        [RAISE[0], 0.0], [round(RAISE[0] + 0.08, 4), 1.0, 'linear'],
        [round(LOWER[1] - 0.08, 4), 1.0, 'step'], [LOWER[1], 0.0, 'linear'],
    ]

    # Shadow widens smoothly as she sits on the floor
    tracks['shadow.scale'] = keys(lambda t: 1.0 + 0.45 * max(0.0, drop(t)) / SEAT, tolerance=0.005)
    tracks['shadow.x'] = keys(lambda t: 35.0 * max(0.0, drop(t)) / SEAT)

    motion = {
        'format': 'pkp-action/1',
        'id': 'fall',
        'characterId': 'chunhyang',
        'label': '꽈당',
        'description': '깜짝 놀라 폭 주저앉고, 울먹이며 눈물을 닦다가 수줍게 웃으며 일어나기',
        'duration': END,
        'states': {'T1': T1, 'T2': T2, 'T1R': round(RISE + STAND + OPEN, 3)},
        'floor': FLOOR,
        'keep': list(IDLE_LAYERS),
        'windows': windows,
        'parts': parts,
        'tracks': tracks,
    }
    (OUT / 'motion.json').write_text(json.dumps(motion, ensure_ascii=False, indent=2) + '\n')
    print(f'Built chunhyang/fall (v2): {len(parts)} parts, {sum(f.stat().st_size for f in images.glob("*.png")) // 1024} KB')
    print(f'Windows: down_crouch={down_crouch}, down_seat={down_seat}, up_crouch={up_crouch}, up_stand={up_stand}, END={END}')
