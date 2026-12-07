#!/usr/bin/env python3
"""PKPilot0023 — WO-0004 · 1단계: 눈·눈썹·입을 지운 민얼굴 `head` 파츠.

방법 (수치 근거는 log.md)
  1. 승인 B 마스터에서 `images --edit` 로 "눈·눈썹·입만 지운" 플레이트 1장 생성
     (assets/wo-0003/gen/head_blank_src.png).  SIFT 부분 아핀으로 마스터 좌표계에
     정합: scale 0.99892, 이동 (0.15, 0.90) px, inlier 966/1063.
  2. 마스터와 생성본이 실제로 갈라지는 곳(|Δ|>12, 얼굴 중앙 한정)만 지움 영역으로
     잡는다 → 눈꺼풀선·속눈썹·눈동자·아이라인 윙·입술·입꼬리 그림자·눈썹 그림자·치아가
     전부 들어오고, 두 그림이 일치하는 피부·머리카락은 1픽셀도 건드리지 않는다.
  3. 그 영역만 가중 조화(푸아송) 복사: 경계에서 u = (마스터 - 생성본) 을 만족하는
     조화 보정을 더해 `out = 생성본 + u`. 경계에서 마스터와 정확히 일치하므로 이음매가
     없고, 안쪽은 생성본의 그라디언트(자연스러운 피부 음영·앞머리 가닥)를 그대로 쓴다.
  4. 생성본이 남긴 '눈꺼풀 가죽 밑 붉은 잔선' 같은 소량 잔상은 마스터에 검은 속눈썹이
     있던 자리에서만 국소 인페인트로 지운다.
  5. 머리카락 아래(head 파츠에서 가려지는 곳)도 clean 값을 쓴다 — 기존 '머리 없는
     플레이트'에는 눈·입이 남아 있어 반투명 머리카락 밑으로 속눈썹이 비친다.

출력  public/parts/head.blank.png      (292x500 RGBA, rect 438,198 그대로)
      public/parts/hair_front.blank.png, hair_side.blank.png  (알파 동일, RGB 만 clean)
      /workspace/downloads/pkpilot0023_blank_head_{part,only,preview}.png

  python3 scripts/wo3/blank_head.py
"""
from __future__ import annotations

import json
import os
import time

import cv2
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
ASSETS = os.path.join(ROOT, 'assets', 'wo-0003')
PARTS = os.path.join(ROOT, 'public', 'parts')
GENSRC = os.path.join(ASSETS, 'gen', 'head_blank_src.png')
WORK = '/workspace/tmp/pk23'
DL = '/workspace/downloads'
os.makedirs(WORK, exist_ok=True)

M = cv2.imread(os.path.join(ASSETS, 'master.png'), cv2.IMREAD_COLOR)
H, W = M.shape[:2]


EYE_L = [(463, 393), (476, 384), (497, 380), (520, 382), (541, 392), (553, 402),
         (557, 414), (556, 432), (549, 452), (541, 468), (527, 476), (508, 478),
         (490, 472), (477, 460), (470, 440), (464, 415)]
EYE_R = [(608, 470), (622, 458), (641, 455), (662, 460), (678, 468), (690, 476),
         (694, 490), (692, 504), (684, 514), (672, 521), (654, 522), (634, 519),
         (620, 511), (611, 498), (606, 484)]


def pol(pts, g=0):
    m = np.zeros((H, W), np.uint8)
    cv2.fillPoly(m, [np.array(pts, np.int32)], 1)
    if g:
        m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (g * 2 + 1,) * 2))
    return m.astype(bool)

# ============================================================ 1. 생성본 정합
G = cv2.imread(GENSRC, cv2.IMREAD_COLOR)
if G.shape[:2] != (H, W):
    G = cv2.resize(G, (W, H), interpolation=cv2.INTER_LANCZOS4)
