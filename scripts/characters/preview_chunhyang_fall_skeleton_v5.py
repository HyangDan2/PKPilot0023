#!/usr/bin/env python3
"""Chunhyang's fall as a mannequin, before any artwork: work/fall/skeleton_v5.mp4 and its sheet.

usage: preview_chunhyang_fall_skeleton_v5.py [name]
Waits for the PO's approval. Until then the built fall keeps the legs of v4.
Seen from the front: the knees stay together and the feet go apart, toes outwards, so the legs draw a W, on the floor most of all.
Both hands over her mouth. The rise follows Hyangdan: off the floor, a short stay on bent knees, then up and a little past upright.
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
T1, UP, STAND, END = 0.42, 2.4, 2.615, 3.14
PHASES = [(0, 'T1  발이 미끄러짐, 양손이 입으로'), (0.13, 'T1  양손으로 입을 가린 채 쓰러짐'), (0.34, 'T1  착지'), (0.62, 'T2  양손으로 입 가리고 부끄러워함'),
          (1.1, 'T2  눈물 닦기'), (1.7, 'T2  치마 위에 두 손, 미소'), (2.4, "T1'  앞으로 쏠리며 올라옴"), (2.5, "T1'  무릎 모으고 잠깐 머묾"), (2.6, "T1'  펴면서 살짝 스윙"), (2.86, 'Idle로, 손 풀기')]

# time: hip x, hip y, lean of the body, turn of the head on it, neck drop (spine gives way)
BODY = [(0, 835, 1180, 0, 0, 0), (0.06, 841, 1166, 2.5, -2, -6), (0.14, 848, 1330, 4, -4, 0), (0.24, 842, 1790, 4, -2, 6), (0.33, 832, 2180, 0, 4, 16),
        (0.4, 828, 2222, -3, 9, 32), (0.52, 829, 2196, -2.5, 8, 14), (0.64, 829, 2204, -2, 8, 17), (1.0, 829, 2203, -2, 9, 18), (1.18, 831, 2203, 0, 5, 12),
        (1.7, 831, 2203, 0, 6, 12), (1.95, 829, 2203, -2, 9, 8), (2.3, 829, 2204, -2, 8, 8), (2.4, 831, 2212, 3, 5, 12), (2.45, 842, 1950, 7, 0, 14), (2.51, 852, 1580, 8, -4, 12),
        (2.585, 858, 1535, 7, -3, 8), (2.615, 860, 1380, 5, 0, 4), (2.66, 856, 1212, 3, 3, 0), (2.7, 836, 1166, 0, 6, -4), (2.75, 824, 1176, -2, 5, 0), (2.84, 840, 1183, 0.9, 2, 2), (2.95, 834, 1179, -0.2, 1, 0),
        (3.14, 835, 1180, 0, 0, 0), (3.2, 835, 1180, 0, 0, 0)]
# time: knee and ankle of the leg on the left of the picture, then of the right one. The knees stay together
LEGS = [(0, 693, 1625, 634, 2180, 950, 1625, 998, 2180), (0.06, 700, 1636, 620, 2184, 940, 1628, 1010, 2182), (0.14, 765, 1790, 600, 2205, 900, 1790, 1070, 2205),
        (0.24, 762, 2140, 572, 2292, 912, 2140, 1098, 2292), (0.33, 750, 2322, 542, 2318, 918, 2322, 1122, 2318), (0.4, 748, 2342, 534, 2322, 920, 2342, 1130, 2322),
        (2.4, 748, 2341, 536, 2322, 920, 2341, 1128, 2322), (2.45, 762, 2230, 570, 2298, 922, 2230, 1100, 2298), (2.51, 778, 1945, 600, 2215, 914, 1945, 1082, 2215), (2.585, 780, 1920, 606, 2208, 918, 1920, 1076, 2208),
        (2.615, 760, 1800, 616, 2195, 925, 1800, 1050, 2195), (2.66, 716, 1655, 630, 2184, 946, 1655, 1008, 2184), (2.72, 690, 1623, 634, 2180, 946, 1625, 998, 2180), (3.2, 693, 1625, 634, 2180, 950, 1625, 998, 2180)]
# time: upper arm and forearm as degrees from hanging down, outwards, each with its length as seen (shorter when it points at us)
LAP = [(1.95, 10, 372, -24, 330), (2.4, 10, 372, -22, 330), (2.51, 10, 380, -20, 335), (2.7, 9, 392, -34, 325), (2.82, 9, 398, -28, 332), (2.97, 9, 414, 24, 360), (3.08, 9, 415, 20, 362), (3.2, 9, 415, 21, 362)]
RIGHT = [(0, 9, 415, 21, 362), (0.06, 14, 360, -40, 320), (0.14, 17, 215, -140, 345), (1.0, 14, 200, -150, 345), (1.15, 38, 215, -145, 380), (1.7, 38, 215, -145, 380),
         (1.82, 22, 290, -70, 310)] + LAP
LEFT = [(0, 9, 415, 21, 362), (0.07, 14, 360, -40, 320), (0.16, 17, 215, -140, 345), (1.02, 14, 200, -150, 345), (1.17, 18, 290, -70, 310), (1.3, 12, 372, -16, 338)] + LAP
# time: how far the wrist is led by the face, and its place there, from the middle of the head
FACE = [(0, 0, 84, 190), (0.04, 0, 84, 190), (0.14, 1, 84, 178), (1.0, 1, 80, 174), (1.15, 1, 150, 104), (1.7, 1, 150, 104), (1.84, 0, 140, 200), (3.2, 0, 140, 200)]
FACE_LEFT = [(0, 0, -52, 196), (0.05, 0, -52, 196), (0.16, 1, -52, 186), (1.0, 1, -48, 182), (1.16, 0, -60, 260), (3.2, 0, -60, 260)]


def track(table):
    table = np.array(table, float)
    return PchipInterpolator(table[:, 0], table[:, 1:])


body, legs, left, right, face, face_left = map(track, (BODY, LEGS, LEFT, RIGHT, FACE, FACE_LEFT))


def drawn(t):
    return min(t, END)


def turned(point, centre, degrees):
    a = np.radians(degrees)
    x, y = np.subtract(point, centre)
    return np.array([centre[0] + x * np.cos(a) - y * np.sin(a), centre[1] + x * np.sin(a) + y * np.cos(a)])


def pose(t):
    t = drawn(t)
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
        u, fx, fy = (face if name == 'right' else face_left)(t)     # over the mouth, then the right hand at the eye with two small wipes
        if name == 'right' and 1.15 < t < 1.7:
            fx += 12 * np.sin(2 * np.pi * (t - 1.15) / 0.275) * np.sin(np.pi * (t - 1.15) / 0.55)
        hand = hand * (1 - u) + turned(out['head'] + (fx, fy), out['head'], out['tilt']) * u
        out[name] = (shoulder, bend, hand)
    return out


KNEES = np.array([(-57, 425), (30, 425)])     # from hip to knee when she stands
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
        side, s = (1 if i else -1), np.clip(low * 1.3, 0, 1)
        toe = ankle + [np.interp(s, [0, .4, 1], [20 if i else 45, side * 80, side * 125]), np.interp(s, [0, .4, 1], [190, 165, 85])]          # toes outwards
        toe[1] = min(toe[1], FLOOR - 15)
        limb(d, ankle, toe, 40, 26, BLACK)
        limb(d, knee, ankle, 68, 38, colour)
        limb(d, hip, hip + (knee - hip) * .55, 105, 92, SKIN)
        limb(d, hip + (knee - hip) * .55, knee, 92, 72, colour)

    same = t >= STAND      # the idle skirt
    leg(1, SOCK2)
    leg(0, SOCK)
    hull(d, [(p['waist'] + (-110, 10), 22), (p['waist'] + (110, 10), 22), (p['hips'][0] + (-25, 0), 120), (p['hips'][1] + (25, 0), 120)]
         + [(p['hips'][i] + (KNEES[i] if same else p['knees'][i] - p['hips'][i]) * .34, 112) for i in (0, 1)], BLACK)
    hull(d, [(p['left'][0], 62), (p['right'][0], 62), (p['chest'], 160), (p['waist'] + (-85, 0), 40), (p['waist'] + (85, 0), 40)], WHITE)
    limb(d, p['neck'] + (0, 40), p['neck'] + (p['head'] - p['neck']) * .4, 48, 46, SKIN)
    limb(d, p['neck'] + (-38, 0), p['neck'] + (38, 0), 12, 12, BLACK)
    hull(d, [(p['head'], 142), (p['head'] + (0, 0), 142)], HAIR)
    at = lambda x, y: turned(p['head'] + (x, y), p['head'], p['tilt'])
    hull(d, [(at(18, 18), 100), (at(26, 74), 62)], SKIN)
    hull(d, [(at(-70, -40), 60), (at(100, -40), 52)], HAIR)
    shut = 1.08 < t < 1.72 or 1.9 < t < 2.9
    for x in (-18, 66):
        if shut:
            d.line([tuple(at(x - 20, 40)), tuple(at(x, 48 if t < 1.8 else 32)), tuple(at(x + 20, 40))], fill='#5a1020', width=9)
        else:
            r = 19 if 0.05 < t < .55 else 14
            c = at(x, 40)
            d.ellipse([c[0] - r * .8, c[1] - r, c[0] + r * .8, c[1] + r], fill='#c0203a')
    for name, u, way in (('left', face_left(drawn(t))[0], (54, -66)), ('right', face(drawn(t))[0], (-62, -66))):
        s, e, h = p[name]
        u = float(np.clip(u, 0, 1))
        limb(d, s, e, 50, 42, SKIN); limb(d, s, s + (e - s) * .45, 66, 70, WHITE); limb(d, e, h, 40, 27, SKIN)
        tip = h + (h - e) / np.hypot(*(h - e)) * 60
        limb(d, h, tip * (1 - u) + (h + turned(way, (0, 0), p['tilt'])) * u, 30 + 6 * u, 18 + 10 * u, SKIN)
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
    name = (sys.argv + ['skeleton_v5'])[1]
    times = [0, .06, .1, .14, .19, .24, .28, .33, .41, .8, 1.4, 2.2, 2.43, 2.47, 2.55, 2.62, 2.7, 2.84]
    tiles = [label(picture(t, .2), f'{t:.2f}초', 22) for t in times]
    w, h = tiles[0].size
    sheet = Image.new('RGB', (w * 6 + 25, h * 3 + 10), 'white')
    for i, tile in enumerate(tiles):
        sheet.paste(tile, (i % 6 * (w + 5), i // 6 * (h + 5)))
    sheet.save(OUT / f'{name}_sheet.png')
    plan = [(np.arange(0, END, 1 / 60), '1배속')] * 2 + [(np.arange(0, .7, 1 / 240), '넘어지기 4배 느리게'), (np.arange(2.3, 3.1, 1 / 240), '일어서기 4배 느리게')]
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
