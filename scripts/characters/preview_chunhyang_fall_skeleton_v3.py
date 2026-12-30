#!/usr/bin/env python3
"""Chunhyang's fall as a mannequin, before any artwork: work/fall/skeleton_v3.mp4 and its sheet.

usage: preview_chunhyang_fall_skeleton_v3.py [name]
Waits for the PO's approval. Until then the built fall follows preview_chunhyang_fall_skeleton.py.
Seen from the front, a turn of the picture is a lean to the side, never a bow. So she sinks onto one hip beside her planted
hand, and the leans stay small. Every channel runs through its keys without stopping at them.
"""
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.interpolate import PchipInterpolator
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'work/fall'
W, H, FLOOR = 1664, 2496, 2430
T1, UP, STOOD, END = 0.42, 2.5, 2.78, 3.2
PHASES = [(0, 'T1  발이 미끄러짐, 손은 입으로'), (0.14, 'T1  입을 가린 채 내려앉음'), (0.32, 'T1  왼손으로 바닥 짚고 착지'), (0.62, 'T2  입을 가리고 부끄러워함'),
          (1.0, 'T2  눈물 닦기'), (1.7, 'T2  치마 위에 손, 미소'), (2.35, "T1'  손으로 밀기"), (2.5, "T1'  일어서기 (그림 컷 1)"), (2.65, "T1'  일어서기 (그림 컷 2)"), (2.78, 'Idle로')]

# time: hip x, hip y, lean of the body, turn of the head on it, neck drop (spine gives way)
BODY = [(0, 835, 1180, 0, 0, 0), (0.06, 841, 1166, 2.5, -2, -6), (0.14, 850, 1300, 5, -4, 0), (0.24, 838, 1770, 4, -2, 6), (0.33, 806, 2150, 0, 4, 16),
        (0.4, 794, 2184, -4, 9, 32), (0.52, 795, 2159, -3.5, 8, 14), (0.64, 795, 2167, -3, 8, 17), (1.0, 795, 2166, -3, 9, 18), (1.18, 797, 2166, -1, 5, 12),
        (1.7, 797, 2166, -1, 6, 12), (1.95, 795, 2166, -3, 9, 8), (2.35, 795, 2166, -3, 8, 8), (2.5, 834, 2150, 5, 0, 20), (2.6, 864, 1800, 7, -4, 12),
        (2.7, 850, 1370, 3, -2, 3), (2.78, 831, 1168, -1.2, 2, -4), (2.92, 837, 1183, 0.5, 3, 3), (3.06, 835, 1180, 0, 1, 0), (END, 835, 1180, 0, 0, 0)]
# time: knee and ankle of the leg on the left of the picture, then of the right one. The knees stay together
LEGS = [(0, 693, 1625, 634, 2180, 950, 1625, 998, 2180), (0.06, 700, 1636, 590, 2184, 935, 1628, 975, 2182), (0.14, 810, 1760, 535, 2215, 990, 1735, 850, 2205),
        (0.24, 965, 2125, 545, 2285, 1180, 2085, 700, 2250), (0.33, 1040, 2330, 568, 2310, 1260, 2272, 580, 2260), (0.4, 1061, 2356, 578, 2312, 1276, 2296, 556, 2252),
        (2.35, 1061, 2354, 578, 2310, 1273, 2294, 548, 2249), (2.5, 1075, 2340, 610, 2305, 1262, 2285, 640, 2268), (2.6, 1060, 2130, 680, 2260, 1185, 2110, 850, 2255),
        (2.7, 830, 1720, 660, 2195, 1010, 1720, 965, 2192), (2.78, 700, 1622, 638, 2180, 958, 1626, 996, 2180), (END, 693, 1625, 634, 2180, 950, 1625, 998, 2180)]
# time: upper arm and forearm as degrees from hanging down, outwards, each with its length as seen (shorter when it points at us)
LEFT = [(0, 9, 415, 21, 362), (0.07, 18, 412, 34, 360), (0.14, 30, 408, 44, 360), (0.24, 27, 412, 24, 368), (0.33, 22, 415, 12, 372), (2.5, 22, 415, 12, 372),
        (2.6, 20, 415, 6, 362), (2.7, 13, 412, 4, 356), (2.78, 9, 410, 6, 354), (2.95, 9, 413, 14, 358), (END, 9, 415, 21, 362)]