sift = cv2.SIFT_create()
box = np.zeros((H, W), np.uint8)
box[150:1200, 250:850] = 255
kp1, d1 = sift.detectAndCompute(cv2.cvtColor(M, cv2.COLOR_BGR2GRAY), box)
kp2, d2 = sift.detectAndCompute(cv2.cvtColor(G, cv2.COLOR_BGR2GRAY), box)
bf = cv2.BFMatcher()
good = [m for m, nn in bf.knnMatch(d1, d2, k=2) if m.distance < 0.75 * nn.distance]
src = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
dstp = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
Aq, inl = cv2.estimateAffinePartial2D(src, dstp, method=cv2.RANSAC, ransacReprojThreshold=2.0)
Ai = np.linalg.inv(np.vstack([Aq, [0, 0, 1]]))[:2]
Wr = cv2.warpAffine(G, Ai, (W, H), flags=cv2.INTER_LANCZOS4)
print(f'register scale {Aq[0,0]:.5f} shift ({Aq[0,2]:.2f},{Aq[1,2]:.2f}) inliers {int(inl.sum())}/{len(good)}')

# ============================================================ 2. 지움 영역
d = cv2.absdiff(M, Wr).max(2).astype(np.float32)
facebox = np.zeros((H, W), bool)
facebox[330:610, 420:740] = True
seed = ((d > 12) & facebox).astype(np.uint8)
seed = cv2.morphologyEx(seed, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
n, lab, st, _ = cv2.connectedComponentsWithStats(seed)
feature_zone = (pol(EYE_L, 12) | pol(EYE_R, 12))
feature_zone[496:568, 506:598] = True
keep = np.zeros((H, W), bool)
for i in range(1, n):
    if st[i, cv2.CC_STAT_AREA] >= 150:
        comp = lab == i
        if (comp & feature_zone).sum() >= 0.25 * comp.sum():   # 눈·입 영역과 겹치는 것만
            keep |= comp
mask = cv2.dilate(keep.astype(np.uint8),
                  cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))).astype(bool) & facebox
# 코(콧구멍 그림자·하이라이트)는 승인 마스터 그대로 둔다 — 생성본이 점을 살짝 옮겨 그렸다
KEEP_NOSE = pol([(562, 490), (592, 490), (596, 515), (562, 517)], 0)
mask &= ~KEEP_NOSE
print(f'erase mask {int(mask.sum())} px')


# ============================================================ 3. 푸아송 복사
def poisson_copy(src_img, dst_img, m, tag=''):
    t0 = time.time()
    ys, xs = np.where(m)
    y0, y1, x0, x1 = ys.min() - 1, ys.max() + 2, xs.min() - 1, xs.max() + 2
    mm = m[y0:y1, x0:x1]
    h, w = mm.shape
    idx = -np.ones((h, w), np.int64)
    idx[mm] = np.arange(int(mm.sum()))
    n_ = int(mm.sum())
    yy, xx = ys - y0, xs - x0
    order = np.arange(n_)
    diag = np.zeros(n_)
    b = np.zeros((n_, 3))
    rows, cols, vals = [], [], []
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ny, nx = yy + dy, xx + dx
        ok = (ny >= 0) & (ny < h) & (nx >= 0) & (nx < w)
        j = np.full(n_, -1, np.int64)
        j[ok] = idx[ny[ok], nx[ok]]
        isin = j >= 0
        rows.append(order[isin]); cols.append(j[isin]); vals.append(-np.ones(isin.sum()))
        diag[isin] += 1.0
        kout = ok & ~isin
        sel = np.where(kout)[0]
        gy, gx = ny[kout] + y0, nx[kout] + x0
        b[sel] += dst_img[gy, gx].astype(np.float32) - src_img[gy, gx].astype(np.float32)
        rows.append(sel); cols.append(sel); vals.append(np.ones(len(sel)))
    rows.append(order); cols.append(order); vals.append(diag + 1e-6)
    Mx = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                       shape=(n_, n_))
    delta = spla.spsolve(Mx.tocsc(), b)
    out = dst_img.astype(np.float32).copy()
    sub = out[y0:y1, x0:x1]
    sub[mm] = src_img[y0:y1, x0:x1][mm] + delta
    out[y0:y1, x0:x1] = sub
    print(f'  poisson {tag}: {n_} px, delta {delta.min():.1f}..{delta.max():.1f} '
          f'({time.time() - t0:.1f}s)')
    return np.clip(out, 0, 255)


