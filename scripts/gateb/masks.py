"""Gate B — build the layer label map for the Dimensional Tavern rig.

Everything is authored on the 1122x1402 master and later scaled to the 1639x2048
working master.  Pixels of the figure are partitioned into exactly one layer; a
small dilation lets neighbouring layers overlap so that motion never opens a crack.
"""
import numpy as np, cv2
from PIL import Image

MASTER = '/workspace/downloads/pkpilot0023-gate-b/master-candidate.png'
OUT = 'scripts/gateb'

im = np.asarray(Image.open(MASTER).convert('RGB')).astype(np.float32)
H, W = im.shape[:2]
B, G, R = im[..., 2], im[..., 1], im[..., 0]
cg = B - G                                   # lavender chroma: hair B>G, skin/amber R>B
hsv = cv2.cvtColor(im.astype(np.uint8), cv2.COLOR_RGB2HSV)
h, s, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)


def poly(pts):
    m = np.zeros((H, W), np.uint8)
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


# ---------------------------------------------------------------- zones
head_zone = poly([(300, 110), (380, 55), (520, 40), (640, 70), (740, 110), (820, 150),
                  (872, 225), (876, 320), (852, 420), (800, 520), (740, 600),
                  (700, 640), (650, 600), (600, 570), (540, 580), (480, 590),
                  (440, 560), (420, 500), (385, 430), (345, 330), (310, 220)])
fringe_zone = poly([(452, 250), (540, 232), (630, 250), (700, 292), (735, 380),
                    (712, 452), (668, 490), (604, 482), (536, 462), (482, 428),
                    (450, 372), (440, 300)])
side_left_zone = poly([(228, 290), (452, 290), (470, 1160), (218, 1160)])
side_right_zone = poly([(660, 290), (992, 290), (992, 1100), (660, 1100)])
hair_zone = head_zone | fringe_zone | side_left_zone | side_right_zone

torso_box = (200, 555, 995, 1185)

# counter back edge (left -> right)
_counter_pts = [(0, 1146), (120, 1138), (260, 1130), (400, 1122), (520, 1126),
                (650, 1122), (760, 1112), (860, 1114), (960, 1090), (1060, 1068), (1122, 1056)]
counter_region = np.zeros((H, W), np.uint8)
cv2.fillPoly(counter_region, [np.array(_counter_pts + [(W, H), (0, H)], np.int32)], 255)

glass_poly = poly([(700, 880), (760, 868), (830, 872), (878, 890), (892, 960),
                   (886, 1060), (872, 1118), (800, 1132), (730, 1130), (700, 1096),
                   (692, 1000)])
bottle_poly = poly([(1010, 880), (1090, 860), (1122, 880), (1122, 1122), (1010, 1122)])
flower_poly = poly([(0, 1096), (120, 1104), (215, 1140), (250, 1230), (225, 1330),
                    (120, 1402), (0, 1402)])