RIGHT = [(0, 9, 415, 21, 362), (0.07, 14, 360, -40, 320), (0.16, 17, 215, -140, 345), (1.0, 14, 200, -150, 345), (1.15, 38, 215, -145, 380), (1.7, 38, 215, -145, 380),
         (1.82, 22, 290, -70, 310), (1.95, 12, 372, -16, 338), (2.5, 12, 372, -14, 338), (2.7, 11, 398, -2, 348), (2.78, 9, 410, 6, 354), (2.95, 9, 413, 14, 358), (END, 9, 415, 21, 362)]
# time: how far the right wrist is led by the face, and its place there, from the middle of the head
FACE = [(0, 0, 80, 190), (0.05, 0, 80, 190), (0.16, 1, 80, 176), (1.0, 1, 76, 172), (1.15, 1, 150, 104), (1.7, 1, 150, 104), (1.84, 0, 140, 200), (END, 0, 140, 200)]
PALM = np.array([392, 2240])      # the planted hand


def track(table):
    table = np.array(table, float)
    return PchipInterpolator(table[:, 0], table[:, 1:])


body, legs, left, right, face = map(track, (BODY, LEGS, LEFT, RIGHT, FACE))


def turned(point, centre, degrees):
    a = np.radians(degrees)
    x, y = np.subtract(point, centre)
    return np.array([centre[0] + x * np.cos(a) - y * np.sin(a), centre[1] + x * np.sin(a) + y * np.cos(a)])


def elbow(shoulder, hand, upper, lower, side):
    """Where the elbow is, on the outer side. The hand stays within reach."""
    way = hand - shoulder
    far = np.hypot(*way)
    full = upper + lower
    soft = 0.96 * full      # near its full length the arm straightens slowly, or the elbow would snap
    reach = far if far < soft else full - (full - soft) * np.exp((soft - far) / (full - soft))
    hand = shoulder + way / far * reach
    along = (upper ** 2 - lower ** 2 + reach ** 2) / (2 * reach)
    out = np.sqrt(max(0, upper ** 2 - along ** 2))
    unit = way / far
    return shoulder + unit * along + side * out * np.array([-unit[1], unit[0]]), hand


def pose(t):
    x, y, lean, nod, sink = body(t)
    hip = np.array([x, y])
    place = lambda p, down=0: turned(np.array(p, float) + hip - (835, 1180) + (0, down), hip, lean)
    out = {'hip': hip, 'lean': lean, 'waist': place((835, 930)), 'chest': place((835, 640), sink * .6), 'neck': place((835, 425), sink)}
    out['head'] = turned(place((835, 245), sink), out['neck'], nod)
    out['tilt'] = lean + nod
    k = legs(t).reshape(4, 2)
    out['hips'] = [turned(hip + (-85, 20), hip, lean), turned(hip + (85, 20), hip, lean)]
    out['knees'], out['ankles'] = k[[0, 2]], k[[1, 3]]
    for name, at, start, side in (('left', left, (655, 535), -1), ('right', right, (1012, 535), 1)):
        up, upper, low, lower = at(t)
        shoulder = place(start, sink)
        way = lambda deg: np.array([side * np.sin(np.radians(deg + side * -lean)), np.cos(np.radians(deg + side * -lean))])
        bend = shoulder + way(up) * upper
        hand = bend + way(low) * lower
        if name == 'right':     # over the mouth, then at the eye with two small wipes
            u, fx, fy = face(t)
            if 1.15 < t < 1.7:
                fx += 12 * np.sin(2 * np.pi * (t - 1.15) / 0.275) * np.sin(np.pi * (t - 1.15) / 0.55)
            hand = hand * (1 - u) + turned(out['head'] + (fx, fy), out['head'], out['tilt']) * u
        if name == 'left':      # planted: the palm stays on its place on the floor
            u = np.clip(min((t - 0.17) / 0.17, (2.6 - t) / 0.1), 0, 1)
            u = u * u * (3 - 2 * u)
            planted = elbow(shoulder, PALM, 415, 372, 1)
            bend, hand = bend * (1 - u) + planted[0] * u, hand * (1 - u) + planted[1] * u
        out[name] = (shoulder, bend, hand)
    return out


