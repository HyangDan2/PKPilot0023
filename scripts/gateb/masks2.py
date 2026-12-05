"""Gate B — layer label map (v2) for the Dimensional Tavern rig.

Partition of the figure into: hair_back / body / head / eyes / hair_side /
hair_front / foreground, each with a small overlap (dilation) so motion never
opens a crack.  Pixels reserved for a layer drawn in front are restored by
inpainting from the layer's own pixels.
"""
import numpy as np, cv2, json
from PIL import Image

MASTER = '/workspace/downloads/pkpilot0023-gate-b/master-candidate.png'
OUT = 'scripts/gateb'

im = np.asarray(Image.open(MASTER).convert('RGB')).astype(np.float32)
H, W = im.shape[:2]
B, G = im[..., 2], im[..., 1]
cg = B - G
hsv = cv2.cvtColor(im.astype(np.uint8), cv2.COLOR_RGB2HSV)
h, s, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)


def poly(pts, shape=(H, W)):
    m = np.zeros(shape, np.uint8)
    cv2.fillPoly(m, [np.array(pts, np.int32)], 255)
    return m > 0


def clean(mask, min_area=400, close=3, fill=False):
    m = (mask > 0).astype(np.uint8) * 255
    if close:
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((close, close), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    out = np.zeros_like(m)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] >= min_area:
            out[lab == i] = 255
    if fill:
        ff = out.copy()
        cv2.floodFill(ff, np.zeros((H + 2, W + 2), np.uint8), (0, 0), 255)
        out = out | cv2.bitwise_not(ff)
    return out > 0


def grow(m, px, shape=None):
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (px * 2 + 1, px * 2 + 1))
    return cv2.dilate(m.astype(np.uint8), k).astype(bool)


def shrink(m, px):
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (px * 2 + 1, px * 2 + 1))
    return cv2.erode(m.astype(np.uint8), k).astype(bool)


# ------------------------------------------------------------------ zones
head_zone = poly([(300, 120), (360, 60), (460, 38), (560, 45), (660, 78), (750, 118),
                  (820, 160), (866, 220), (874, 310), (852, 400), (812, 480), (760, 560),
                  (706, 620), (660, 600), (610, 575), (550, 585), (490, 590), (446, 566),
                  (424, 520), (392, 452), (352, 360), (318, 250)])
fringe_zone = poly([(452, 258), (520, 240), (600, 248), (672, 278), (716, 330), (722, 400),
                    (700, 470), (660, 520), (600, 545), (540, 540), (500, 500), (468, 440),
                    (448, 360)])
side_left_zone = poly([(222, 300), (462, 280), (470, 1160), (215, 1160)])
side_right_zone = poly([(656, 286), (800, 240), (868, 300), (900, 400), (924, 500),
                        (934, 620), (928, 720), (916, 820), (898, 930), (868, 1030),
                        (840, 1060), (656, 1060)])
hair_zone = head_zone | fringe_zone | side_left_zone | side_right_zone

face_zone = poly([(430, 300), (560, 296), (660, 330), (700, 400), (704, 500), (672, 570),
                  (620, 640), (560, 690), (500, 660), (460, 600), (432, 520), (424, 400)])

# ------------------------------------------------------------------ hair
# the fringe is painted thin and semi-transparent over warm skin: there the
# lavender channel difference is small, so a much lower threshold applies
soft_hair_zone = (fringe_zone | side_left_zone | side_right_zone) & face_zone | fringe_zone
hair_seed = (((cg > 13) & (v > 45)) | ((cg > -2) & (v > 85) & soft_hair_zone)) & hair_zone
# over the nebula window the background is violet as well: there only bright strands count
wind = (np.arange(W)[None, :] > 862) & (np.arange(H)[:, None] < 800)
hair_seed = hair_seed & (~wind | (v > 95))
hair_bin = clean(hair_seed, 220, 3, fill=False)
_enclosed = cv2.bitwise_not(cv2.bitwise_not(hair_bin.astype(np.uint8)) * 0)  # placeholder
_ff = hair_bin.astype(np.uint8).copy()
cv2.floodFill(_ff, np.zeros((H + 2, W + 2), np.uint8), (0, 0), 2)
_holes = (_ff == 1)
_n, _lab, _st, _ = cv2.connectedComponentsWithStats(_holes.astype(np.uint8), 8)
_fill = np.zeros_like(hair_bin)
for _i in range(1, _n):
    _m = _lab == _i
    if _m.sum() > 6000:
        continue
    if float(cg[_m].mean()) > -12 or float(v[_m].mean()) < 85:   # purple or dark shadow -> hair
        _fill |= _m
