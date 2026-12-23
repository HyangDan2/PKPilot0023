#!/usr/bin/env python3
"""PKPilot0023 — WO-0004 · 2단계 검수용 프리뷰 한 장.

  work/pkpilot0023_stage2_preview.png
    왼쪽  : 전체 합성 1086×1448 (open)
    오른쪽: 얼굴 확대 2.5× — 민얼굴 베이스 / open / half / closed

  python3 scripts/wo3/stage2_preview.py
"""
from __future__ import annotations

import json
import os

import cv2
import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
OUT = os.path.join(ROOT, 'work', 'pkpilot0023_stage2_preview.png')
os.makedirs(os.path.dirname(OUT), exist_ok=True)
MAN = json.load(open(os.path.join(ROOT, 'public/parts/manifest.json')))
H, W = MAN['stage']['h'], MAN['stage']['w']
FACE = (438, 348, 758, 604)
Z = 2.5


def rgba(path):
    return np.array(Image.open(os.path.join(ROOT, path)).convert('RGBA'), np.float32)


def composite(state):
    """state=None → 눈·입 파츠 없이(민얼굴 베이스 그대로)."""
    canvas = np.zeros((H, W, 3), np.float32)

    def put(path, rect):
        nonlocal canvas
        im = rgba(path)
        x, y = rect[0], rect[1]
        layer = np.zeros((H, W, 4), np.float32)
        layer[y:y + im.shape[0], x:x + im.shape[1]] = im
        a = layer[:, :, 3:4] / 255.0
        canvas = layer[:, :, :3] * a + canvas * (1 - a)

    for L in MAN['layers']:
        if L['name'] == 'eyes':
            if state:
                put('public/' + L['states'][state], L['rect'])
            continue
        if L['name'] == 'mouth':
            if state:
                put('public/' + L['src'], L['rect'])
            continue
        put('public/' + L['src'], L['rect'])
    return np.clip(canvas, 0, 255).astype(np.uint8)          # RGB


def zoom(img, box=FACE, z=Z):
    x0, y0, x1, y1 = box
    c = img[y0:y1, x0:x1]
    return cv2.resize(c, (int(round((x1 - x0) * z)), int(round((y1 - y0) * z))),
                      interpolation=cv2.INTER_LANCZOS4)


def cell(img, title, sub=''):
    bar = np.full((48, img.shape[1], 3), 22, np.uint8)
    cv2.putText(bar, title, (14, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (240, 240, 240), 2, cv2.LINE_AA)
    if sub:
        tw = cv2.getTextSize(title, cv2.FONT_HERSHEY_SIMPLEX, 0.85, 2)[0][0]
        cv2.putText(bar, sub, (tw + 26, 33), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (150, 196, 182), 1, cv2.LINE_AA)
    return np.vstack([bar, img])


z = {s: zoom(composite(s)) for s in (None, 'open', 'half', 'closed')}
pw, ph = z['open'].shape[1], z['open'].shape[0]
gap = 8
grid_w = pw * 2 + gap
grid_h = (ph + 48) * 2 + gap
sep = np.full((gap, pw * 2, 3), 34, np.uint8)
scale = grid_h / H
fw = int(round(W * scale))
full = cv2.resize(composite('open'), (fw, grid_h), interpolation=cv2.INTER_AREA)

top = np.hstack([cell(z[None], 'blank base', 'head.png — no eyes / brows / lashes / mouth'),
                 cell(z['open'], 'open', 'eyes_open.png — master pixels')])
bot = np.hstack([cell(z['half'], 'half', 'eyes_half.png — lid + lashes only'),
                 cell(z['closed'], 'closed', 'eyes_closed.png — lid + lashes only')])
right = np.vstack([top, sep, bot])
body = np.hstack([full, np.full((grid_h, 10, 3), 34, np.uint8), right])
foot = np.full((56, body.shape[1], 3), 22, np.uint8)
cv2.putText(foot, 'PKPilot0023 · WO-0004 stage 2 — blank face base + independent eye (3 states) / mouth parts'
                 '   ·   layers: head 3 > eyes 4 > mouth 5 > hair_side 6 > hair_front 7   ·   full = 1086×1448 open',
            (16, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.68, (238, 238, 238), 1, cv2.LINE_AA)
out = np.vstack([body, foot])
if not cv2.imwrite(OUT, cv2.cvtColor(out, cv2.COLOR_RGB2BGR)):
    raise OSError(f'Failed to write {OUT}')
print('wrote', OUT, out.shape)