SKIN, SHADE, WHITE, BLACK, SOCK, SOCK2, HAIR = '#f6d3c2', '#e6b7a5', '#f3f1f6', '#23232b', '#6d5450', '#584340', '#2c2130'


def limb(d, a, b, ra, rb, colour, edge='#15151b'):
    for grow, fill in ((7, edge), (0, colour)):
        n = np.subtract(b, a)
        n = np.array([-n[1], n[0]]) / (np.hypot(*n) + 1e-6)
        d.polygon([tuple(p) for p in (a + n * (ra + grow), b + n * (rb + grow), b - n * (rb + grow), a - n * (ra + grow))], fill=fill)
        for c, r in ((a, ra + grow), (b, rb + grow)):
            d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=fill)


def hull(d, circles, colour, edge='#15151b'):
    a = np.linspace(0, 2 * np.pi, 40)
    for grow, fill in ((7, edge), (0, colour)):
        p = np.concatenate([np.stack([c[0] + (r + grow) * np.cos(a), c[1] + (r + grow) * np.sin(a)], 1) for c, r in circles])
        d.polygon([tuple(q) for q in p[ConvexHull(p).vertices]], fill=fill)


def picture(t, k=0.5):
    im = Image.new('RGB', (W, H + 40), '#eceaf2')
    d = ImageDraw.Draw(im)
    p, lag = pose(t), pose(max(0, t - 0.07))
    d.rectangle([0, FLOOR - 40, W, H + 40], fill='#d8d4e2')
    low = (p['hip'][1] - 1180) / 985
    wide = 330 + 170 * np.clip(low, 0, 1)
    d.ellipse([p['hip'][0] + 60 * low - wide, FLOOR - 40, p['hip'][0] + 60 * low + wide, FLOOR + 40], fill='#bab4c9')
    tips = lag['head'] + (-190 - 6 * (p['head'][0] - lag['head'][0]) * .2, 760)
    tips[1] = min(tips[1] - .12 * (p['head'][1] - lag['head'][1]), FLOOR - 60)
    hull(d, [(p['head'], 150), (tips, 95)], HAIR)      # long hair comes after the head

    def leg(i, colour):
        hip, knee, ankle = p['hips'][i], p['knees'][i], p['ankles'][i]
        n = ankle - knee
        n = n / np.hypot(*n)
        toe = ankle + np.array([20 if i else 45, 190]) * (1 - np.clip(low * 1.3, 0, 1)) + n * 190 * np.clip(low * 1.3, 0, 1)
        toe[1] = min(toe[1], FLOOR - 15)
        limb(d, ankle, toe, 40, 26, BLACK)
        limb(d, knee, ankle, 68, 38, colour)
        limb(d, hip, hip + (knee - hip) * .55, 105, 92, SKIN)
        limb(d, hip + (knee - hip) * .55, knee, 92, 72, colour)

    leg(1, SOCK2)
    leg(0, SOCK)
    s, e, h = p['left']

    def forearm():
        limb(d, e, h, 40, 27, SKIN); limb(d, s, e, 50, 42, SKIN); limb(d, h, h + (h - e) / np.hypot(*(h - e)) * 60, 30, 18, SKIN)

    front = False      # the hand is on the skirt
    if not front:
        forearm()
    hull(d, [(p['waist'] + (-110, 10), 22), (p['waist'] + (110, 10), 22), (p['hips'][0] + (-25, 0), 120), (p['hips'][1] + (25, 0), 120)]
         + [(p['hips'][i] + (p['knees'][i] - p['hips'][i]) * .34, 112) for i in (0, 1)], BLACK)
    hull(d, [(p['left'][0], 62), (p['right'][0], 62), (p['chest'], 160), (p['waist'] + (-85, 0), 40), (p['waist'] + (85, 0), 40)], WHITE)
    if front:
        forearm()
    limb(d, s, s + (e - s) * .45, 66, 70, WHITE)
    limb(d, p['neck'] + (0, 40), p['neck'] + (p['head'] - p['neck']) * .4, 48, 46, SKIN)
    limb(d, p['neck'] + (-38, 0), p['neck'] + (38, 0), 12, 12, BLACK)
    hull(d, [(p['head'], 142), (p['head'] + (0, 0), 142)], HAIR)
    at = lambda x, y: turned(p['head'] + (x, y), p['head'], p['tilt'])
    hull(d, [(at(18, 18), 100), (at(26, 74), 62)], SKIN)
    hull(d, [(at(-70, -40), 60), (at(100, -40), 52)], HAIR)
    shut = 1.08 < t < 1.72 or 1.9 < t < 2.4
    for x in (-18, 66):
        if shut:
            d.line([tuple(at(x - 20, 40)), tuple(at(x, 48 if t < 1.8 else 32)), tuple(at(x + 20, 40))], fill='#5a1020', width=9)
        else:
            r = 19 if 0.05 < t < .55 else 14
            c = at(x, 40)
            d.ellipse([c[0] - r * .8, c[1] - r, c[0] + r * .8, c[1] + r], fill='#c0203a')
    s, e, h = p['right']
    limb(d, s, e, 50, 42, SKIN); limb(d, s, s + (e - s) * .45, 66, 70, WHITE); limb(d, e, h, 40, 27, SKIN)
    u = float(np.clip(face(t)[0], 0, 1))
    tip = h + (h - e) / np.hypot(*(h - e)) * 60
    limb(d, h, tip * (1 - u) + (h + turned((-62, -66), (0, 0), p['tilt'])) * u, 30 + 6 * u, 18 + 10 * u, SKIN)
    return im.resize((int(W * k), int((H + 40) * k)), Image.LANCZOS)