hair_bin = hair_bin | _fill
# soft alpha: chroma ramp on the silhouette, solid inside
ramp = np.clip((cg - 4.0) / 14.0, 0.0, 1.0)
inside = shrink(hair_bin, 2)
near = grow(hair_bin, 5)
hair_soft = np.where(inside, 1.0, np.where(near & hair_zone & (ramp > 0.15), ramp, 0.0))
hair_soft = np.clip(cv2.GaussianBlur(hair_soft.astype(np.float32), (0, 0), 0.6), 0, 1)
hair_bin = hair_soft > 0.4

# ------------------------------------------------------------------ skin
skin = ((h <= 26) & (s >= 40) & (s <= 220) & (v >= 110)) & ~grow(hair_bin, 1)
face_skin = clean(skin & face_zone, 2500, 3, fill=True)
face_skin = clean(face_skin | (face_zone & ~hair_bin & (cg < 0)), 2500, 3, fill=True)

# ------------------------------------------------------------------ hands
hand_l = poly([(412, 1050), (428, 1010), (456, 992), (492, 990), (520, 1004), (544, 1032),
               (562, 1070), (572, 1110), (566, 1148), (534, 1168), (480, 1168), (446, 1150),
               (422, 1112)])
hand_r = poly([(742, 1014), (780, 992), (836, 986), (886, 1000), (916, 1032), (924, 1082),
               (912, 1128), (880, 1162), (826, 1174), (786, 1162), (756, 1130), (744, 1072)])
fingers = poly([(556, 1020), (566, 976), (592, 952), (636, 940), (682, 944), (722, 964),
                (752, 998), (764, 1042), (758, 1080), (734, 1100), (700, 1092), (666, 1066),
                (632, 1062), (600, 1078), (572, 1076)])
hands_zone = hand_l | hand_r
hands = clean(skin & hands_zone, 1500, 5, fill=True)
hands = clean(hands | (hands_zone & shrink(hands_zone, 6) & skin), 1200, 5, fill=True)
hands = grow(hands, 2)

# ------------------------------------------------------------------ body
phones = poly([(470, 596), (560, 588), (640, 596), (720, 600), (782, 618), (804, 668),
               (790, 744), (740, 772), (690, 760), (660, 720), (620, 700), (560, 696),
               (516, 706), (486, 748), (452, 762), (424, 726), (424, 660)])
torso_poly = poly([(470, 548), (700, 545), (850, 600), (930, 700), (975, 850),
                   (1000, 1000), (1030, 1120), (1000, 1175), (760, 1200), (500, 1195),
                   (380, 1175), (300, 1150), (205, 1080), (190, 970), (205, 850),
                   (240, 720), (330, 620), (420, 570)])

x0, y0, x1, y1 = 200, 540, 1030, 1200
gc = np.full((H, W), cv2.GC_BGD, np.uint8)
gc[y0:y1, x0:x1] = cv2.GC_PR_FGD
for cx, cy, r in [(640, 800, 130), (560, 600, 30), (300, 900, 45), (900, 900, 45),
                  (470, 1100, 45), (860, 1100, 45), (700, 1000, 60)]:
    cv2.circle(gc, (cx, cy), r, cv2.GC_FGD, -1)
gc[540:585, 200:1030] = cv2.GC_BGD
bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
cv2.grabCut(cv2.cvtColor(im.astype(np.uint8), cv2.COLOR_RGB2BGR), gc, None, bgd, fgd, 6,
            cv2.GC_INIT_WITH_MASK)
body_sil = (gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD)
body = clean((body_sil & torso_poly) | hands, 4000, 5, fill=True)
body = clean((body & ~head_zone) | hands, 3000, 3, fill=True)


# ------------------------------------------------------------------ foreground
_counter = [(0, 1150), (110, 1146), (240, 1138), (380, 1130), (500, 1132), (620, 1128),
            (720, 1118), (820, 1116), (920, 1092), (1020, 1070), (1122, 1052)]
