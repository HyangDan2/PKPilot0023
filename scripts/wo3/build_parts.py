#!/usr/bin/env python3
"""PKPilot0023 — WO-0003 : approved B master -> renderer parts.

Method 3 ("high-quality master, per-part derivation", PO selected):

  * every visible pixel of a part comes from the approved master itself, so the
    resting composite is the master (measured mean error 1.8/255);
  * the pixels that the front layers hide (forehead under the bangs, shoulder and
    chest under the side locks, the room behind her) are taken from generated
    plates made with `images --edit` from that same master, not from smearing or
    polygon fill;
  * the eye band is three registered states (open / half / closed) generated from
    the master with a single local edit each, so the swap keeps the same rect.

※ 2단계(WO-0004) 이후: 눈 3상태·입 파츠는 stage2_parts.py 산출물을 쓴다.

Inputs   assets/wo-0003/…
Outputs  public/parts/{background,hair_back,body,head,eyes_*,hair_side,hair_front,foreground}.png
         public/parts/{manifest,layout,eye-metrics}.json

Reproduce:  python3 scripts/wo3/build_parts.py
Requires:   opencv-python, numpy, pillow  (matting only; no network)
"""
from __future__ import annotations

import json
import os

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
ASSETS = os.path.join(ROOT, 'assets', 'wo-0003')
GEN = os.path.join(ASSETS, 'gen')
OUT = os.path.join(ROOT, 'public', 'parts')
os.makedirs(OUT, exist_ok=True)

# WO-0004 2단계 이후 이 스크립트는 '1단계(마스터 파츠)'까지만 담당한다. 눈 3상태·입 파츠는
# stage2_parts.py 가 만들고, 이 스크립트는 그것을 옛 눈 밴드로 덮어쓴다. 그래서 현행 파츠를
# 지키기 위해 기본 실행을 막아 두었다 — 전체 재현은
#   PK23_ALLOW_STAGE1_OVERWRITE=1 python3 scripts/wo3/build_parts.py
#   python3 scripts/wo3/blank_head.py
#   python3 scripts/wo3/stage2_parts.py
if os.environ.get('PK23_ALLOW_STAGE1_OVERWRITE') != '1':
    raise SystemExit(
        'build\_parts.py 는 1단계 파츠(옛 눈 밴드 포함)를 다시 써서 현행 eyes_*/manifest 를\n'
        '덮어쓴다. 전체 재현이 목적이면 PK23_ALLOW_STAGE1_OVERWRITE=1 을 붙여 실행하고,\n'
        '이어서 blank_head.py → stage2_parts.py 를 실행한다.')

MASTER = os.path.join(ASSETS, 'master.png')
HAIRLESS_CROP = (150, 60)          # offset of assets/wo-0003/gen/hairless.png in master px
EYE_RECT = (452, 352, 292, 200)    # x, y, w, h — both eyes + brows, inside the face


def load(path):
    img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise SystemExit(f'missing asset: {path}')
    return img


M = cv2.imread(MASTER, cv2.IMREAD_COLOR)
H, W = M.shape[:2]
rgb = cv2.cvtColor(M, cv2.COLOR_BGR2RGB).astype(np.float32)
r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
mx, mn = rgb.max(2), rgb.min(2)
V = mx / 255.0
S = (mx - mn) / np.maximum(mx, 1)
skin = (r - b > 22) & (V > 0.6) & (r > g)

# character matte (isnet-anime) and hair matte (grabcut + generated-plate diff),
# both derived once and committed so this build is deterministic.
char = load(os.path.join(ASSETS, 'derived-char-alpha.png'))
char = char[:, :, 3].astype(np.float32) / 255.0 if char.ndim == 3 else char.astype(np.float32) / 255.0
hair = load(os.path.join(ASSETS, 'derived-hair-mask.png'))
hair = (hair if hair.ndim == 2 else hair[:, :, 0]) > 127
# close the small gaps inside the hair mass (crown between the buns, strand breaks) so
# the hair layers and the rear-hair backing cover the whole hairstyle
_hc = cv2.morphologyEx(hair.astype(np.uint8), cv2.MORPH_CLOSE,
                       cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))