clean = poisson_copy(Wr, M, mask, 'blank').astype(np.uint8)
# ---- 입 자리: 생성본이 남긴 옅은 푸른 그림자를 없애기 위해 같은 얼굴의 턱 피부를
#      18px 위에서 떠 와 푸아송 합성한다(경계는 마스터 값으로 맞춰지므로 이음매 없음).
rgbM = cv2.cvtColor(M, cv2.COLOR_BGR2RGB).astype(np.float32)
mx0, mx1, my0, my1 = 510, 592, 503, 566
subm = rgbM[my0:my1, mx0:mx1]
r_, g_, b_ = subm[:, :, 0], subm[:, :, 1], subm[:, :, 2]
lumm = 0.299 * r_ + 0.587 * g_ + 0.114 * b_
darkm = (r_ - b_ < 26) | (lumm < 165)
rgm = (r_ - g_).astype(np.float32)
medm = cv2.medianBlur(rgm.astype(np.uint8), 31).astype(np.float32)
pinkm = (rgm - medm) > 5
inkm = cv2.morphologyEx((darkm | pinkm).astype(np.uint8), cv2.MORPH_CLOSE,
                        np.ones((3, 3), np.uint8))
nn, labm, stm, _ = cv2.connectedComponentsWithStats(inkm)
ptsm = [(mx0 + x, my0 + y) for i in range(1, nn) if stm[i, cv2.CC_STAT_AREA] >= 10
        for y, x in zip(*np.where(labm == i))]
hullm = cv2.convexHull(np.array(ptsm, np.int32))
mmk = np.zeros((H, W), np.uint8)
cv2.fillPoly(mmk, [hullm], 1)
mouth_mask = cv2.dilate(mmk, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))).astype(bool)
mouth_mask &= ~KEEP_NOSE
shifted = np.roll(clean, -18, axis=0)
clean = poisson_copy(shifted, clean, mouth_mask, 'mouth-skin').astype(np.uint8)


# ============================================================ 4. 잔상 정리