counter_region = np.zeros((H, W), np.uint8)
cv2.fillPoly(counter_region, [np.array(_counter + [(W, H), (0, H)], np.int32)], 255)
counter_region = counter_region > 0

glass = poly([(562, 940), (600, 926), (668, 924), (712, 940), (724, 1000), (722, 1080),
              (708, 1132), (660, 1150), (606, 1146), (572, 1120), (560, 1050)])
bottle = poly([(985, 940), (1000, 900), (1030, 878), (1080, 872), (1112, 890), (1122, 940),
               (1122, 1120), (985, 1120)])
flower = poly([(0, 1088), (90, 1096), (180, 1112), (228, 1160), (238, 1260), (210, 1350),
               (120, 1402), (0, 1402)])
coaster = poly([(650, 1220), (760, 1210), (860, 1230), (890, 1270), (870, 1310), (760, 1330),
                (670, 1315), (640, 1270)])
fg = clean(counter_region | glass | bottle | flower | coaster, 800, 3)
fg = fg & ~grow(hands, 1)                    # hands rest in front of the counter
fg = fg & ~poly([(0, 0), (W, 0), (W, 1040), (0, 1050)]) & ~poly([(0, 0), (240, 0), (240, 1080), (0, 1080)])

# ------------------------------------------------------------------ hair split
hair_front = hair_bin & fringe_zone & ~face_skin
hair_side = hair_bin & (side_left_zone | side_right_zone) & ~hair_front & ~face_skin
hair_head = hair_bin & ~hair_front & ~hair_side
hair_head = clean(hair_head, 500, 3)
head = clean(face_skin | hair_head | (hair_bin & head_zone & ~hair_front & ~hair_side), 600, 3)
head = clean((head & ~phones) | (face_skin & ~phones), 600, 3)

# ------------------------------------------------------------------ eyes
eye_l = poly([(478, 336), (508, 322), (548, 322), (574, 334), (584, 352), (576, 372),
              (552, 384), (516, 382), (488, 370), (474, 352)])
eye_r = poly([(618, 392), (648, 378), (684, 382), (708, 398), (712, 418), (698, 438),
              (670, 448), (638, 440), (620, 420), (612, 404)])
eyes = clean((eye_l | eye_r) & ~grow(hair_front, 1), 200, 3, fill=True)

# ------------------------------------------------------------------ hair_back (behind the body)
hb = np.zeros((H, W), bool)
for yy in range(520, 1175):
    xs = np.where(hair_bin[yy] | hair_side[yy])[0]
    if len(xs) < 3:
        continue
    lo, hi = int(xs.min()), int(xs.max())
    if hi - lo < 40:
        continue
    hb[yy, lo:hi + 1] = True
hb &= (np.arange(H)[:, None] >= 500)
hb = clean(hb & ~head & ~hair_front & ~hair_side, 4000, 5, fill=True)
hair_back = hb | (hair_side & (np.arange(H)[:, None] > 900))

np.savez(f'{OUT}/masks2.npz', head=head, face=face_skin, face_zone=face_zone, phones=phones, torso_poly=torso_poly,
         fringe_zone=fringe_zone, head_zone=head_zone, hair_head=hair_head,
         hair_front=hair_front, hair_side=hair_side, hair_soft=hair_soft, hair_bin=hair_bin,
         body=body, body_sil=body_sil, fg=fg, hands=hands, eyes=eyes, hair_back=hair_back,
         glass=glass, counter=counter_region)

# debug
over = im.copy()
for name, col in [('hair_back', (255, 140, 0)), ('body', (255, 70, 70)), ('head', (255, 210, 0)),
                  ('eyes', (255, 0, 255)), ('hair_side', (0, 150, 255)), ('hair_front', (0, 255, 120)),
                  ('fg', (0, 255, 255)), ('hands', (255, 255, 0))]:
    m = {'hair_back': hair_back, 'body': body, 'head': head & ~eyes, 'eyes': eyes,
         'hair_side': hair_side, 'hair_front': hair_front, 'fg': fg, 'hands': hands}[name]
    over[m] = (0.3 * over[m] + 0.7 * np.array(col, np.float32))
Image.fromarray(over.astype(np.uint8)).save(f'{OUT}/debug_layers2.png')
print('ok', {k: float(v.mean()) for k, v in
             dict(hair_bin=hair_bin, body=body, head=head, fg=fg, hands=hands, eyes=eyes).items()})