def label(im, text, size=26):
    font = ImageFont.truetype('/System/Library/Fonts/AppleSDGothicNeo.ttc', size)
    ImageDraw.Draw(im).text((14, 10), text, fill='#2a2340', font=font)
    return im


def phase(t):
    return [name for start, name in PHASES if start <= t + 1e-6][-1]


def frame(t):
    im = picture(t, .4)
    return im.crop((0, 0, im.width // 2 * 2, im.height // 2 * 2))


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    name = (sys.argv + ['skeleton_v3'])[1]
    times = [0, .05, .1, .14, .19, .24, .29, .34, .41, .7, 1.2, 1.5, 1.82, 2.2, 2.5, 2.6, 2.7, 2.78]
    tiles = [label(picture(t, .2), f'{t:.2f}초', 22) for t in times]
    w, h = tiles[0].size
    sheet = Image.new('RGB', (w * 6 + 25, h * 3 + 10), 'white')
    for i, tile in enumerate(tiles):
        sheet.paste(tile, (i % 6 * (w + 5), i // 6 * (h + 5)))
    sheet.save(OUT / f'{name}_sheet.png')
    plan = [(np.arange(0, END, 1 / 60), '1배속')] * 2 + [(np.arange(0, .7, 1 / 240), '넘어지기 4배 느리게'), (np.arange(2.3, 3.0, 1 / 240), '일어서기 4배 느리게')]
    size = (picture(0, .4).width // 2 * 2, picture(0, .4).height // 2 * 2)
    ff = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % size, '-r', '60', '-i', '-', '-pix_fmt', 'yuv420p',
                           '-crf', '20', '-movflags', '+faststart', str(OUT / f'{name}.mp4')], stdin=subprocess.PIPE)
    want = sorted({round(float(t), 4) for span, _ in plan for t in span})
    with Pool(6) as pool:
        done = dict(zip(want, pool.map(frame, want, chunksize=8)))
    for span, speed in plan:
        for t in span:
            key = round(float(t), 4)
            ff.stdin.write(label(done[key].copy(), f'{speed}   {key:.2f}초   {phase(key)}', 21).tobytes())
    ff.stdin.close()
    ff.wait()
    print(OUT / f'{name}.mp4', f'{END}초')