# ---------------------------------------------------------------- hair
hair_seed = (cg > 14) & hair_zone
hair_strong = clean(hair_seed, 250, 3)
# soft ramp so thin strands keep their antialiased edge
ramp = np.clip((cg - 5.0) / 13.0, 0.0, 1.0)
near = cv2.dilate(hair_strong.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
hair_soft = np.where(hair_strong, np.maximum(ramp, 0.65), np.where(near & hair_zone, ramp, 0.0))
hair_soft = cv2.GaussianBlur(hair_soft.astype(np.float32), (0, 0), 0.7)
hair_soft = np.clip(hair_soft, 0, 1)
hair_bin = hair_soft > 0.35

# ---------------------------------------------------------------- skin / face / hands
skin = ((h >= 2) & (h <= 24) & (s >= 45) & (s <= 215) & (v >= 115)) & ~(hair_bin)
face_skin = clean(skin & head_zone, 3000, 3, fill=True)
head_mask = clean(face_skin | (hair_bin & head_zone & ~fringe_zone & ~side_left_zone & ~side_right_zone), 800, 3)

# ---------------------------------------------------------------- body silhouette (GrabCut)
x0, y0, x1, y1 = torso_box
gc = np.full((H, W), cv2.GC_BGD, np.uint8)
gc[y0:y1, x0:x1] = cv2.GC_PR_FGD
gc[500:1200, 260:960] = cv2.GC_PR_FGD
for cx, cy, r in [(640, 800, 120), (560, 620, 40), (300, 900, 40), (900, 900, 40),
                  (600, 1080, 40), (820, 1080, 30)]:
    cv2.circle(gc, (cx, cy), r, cv2.GC_FGD, -1)
gc[555:600, 200:980] = cv2.GC_BGD          # strip of background above the shoulders
bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
cv2.grabCut(cv2.cvtColor(im.astype(np.uint8), cv2.COLOR_RGB2BGR), gc, None, bgd, fgd, 6, cv2.GC_INIT_WITH_MASK)
body_sil = (gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD)
body_sil = clean(body_sil & poly([(200, 560), (995, 545), (995, 1185), (200, 1185)]), 5000, 5, fill=True)

# ---------------------------------------------------------------- fingers / hands (in front of counter + glass)
hands = clean(face_skin & poly([(430, 960), (1020, 960), (1020, 1190), (430, 1190)]), 2000, 3, fill=True)
fingers = hands

# ---------------------------------------------------------------- foreground
fg = (counter_region > 0) | glass_poly | bottle_poly | flower_poly
fg = clean(fg, 1000, 3)
fg = fg & ~fingers
fg = fg & ~poly([(0, 0), (W, 0), (W, 1050), (0, 1060)]) & ~poly([(0, 0), (240, 0), (240, 1100), (0, 1100)])

# ---------------------------------------------------------------- hair split
hair_front = hair_bin & fringe_zone & ~face_skin
hair_side = hair_bin & (side_left_zone | side_right_zone) & ~face_skin & ~hair_front
hair_head = hair_bin & ~hair_front & ~hair_side
hair_head = clean(hair_head | (head_mask & ~face_skin & ~hair_front & ~hair_side), 500, 3, fill=False)

# ---------------------------------------------------------------- body
body = body_sil & ~head_mask & ~hair_bin & ~fg
body = clean(body, 5000, 5)

# ---------------------------------------------------------------- eyes
eye_l = poly([(466, 312), (500, 296), (552, 300), (588, 318), (594, 352), (584, 382),
              (552, 392), (508, 388), (478, 370), (462, 340)])
eye_r = poly([(612, 378), (644, 362), (688, 368), (714, 388), (712, 420), (690, 442),
              (652, 448), (622, 434), (608, 406)])
eyes = (eye_l | eye_r) & face_skin  # keep only the painted eye, not hair
eyes = clean(eyes, 300, 3)

np.savez(f'{OUT}/masks.npz', head=head_mask, face=face_skin, hair_head=hair_head,
         hair_front=hair_front, hair_side=hair_side, hair_soft=hair_soft, hair_bin=hair_bin,
         body=body, body_sil=body_sil, fg=fg, hands=hands, eyes=eyes,
         hair_zone=hair_zone, glass=glass_poly)

# ---------------------------------------------------------------- debug visual
palette = {
    'head': (255, 200, 0), 'hair_head': (200, 120, 255), 'hair_front': (0, 255, 120),
    'hair_side': (0, 180, 255), 'body': (255, 90, 90), 'fg': (120, 255, 255),
    'eyes': (255, 0, 255), 'hands': (255, 255, 0),
}
vis = im.copy()
for name, col in palette.items():
    m = {'head': head_mask & ~eyes, 'hair_head': hair_head, 'hair_front': hair_front,
         'hair_side': hair_side, 'body': body, 'fg': fg, 'eyes': eyes, 'hands': hands}[name]
    vis[m] = (0.35 * vis[m] + 0.65 * np.array(col, np.float32))
Image.fromarray(vis.astype(np.uint8)).save(f'{OUT}/debug_layers.png')
print('hair', hair_bin.mean(), 'body', body.mean(), 'head', head_mask.mean())