zone = pol(EYE_L, 6) | pol(EYE_R, 6)
zone[498:566, 508:596] = True
rgbf = cv2.cvtColor(clean, cv2.COLOR_BGR2RGB).astype(np.float32)
lum = rgbf.mean(2)
r_, g_, b_ = rgbf[:, :, 0], rgbf[:, :, 1], rgbf[:, :, 2]
cand = (((lum < 170) & ((r_ - b_) > 22) & (g_ < 155)) | ((b_ - r_) > 20) | (lum < 120)) & zone
cand = cv2.morphologyEx(cand.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
n, lab, st, _ = cv2.connectedComponentsWithStats(cand, 8)
Mlum = cv2.cvtColor(M, cv2.COLOR_BGR2RGB).astype(np.float32).mean(2)
Mpur = cv2.cvtColor(M, cv2.COLOR_BGR2RGB).astype(np.float32)
inkM = (Mlum < 100) | ((Mpur[:, :, 2] - Mpur[:, :, 0]) > 20)
sel = np.zeros((H, W), bool)
for i in range(1, n):
    comp = lab == i
    if comp.sum() and inkM[comp].mean() > 0.25:      # 마스터에 검은 속눈썹/눈동자가 있던 자리만
        sel |= comp
print(f'residual cleanup {int(sel.sum())} px')
if sel.any():
    mm = cv2.dilate(sel.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    clean = cv2.inpaint(clean, mm * 255, 4, cv2.INPAINT_TELEA)

# ============================================================ 5. 감사
rgbf = cv2.cvtColor(clean, cv2.COLOR_BGR2RGB).astype(np.float32)
lum = rgbf.mean(2)
r_, g_, b_ = rgbf[:, :, 0], rgbf[:, :, 1], rgbf[:, :, 2]
audit_zone = pol(EYE_L, 8) | pol(EYE_R, 8)
audit_zone[496:568, 506:598] = True
iris_px = ((b_ - r_) > 20) & audit_zone
lash_px = (lum < 120) & audit_zone
sclera_px = (lum > 243) & ((r_ - b_) < 12) & audit_zone
lip_px = ((r_ - g_) > 62) & (lum < 210) & audit_zone
print(f'audit in eye/mouth zone: iris {int(iris_px.sum())}, lash {int(lash_px.sum())}, '
      f'sclera {int(sclera_px.sum())}, lip {int(lip_px.sum())}')
dc = cv2.absdiff(clean, M).max(2)
outside = ~cv2.dilate(mask.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
print(f'changed(>2) {int((dc > 2).sum())} px — outside mask {int((dc[outside] > 0).sum())} px')

# ============================================================ 6. 파츠
#  기존 승인 파츠(알파·실루엣·양자화)를 그대로 두고, 지움 영역의 RGB 만 clean 으로
#  바꾼다 → 바뀌는 픽셀은 정확히 '눈·눈썹·입' 영역뿐이다.
cur_head = cv2.imread(os.path.join(PARTS, 'head.png'), cv2.IMREAD_UNCHANGED)
bx0, by0 = 438, 198
head_part = cur_head.copy()
sel_head = mask[by0:by0 + 500, bx0:bx0 + 292]
head_part[:, :, :3][sel_head] = clean[by0:by0 + 500, bx0:bx0 + 292][sel_head]
cv2.imwrite(os.path.join(PARTS, 'head.blank.png'), head_part)

for name in ('hair_front', 'hair_side'):
    im = cv2.imread(os.path.join(PARTS, name + '.png'), cv2.IMREAD_UNCHANGED)
    x0h, y0h = (262, 121) if name == 'hair_front' else (281, 350)
    hgt, wid = im.shape[:2]
    out = im.copy()
    selm = mask[y0h:y0h + hgt, x0h:x0h + wid] & (im[:, :, 3] > 0)
    out[:, :, :3][selm] = clean[y0h:y0h + hgt, x0h:x0h + wid][selm]
    cv2.imwrite(os.path.join(PARTS, name + '.blank.png'), out)

cv2.imwrite(os.path.join(WORK, 'clean_blank.png'), clean)
cv2.imwrite(os.path.join(DL, 'pkpilot0023_blank_head_part.png'), head_part)

# ============================================================ 7. 미리보기
PLACE = {'background': (0, 0), 'hair_back': (321, 121), 'body': (0, 512), 'head': (438, 198),
         'eyes': (452, 352), 'hair_side': (281, 350), 'hair_front': (262, 121),
         'foreground': (0, 1285)}
ORDER = ['background', 'hair_back', 'body', 'head', 'eyes', 'hair_side', 'hair_front',
         'foreground']


def composite(with_eyes: bool):
    canvas = np.zeros((H, W, 3), np.float32)
    for name in ORDER:
        if name == 'eyes' and not with_eyes:
            continue
        if name == 'head':
            im = head_part
        else:
            suffix = '.blank' if name in ('hair_front', 'hair_side') else ''
            fn = os.path.join(PARTS, name + suffix + ('_open' if name == 'eyes' else '') + '.png')
            im = cv2.imread(fn, cv2.IMREAD_UNCHANGED)
        a = (im[:, :, 3].astype(np.float32)[..., None] / 255.) if im.shape[2] == 4 \
            else np.ones(im.shape[:2] + (1,), np.float32)
        x, y = PLACE[name]
        h, w = im.shape[:2]
        canvas[y:y + h, x:x + w] = im[:, :, :3].astype(np.float32) * a + \
            canvas[y:y + h, x:x + w] * (1 - a)
    return np.clip(canvas, 0, 255).astype(np.uint8)


blank = composite(False)
orig = composite(True)


def zoom(img, box, s):
    x0, y0, x1, y1 = box
    c = img[y0:y1, x0:x1]
    return cv2.resize(c, ((x1 - x0) * s, (y1 - y0) * s), interpolation=cv2.INTER_LANCZOS4)


FACE = (452, 352, 700, 570)


def lab(img, text):
    out = img.copy()
    bar = np.full((34, img.shape[1], 3), 24, np.uint8)
    cv2.putText(bar, text, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (240, 240, 240), 1,
                cv2.LINE_AA)
    return np.vstack([bar, out])


# ① head 단독
head_rgba = cv2.imread(os.path.join(PARTS, 'head.blank.png'), cv2.IMREAD_UNCHANGED)
alpha = head_rgba[:, :, 3:4].astype(np.float32) / 255.
neutral = np.zeros((500, 292, 3), np.float32)
for yy in range(500):
    t = yy / 499
    neutral[yy] = (np.array([58, 62, 72], np.float32) * (1 - t)
                   + np.array([150, 152, 160], np.float32) * t)
shown = head_rgba[:, :, :3].astype(np.float32) * alpha + neutral * (1 - alpha)
shown = np.clip(shown, 0, 255).astype(np.uint8)

p1 = lab(cv2.resize(shown, (292 * 2, 500 * 2), interpolation=cv2.INTER_LANCZOS4),
         'head.blank.png  292x500  (on neutral bg, alpha kept)')
p2 = lab(zoom(shown, (14, 150, 292 - 6, 150 + 300), 4),
         'face x4  -  no eyes / brows / lashes / mouth')
hh_ = max(p1.shape[0], p2.shape[0])
pad = lambda a: np.vstack([a, np.full((hh_ - a.shape[0], a.shape[1], 3), 255, np.uint8)])
cv2.imwrite(os.path.join(DL, 'pkpilot0023_blank_head_only.png'),
            np.hstack([pad(p1), np.full((hh_, 8, 3), 255, np.uint8), pad(p2)]))

# ② 전체 합성(눈 레이어 없이) + 얼굴 확대 + 앞/뒤 비교
left = lab(zoom(orig, FACE, 3), 'before  -  master + eyes layer')
right = lab(zoom(blank, FACE, 3), 'after  -  head.blank + cleaned hair, no eyes layer')
sc = ((FACE[3] - FACE[1]) * 3) / H
full = lab(cv2.resize(blank, (int(round(W * sc)), int(round(H * sc))),
                      interpolation=cv2.INTER_AREA),
           'after  -  full composite 1086x1448')
hh = max(left.shape[0], right.shape[0], full.shape[0])
pad = lambda a: np.vstack([a, np.full((hh - a.shape[0], a.shape[1], 3), 255, np.uint8)])
gap = np.full((hh, 8, 3), 255, np.uint8)
prev = np.hstack([pad(left), gap, pad(right), gap, pad(full)])
foot = np.full((46, prev.shape[1], 3), 24, np.uint8)
cv2.putText(foot, 'PKPilot0023  B master  -  blank face base (head.blank.png)   '
                  'eyes / brows / lashes / mouth erased, hair + nose + blush + face outline kept',
            (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (240, 240, 240), 1, cv2.LINE_AA)
cv2.imwrite(os.path.join(DL, 'pkpilot0023_blank_head_preview.png'), np.vstack([prev, foot]))

json.dump({'mask_px': int(mask.sum()), 'residual_cleanup_px': int(sel.sum()),
           'audit': {'iris': int(iris_px.sum()), 'lash': int(lash_px.sum()),
                     'sclera': int(sclera_px.sum()), 'lip': int(lip_px.sum())},
           'changed_px': int((dc > 2).sum()), 'changed_outside_mask': int((dc[outside] > 0).sum()),
           'registration': {'scale': float(Aq[0, 0]), 'tx': float(Aq[0, 2]),
                            'ty': float(Aq[1, 2]), 'inliers': int(inl.sum()),
                            'matches': len(good)}},
          open(os.path.join(WORK, 'blank_report.json'), 'w'), ensure_ascii=False, indent=1)
print('wrote head.blank.png, hair_front.blank.png, hair_side.blank.png and previews')