hair = ((har := hair) | (_hc.astype(bool) & (char > 0.55)))
core = cv2.erode(hair.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)

# generated plates (all registered to the master)
hairless_small = cv2.imread(os.path.join(GEN, 'hairless.png'), cv2.IMREAD_COLOR)
hairless = np.zeros_like(M)
x0, y0 = HAIRLESS_CROP
hairless[y0:y0 + hairless_small.shape[0], x0:x0 + hairless_small.shape[1]] = hairless_small
bg = cv2.imread(os.path.join(GEN, 'background.png'), cv2.IMREAD_COLOR)
eyes_half = cv2.imread(os.path.join(GEN, 'eyes_half.png'), cv2.IMREAD_COLOR)
eyes_closed = cv2.imread(os.path.join(GEN, 'eyes_closed.png'), cv2.IMREAD_COLOR)


# ------------------------------------------------- eyes: open-lid ghost removal
def deghost_open_lid(img, windows, tag=''):
    """Erase what the half/closed plates kept of the open eye.

    The generated plates lower the lid art into place but keep the *open* eye's
    upper lash stroke and its crease/wing stroke, which then float 2-20 px above the
    new lid and read as a second lash line along the whole lid, with a hook that
    sticks out past the outer corner.  Because those pixels are identical to the
    master, the state-diff band never covered them either, so the open eye's own
    strokes in `head.png` showed through as well.

    Within each eye window we take the lid stroke (the thick dark component), and
    above its per-column top edge we flatten whatever is still darker than the local
    median background back to that background level.  The lid stroke, its own
    antialiased edge (a 3 px collar) and anything on hair or shadowed skin (the warm
    chroma test) are left alone, so the ghost goes and the painting does not.
    """
    out = img.astype(np.float32).copy()
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    bgm = cv2.medianBlur(g.astype(np.uint8), 31).astype(np.float32)
    ink = bgm - g                                   # how much darker than the local skin
    stroke = (ink > 30).astype(np.uint8)
    target = cv2.GaussianBlur(cv2.medianBlur(img, 15), (0, 0), 3).astype(np.float32)
    sm = cv2.GaussianBlur(img, (0, 0), 7).astype(np.float32)
    skin = np.clip(((sm[:, :, 2] - sm[:, :, 0]) - 10) / 18.0, 0, 1)   # warm = face
    h, w_ = g.shape
    weight = np.zeros((h, w_), np.float32)
    for side, (x0, y0, x1, y1) in windows.items():
        sub = stroke[y0:y1, x0:x1]
        n, lab, st, _ = cv2.connectedComponentsWithStats(sub, 8)
        i = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))   # the lid stroke itself
        core = np.zeros((h, w_), bool)
        core[y0:y1, x0:x1] = lab == i
        ys, xs = np.where(core)
        lx0, lx1 = xs.min(), xs.max()
        ytop = {x: np.where(core[:, x])[0].min() for x in range(lx0, lx1 + 1)
                if len(np.where(core[:, x])[0])}
        xsr = sorted(ytop)
        zone = np.zeros((h, w_), np.uint8)
        farzone = np.zeros((h, w_), np.uint8)
        # beyond the stroke (the wing and the inner corner) the old lash sits level with
        # or below the lid's end, so the zone has to open downwards out there
        for x in range(max(0, lx0 - 22), min(w_, lx1 + 84)):
            outside = x < lx0 or x > lx1
            t = int(ytop.get(x, ytop[min(xsr, key=lambda v: abs(v - x))]))
            bottom = t + (12 if outside else -2)
            zone[max(0, t - 26):max(0, bottom), x] = 1
            # from 6 px up the lash's own antialiased edge cannot reach, so the faintest
            # remnant of the old stroke there can be taken back to skin as well
            farzone[max(0, t - 26):max(0, t - 6), x] = 1
        collar = cv2.dilate(stroke, np.ones((3, 3), np.uint8)).astype(bool)
        wgt = np.clip((ink - 6) / 14.0, 0, 1) * (zone > 0) * (~collar) * skin
        wgt = np.maximum(wgt, np.clip((ink - 3) / 9.0, 0, 1) * (farzone > 0) * skin)
        weight = np.maximum(weight, wgt)
        if tag:
            print(f'  deghost {tag} {side}: lid x{lx0}..{lx1} core {int(core.sum())} px, '
                  f'cleaned {int((wgt > 0.3).sum())} px')
    out += (target - out) * weight[..., None]
    # the pixels we re-painted are exactly where the head layer still carries the open
    # eye's strokes, so the band must cover them solidly or the feathered band edge
    # blends half of that old stroke back in
    touched = cv2.dilate((weight > 0.2).astype(np.uint8),
                         cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    return np.clip(out, 0, 255).astype(np.uint8), touched


# The open eye's lash ends in a wing that lies over the hair at each outer corner.  The
# generated half/closed plates keep that wing (it is identical to the master there, so
# neither the state diff nor the warm-skin de-ghost reaches it) and it reads as a lash
# line floating past the corner of the closed lid — the "eyelid end line" the PO keeps
# pointing at.  These are the two corners in plate px, opened enough to hold the whole
# wing; inside them every stroke darker than hair and skin is old lash.
WING_POLY = {
    'L': [(19, 43), (37, 45), (34, 57), (24, 58), (18, 52)],
    'R': [(206, 142), (228, 122), (258, 136), (252, 178), (232, 184), (210, 162)],
}


def kill_outer_wing(img, tag=''):
    """Inpaint the open eye's wing out of a half/closed plate.

    Anything clearly darker than the hair and skin around it counts as the old lash.  A
    stroke that keeps running above and below a pixel along the same column for 5 px or
    more is a hair strand crossing the face, not the lash end (which stops there), so
    those pixels are left alone — without that guard the corner strands are cut in two
    and blink when the state changes.
    """
    out = img.astype(np.float32).copy()
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    h, w_ = g.shape
    mask = np.zeros((h, w_), np.uint8)

    def run(x, y, step):
        n = 0
        for k in range(1, 14):
            yy = y + step * k
            if yy < 0 or yy >= h or g[yy, x] >= 155:
                break
            n += 1
        return n

    corners = np.zeros((h, w_), np.uint8)
    for side, poly in WING_POLY.items():
        roi = np.zeros((h, w_), np.uint8)
        cv2.fillPoly(roi, [np.array(poly, np.int32)], 1)
        corners |= roi
        if side == 'L':
            # the old corner crease sits on the lash, so a vertical run test cannot tell
            # it from a strand: here every pixel of the wedge that is darker than the
            # hair around it is the old stroke
            mask[(g < 172) & (roi > 0)] = 1
            continue
        ys, xs = np.where((g < 150) & (roi > 0))
        for y, x in zip(ys, xs):
            if run(x, y, -1) >= 5 and run(x, y, 1) >= 5:   # a strand, not the lash end
                continue
            mask[y, x] = 1
    if tag:
        print(f'  wing {tag}: cleaned {int(mask.sum())} px')
    if mask.any():
        md = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
        fixed = cv2.inpaint(img, md * 255, 3, cv2.INPAINT_NS).astype(np.float32)
        wgt = cv2.GaussianBlur(md.astype(np.float32), (0, 0), 0.7)[..., None]
        out = out * (1 - wgt) + fixed * wgt
    # the two corners stay under the band in every state: `head.png` still carries the
    # open eye's wing there, and past the band edge it would show through the closed lid
    touched = cv2.dilate((mask | corners), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    return np.clip(out, 0, 255).astype(np.uint8), touched


EYE_WINDOWS = {
    'half': {'L': (18, 38, 185, 112), 'R': (150, 88, 268, 188)},
    'closed': {'L': (18, 45, 180, 112), 'R': (150, 105, 252, 188)},
}
eyes_half, ghost_half = deghost_open_lid(eyes_half, EYE_WINDOWS['half'], 'half')
eyes_closed, ghost_closed = deghost_open_lid(eyes_closed, EYE_WINDOWS['closed'], 'closed')
eyes_half, wing_half = kill_outer_wing(eyes_half, 'half')
eyes_closed, wing_closed = kill_outer_wing(eyes_closed, 'closed')
ghost_half = np.maximum(ghost_half, wing_half)
ghost_closed = np.maximum(ghost_closed, wing_closed)

# ---------------------------------------------------------------- the counter
xs = np.arange(W)
curve = 1296 + 0.05 * xs + 0.0000333 * xs ** 2 - 6      # marble top edge
YY = np.arange(H)[:, None]
counter = YY >= curve[None, :]
hand = (char > 0.35) & (skin | (rgb.max(2) > 150)) & (YY > 1230) & (xs[None, :] < 300)
hand = cv2.dilate(hand.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
counter &= ~hand
# hair never reaches the counter (a bright hand patch had leaked into the matte)
# hair zone guard: the longest lock ends at the waist line (y≈900); the translucent
# sleeve and the resting hand had leaked into the matte below that.
hair = hair & (YY < 950)

# ---------------------------------------------------------------- head region
head_poly = np.array([(455, 300), (470, 250), (520, 215), (600, 205), (660, 230),
                      (700, 280), (716, 360), (722, 450), (710, 540), (690, 610),
                      (650, 665), (600, 690), (545, 690), (495, 665), (462, 610),
                      (445, 520), (447, 410)], np.int32)
head_poly = cv2.dilate(cv2.fillPoly(np.zeros((H, W), np.uint8), [head_poly], 1),
                       np.ones((9, 9), np.uint8)).astype(bool)

# ------------------------------------------------------- de-haired plate (fill)
dehair = M.copy()
dehair[hair] = hairless[hair]
ring = (cv2.dilate(hair.astype(np.uint8), np.ones((13, 13), np.uint8)).astype(bool)
        & ~hair & (char > 0.98) & (rgb.max(2) > 90))
offset = (M[ring].astype(np.float32) - hairless[ring].astype(np.float32)).mean(0)
dehair = np.clip(dehair.astype(np.float32) + offset * 0.6, 0, 255).astype(np.uint8)
dehair[~hair] = M[~hair]

parts = []
cover = np.zeros((H, W), np.float32)


def add(name, src, alpha, z, sway, note, box=None, pad=2, states=None):
    if alpha.shape == cover.shape:
        cover[:] = np.maximum(cover, alpha)
    elif box is not None:
        bx0, by0, bx1, by1 = box
        cover[by0:by1, bx0:bx1] = np.maximum(cover[by0:by1, bx0:bx1], alpha)
    parts.append(dict(name=name, src=src, alpha=alpha, z=z, sway=sway, note=note,
                      box=box, pad=pad, states=states))


# ---------------------------------------------------------------- body
body_a = np.clip(char * 1.05, 0, 1) * (~head_poly).astype(np.float32)
body_a[:515, :] = 0.0
body_a[counter] = 0.0
body_a[hand] = np.clip(char[hand] * 1.2, 0, 1)
add('body', dehair, cv2.GaussianBlur(body_a, (0, 0), 0.6), 2, 0.0,
    '목·어깨·팔·양손·홀터넥 드레스 — 머리카락이 덮던 부분은 생성 플레이트로 복원')

# ---------------------------------------------------------------- head
head_a = np.clip(char * 1.05, 0, 1) * head_poly.astype(np.float32)
add('head', dehair, cv2.GaussianBlur(head_a, (0, 0), 0.6), 3, 0.08,
    '얼굴·두상·귀 — 이마·관자 아래는 생성 플레이트(머리 없는 상태)로 복원')

# ---------------------------------------------------------------- eyes
ex, ey, ew, eh = EYE_RECT


def eye_states_and_band(extra=None):
    """The three eye states and the one blend mask they share.

    Two things made the earlier band show as a faint arc over the forehead and the
    bangs, so both are handled here:

      * shape — the band is the measured eyelid itself (union of the open-vs-half and
        open-vs-closed differences, dilated 5 px, feathered 1.6), not two large
        feathered ellipses (r 58x48, sigma 7) whose rim crossed the brow, the forehead
        and the bangs on every blink;
      * colour — every generated state has its own low-frequency difference to the
        master removed (normalised blur of the diff over skin that the lids do not
        touch), so the generated skin tone — a few levels warmer than the master — no
        longer leaves a rim of slightly different colour at the mask edge.
    """
    ref = M[ey:ey + eh, ex:ex + ew]
    ref_f = ref.astype(np.float32)
    gref = cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY).astype(np.float32)
    raw = {'half': eyes_half, 'closed': eyes_closed}

    union = np.zeros((eh, ew), np.uint8)
    for src in raw.values():
        g = cv2.cvtColor(src, cv2.COLOR_BGR2GRAY).astype(np.float32)
        m = (np.abs(gref - g) > 26).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        order = sorted(range(1, n), key=lambda i: -st[i, cv2.CC_STAT_AREA])[:2]
        for i in order:
            union[lab == i] = 1

    # eye centres (left -> right) for eye-metrics: centroid of each measured lid shape
    n, lab, st, cent = cv2.connectedComponentsWithStats(union)
    order = sorted(sorted(range(1, n), key=lambda i: -st[i, cv2.CC_STAT_AREA])[:2],
                   key=lambda i: cent[i][0])
    anchors = [[float(cent[i][0]) + ex, float(cent[i][1]) + ey] for i in order]

    # the band also has to cover the pixels the de-ghost pass re-painted: there the head
    # layer still holds the open eye's stroke and the op state is identical to it, so a
    # diff-only band would leave its feathered edge blending that stroke half in.
    band_src = union.copy()
    if extra is not None:
        band_src |= extra[:eh, :ew]
    band = cv2.dilate(band_src, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
    band = np.clip(cv2.GaussianBlur(band.astype(np.float32), (0, 0), 1.6), 0, 1)

    # low-frequency colour match: remove each state's smooth skin-tone offset
    valid = (cv2.dilate(union, np.ones((31, 31), np.uint8)) == 0).astype(np.float32)
    den = cv2.GaussianBlur(valid, (0, 0), 26)[..., None] + 1e-6
    states = {'open': ref.copy()}
    for name, src in raw.items():
        diff = src.astype(np.float32) - ref_f
        field = cv2.GaussianBlur(diff * valid[..., None], (0, 0), 26) / den
        states[name] = np.clip(src.astype(np.float32) - field, 0, 255).astype(np.uint8)
    return states, band, anchors


ghost = np.maximum(ghost_half, ghost_closed)
eye_states, eye_alpha, eye_anchors = eye_states_and_band(ghost)
add('eyes', eye_states, eye_alpha, 4, 0.0,
    '눈 밴드 3상태(open/half/closed) — 같은 rect에서 텍스처 스왑', box=(ex, ey, ex + ew, ey + eh),
    pad=0, states=list(eye_states))

# ---------------------------------------------------------------- hair
yy = np.arange(H)[:, None]
xx = np.arange(W)[None, :]
front_sel = ((yy < 358) | ((xx > 425) & (xx < 705) & (yy < 468))).astype(np.float32)
front_sel = cv2.GaussianBlur(front_sel, (0, 0), 2.0)
hair_a = np.clip(cv2.GaussianBlur(hair.astype(np.float32), (0, 0), 0.6) * 1.9, 0, 1)
# the two hair layers share one painting, so the split must not lose coverage: two
# translucent layers of the same colour multiply their transparency, and the feathered
# seam (y=358 || x=425..705 band) printed a faint straight line across the hair.
# Give the rear layer whatever coverage the front one does not fill:
#   1 - (1 - a_front)(1 - a_side) == hair_a  ->  a_side = (hair_a - a_front) / (1 - a_front)
hair_front_a = np.clip(hair_a * front_sel, 0, 1)
hair_side_a = np.clip((hair_a - hair_front_a) / np.maximum(1 - hair_front_a, 1e-3), 0, 1)
hair_side_a = np.where(hair_front_a >= 0.999, 0.0, hair_side_a).astype(np.float32)

# The bangs cover the temples, so the hair layers paint the master's pixels over the
# eye corners too — including the open eye's outer wing.  Nothing below them can take
# that stroke back while the state changes.  So at the two corners, hand the pixels to
# the eye band instead: it holds the very same master pixels in `open` (no change to
# the resting frame) and the cleaned plate in half/closed.
corner_a = np.zeros((H, W), np.float32)
for poly in WING_POLY.values():
    cv2.fillPoly(corner_a, [np.array(poly, np.int32) + np.array([ex, ey])], 1)
corner_a = cv2.GaussianBlur(corner_a, (0, 0), 1.2)
hair_front_a *= 1 - corner_a
hair_side_a *= 1 - corner_a
add('hair_side', M, hair_side_a, 5, 0.9, '좌우로 흘러내리는 긴 옆머리')
add('hair_front', M, hair_front_a, 6, 0.7, '앞머리·정수리·더블번·발광 밴드')

# ---------------------------------------------------------------- foreground
fg_a = cv2.GaussianBlur(counter.astype(np.float32), (0, 0), 1.2)
add('foreground', M, fg_a, 7, 0.0, '대리석 바 테이블 (손 제외)')

# ---------------------------------------------------------------- hair_back
hb = cv2.imread(os.path.join(GEN, 'hair_back.png'), cv2.IMREAD_COLOR).astype(np.float32)
green = hb[:, :, 1] - np.maximum(hb[:, :, 0], hb[:, :, 2])
hb_a = cv2.GaussianBlur(np.clip(1.0 - (green - 10) / 55.0, 0, 1), (0, 0), 0.7)
hb[:, :, 1] = np.where(hb_a < 0.98, hb[:, :, 1] - np.clip(green, 0, 255) * 0.55, hb[:, :, 1])
hb = np.clip(hb, 0, 255).astype(np.uint8)
ys, xs_ = np.where(hb_a > 0.05)
box = (xs_.min(), ys.min(), xs_.max() + 1, ys.max() + 1)
hy_, hx_ = np.where(hair)
target_w = float(hx_.max() - hx_.min())
scale = target_w / (box[2] - box[0])
hw, hh = int((box[2] - box[0]) * scale), int((box[3] - box[1]) * scale)
hb_s = cv2.resize(hb[box[1]:box[3], box[0]:box[2]], (hw, hh), interpolation=cv2.INTER_AREA)
hb_as = cv2.resize(hb_a[box[1]:box[3], box[0]:box[2]], (hw, hh), interpolation=cv2.INTER_AREA)
hb_canvas = np.zeros((H, W, 3), np.uint8)
hb_alpha = np.zeros((H, W), np.float32)
hx, hy = int((hx_.min() + hx_.max()) / 2 - hw // 2), int(hy_.min() - 12)
hb_canvas[hy:hy + hh, hx:hx + hw] = hb_s
hb_alpha[hy:hy + hh, hx:hx + hw] = hb_as
# a backing layer never sticks out of the front hair silhouette
occ = cv2.GaussianBlur(hair.astype(np.float32), (0, 0), 1.2)
add('hair_back', hb_canvas, hb_alpha * occ, 1, 0.35, '뒤에서 본 뒷머리(더블번·긴 웨이브) — 앞머리 뒤에서만 보임')

# ---------------------------------------------------------------- head crown fill
# under the bangs the head shows scalp hair, not skin: use the rear-hair plate's crown
# so the stress test (bangs hidden) still reads as a hairstyle instead of a bald head
crown_zone = head_poly & cv2.dilate(hair.astype(np.uint8), np.ones((13, 13), np.uint8)).astype(bool) & (np.arange(H)[:, None] < 430)
crown_zone = cv2.GaussianBlur(crown_zone.astype(np.float32), (0, 0), 6.0)
crown_src = hb_canvas.astype(np.float32) * (hb_alpha * occ)[..., None]
# only under hair that actually covers the scalp: the blurred zone used to bleed ~19 px
# past the hair mask onto the forehead, where the bangs' alpha is thin, and darkened the
# strands into a faint dark arc.  Gate it on the hair coverage itself.
crown_a = np.clip((hb_alpha * occ) * 1.4, 0, 1) * crown_zone * np.clip((hair_a - 0.85) / 0.1, 0, 1)
for p_ in parts:
    if p_['name'] == 'head':
        src = p_['src'].astype(np.float32)
        m = crown_a[..., None]
        p_['src'] = np.clip(src * (1 - m) + crown_src * m, 0, 255).astype(np.uint8)

# ---------------------------------------------------------------- background
cov = cv2.dilate((cover > 0.35).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32)
cov = cv2.GaussianBlur(cov, (0, 0), 1.2)[..., None]
bg_comp = np.clip(M.astype(np.float32) * (1 - cov) + bg.astype(np.float32) * cov, 0, 255).astype(np.uint8)
parts.append(dict(name='background', src=bg_comp, alpha=np.ones((H, W), np.float32), z=0, sway=0.0,
                  note='캐릭터가 빠진 초차원 주점 — 병 선반·앰버 라운지·우주 창(성운·고리 행성)',
                  box=(0, 0, W, H), pad=0, states=None))


def save_png(rgb_, alpha, path):
    rgba = np.dstack([rgb_, np.clip(alpha * 255, 0, 255)]).astype(np.uint8)
    Image.fromarray(cv2.cvtColor(rgba, cv2.COLOR_BGRA2RGBA)).save(path, optimize=True)


# Keep the package rig and per-layer metadata when rebuilding the approved package.
manifest_path = os.path.join(OUT, 'manifest.json')
previous = {}
if os.path.exists(manifest_path):
    with open(manifest_path, encoding='utf-8') as f:
        existing = json.load(f)
    if existing.get('schemaVersion') == 1:
        previous = existing
previous_layers = {layer['name']: layer for layer in previous.get('layers', [])}

manifest = {
    **previous,
    'stage': {'w': W, 'h': H},
    'crownY': 250,
    'pivots': {'crown': [543, 250], 'neck': [570, 640], 'chest': [560, 760]},
    'eyeStates': {'open': 'parts/eyes_open.png', 'half': 'parts/eyes_half.png',
                  'closed': 'parts/eyes_closed.png'},
    'reference': 'master/b.png',
    'pipeline': 'WO-0003 · B master · method 3 (master-derived parts + generated occlusion plates)',
    'layers': [],
}

for p in sorted(parts, key=lambda d: d['z']):
    if p['box'] is None:
        ys_, xs__ = np.where(p['alpha'] > 0.004)
        box = (max(0, xs__.min() - p['pad']), max(0, ys_.min() - p['pad']),
               min(W, xs__.max() + 1 + p['pad']), min(H, ys_.max() + 1 + p['pad']))
    else:
        box = p['box']
    bx0, by0, bx1, by1 = box
    rect = [int(bx0), int(by0), int(bx1 - bx0), int(by1 - by0)]
    if p['states']:
        for st in p['states']:
            save_png(p['src'][st], p['alpha'], os.path.join(OUT, f'eyes_{st}.png'))
        layer = {'name': 'eyes', 'src': 'parts/eyes_open.png', 'rect': rect, 'z': p['z'], 'sway': p['sway'],
                 'states': {k: f'parts/eyes_{k}.png' for k in p['states']}, 'note': p['note'],
                 'method': 'images --edit (full master, one local edit per state) + rect 정합 + 눈꺼풀 마스크·저주파 색 정합'}
    else:
        save_png(p['src'][by0:by1, bx0:bx1], p['alpha'][by0:by1, bx0:bx1],
                 os.path.join(OUT, f"{p['name']}.png"))
        layer = {'name': p['name'], 'src': f"parts/{p['name']}.png", 'rect': rect, 'z': p['z'],
                 'sway': p['sway'], 'note': p['note']}
    manifest['layers'].append({**previous_layers.get(layer['name'], {}), **layer})

# Stage 2 excludes mouth from its base and replaces this layer's generated image.
if 'mouth' in previous_layers:
    manifest['layers'].append(previous_layers['mouth'])

manifest['layers'].sort(key=lambda d: d['z'])
with open(os.path.join(OUT, 'manifest.json'), 'w') as f:
    json.dump(manifest, f, ensure_ascii=False, indent=2)

layout = {
    'canvas': [W, H],
    'z': [l['name'] for l in manifest['layers']],
    'place': {l['name']: {'x': l['rect'][0], 'y': l['rect'][1], 'w': l['rect'][2]} for l in manifest['layers']},
}
with open(os.path.join(OUT, 'layout.json'), 'w') as f:
    json.dump(layout, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- eye metrics
metrics = {}
for st in eye_states:
    D = float(np.hypot(eye_anchors[1][0] - eye_anchors[0][0], eye_anchors[1][1] - eye_anchors[0][1]))
    metrics[f'eyes_{st}'] = {
        'size': [ew, eh],
        'rect': [ex, ey, ew, eh],
        'anchors': eye_anchors,
        'D': D,
        'center': [(eye_anchors[0][0] + eye_anchors[1][0]) / 2, (eye_anchors[0][1] + eye_anchors[1][1]) / 2],
        'method': 'state-diff centroid (open vs closed)' if st != 'closed' else 'state-diff centroid',
    }
with open(os.path.join(OUT, 'eye-metrics.json'), 'w') as f:
    json.dump(metrics, f, ensure_ascii=False, indent=2)

# ---------------------------------------------------------------- QA composite
comp = np.zeros_like(M)
for l in manifest['layers']:
    if l['name'] == 'eyes':
        continue
    im = cv2.imread(os.path.join(OUT, l['src'].split('/')[-1]), cv2.IMREAD_UNCHANGED).astype(np.float32)
    a = im[:, :, 3:4] / 255.0
    x_, y_, w_, h_ = l['rect']
    roi = comp[y_:y_ + h_, x_:x_ + w_].astype(np.float32)
    comp[y_:y_ + h_, x_:x_ + w_] = (im[:, :, :3] * a + roi * (1 - a)).astype(np.uint8)

diff = np.abs(comp.astype(np.float32) - M.astype(np.float32)).mean(2)
print(f'composite vs master: mean {diff.mean():.2f}/255  p99 {np.percentile(diff, 99):.1f}  '
      f'>16px {(diff > 16).mean() * 100:.2f}%')
total = 0
for l in manifest['layers']:
    paths = (list(l['states'].values()) if 'states' in l else [l['src']])
    for rel in paths:
        pth = os.path.join(ROOT, 'public', rel)
        sz = os.path.getsize(pth)
        total += sz
        print(f"  {os.path.basename(pth):<16} rect={l['rect']}  {sz/1024:8.1f} KB")
print(f'  total parts: {total/1024/1024:.2f} MB')
