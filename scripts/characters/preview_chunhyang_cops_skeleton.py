#!/usr/bin/env python3
"""The rest of Chunhyang's HD2Cops moves as a mannequin, before any artwork: work/pistol/cops_skeleton.mp4 and its sheet.

usage: preview_chunhyang_cops_skeleton.py [--sheet]
Cover and front shot are the built actions. Only what has to be drawn new is a mannequin: three cuts of the rise,
four aims to the sides, and the two arms of the reload over the real cover body. Times are those of the game.
"""
import json
import math
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'work/pistol'
ART = ROOT / 'assets/characters/chunhyang'
SIZE = 1664, 2496
T1, LOAD = .12, 1.35                      # as in HD2Cops
SKIN, RIGHT, LEFT, SHIRT, SKIRT, HAIR, METAL = (232, 196, 180), (236, 150, 96), (104, 156, 222), (240, 238, 246), (52, 50, 60), (74, 56, 86), (40, 42, 50)
FONT = '/System/Library/Fonts/AppleSDGothicNeo.ttc'


@lru_cache(None)
def built(action, without=()):
    folder = ART / action
    image = Image.new('RGBA', SIZE)
    for layer in sorted(json.loads((folder / 'manifest.json').read_text())['layers'], key=lambda l: l['z']):
        if layer['name'] not in without:
            image.alpha_composite(Image.open(folder / layer['src']).convert('RGBA'), tuple(layer['rect'][:2]))
    return image


@lru_cache(None)
def counter():
    image = Image.new('RGBA', SIZE, (200, 202, 214, 255))
    layer = next(l for l in json.loads((ART / 'cops-fire/manifest.json').read_text())['layers'] if l['name'] == 'fire_counter')
    image.alpha_composite(Image.open(ART / 'cops-fire' / layer['src']).convert('RGBA'), tuple(layer['rect'][:2]))
    return image


def blob(draw, circles, colour):
    """The skin around a few circles (x, y, radius), with a dark edge."""
    around = [(x + r * math.cos(a), y + r * math.sin(a)) for x, y, r in circles for a in np.linspace(0, 2 * math.pi, 28, endpoint=False)]
    around = np.array(around)
    line = [tuple(p) for p in around[ConvexHull(around).vertices]]
    draw.polygon(line, fill=colour)
    draw.line(line + line[:2], fill=tuple(int(c * .45) for c in colour), width=6)


def pistol(draw, x, y, angle, length=230, away=False):
    """Held at x, y; angle 0 points to the right, 90 up. A short length is a pistol that points away from us."""
    c, s = math.cos(math.radians(angle)), -math.sin(math.radians(angle))
    side = -1 if c < 0 else 1
    at = lambda u, v: (x + u * c - v * side * s, y + u * s + v * side * c)
    grip = [(x - 28, y), (x + 28, y), (x + 24, y + 105), (x - 24, y + 105)] if away else [at(-32, 10), at(26, 10), at(6, 130), at(-58, 130)]
    draw.polygon(grip, fill=(150, 30, 40), outline=(20, 20, 24))
    draw.polygon([at(-50, -46), at(length - 50, -46), at(length - 50, 14), at(-50, 14)], fill=METAL, outline=(150, 150, 165))


def limb(draw, a, b, c, radii, colour):
    blob(draw, [(*b, radii[1]), (*c, radii[2])], colour)
    blob(draw, [(*a, radii[0]), (*b, radii[1])], colour)


def shoe(draw, ankle, toe, colour):
    blob(draw, [(*ankle, 36), (*toe, 20)], tuple(int(v * .55) for v in colour))


# Measured on the standing picture (idle), from joint to joint: the cuts keep these. `seen`: the near right leg of the approved front shot is
# a tenth longer than in idle, the far left one a little shorter, and the back views go towards that.
THIGH, SHIN, UPPER_ARM, FOREARM, TORSO, HEAD, HAIR_LENGTH = 480, 560, 377, 313, 660, 335, 930


def knee(hip, ankle, side, seen):
    """Where the knee has to be for both bones to keep their length. side 1 bends to the right of the picture."""
    thigh, shin = THIGH * seen, SHIN * seen
    dx, dy = ankle[0] - hip[0], ankle[1] - hip[1]
    far = math.hypot(dx, dy)
    if far >= thigh + shin:
        raise SystemExit(f'the leg is too short: {far:.0f} > {thigh + shin:.0f}')
    along = (thigh ** 2 - shin ** 2 + far ** 2) / (2 * far)
    out = math.sqrt(max(0, thigh ** 2 - along ** 2)) * side
    return hip[0] + (dx * along + dy * out) / far, hip[1] + (dy * along - dx * out) / far


# r: her right, orange. l: her left, blue. Legs: knee, ankle, toe. Arms: shoulder, elbow, hand. gun: x, y, angle, length
CUTS = {
    'rise_1': dict(title='컷 1  무릎으로 일어서며 총을 가슴 앞으로, 시선은 오른쪽', hip=(765, 1800), waist=(815, 1560), neck=(925, 1185), head=(975, 1005), look='side',
                   hips=((795, 1880), (870, 1835)), r=((1145, 2225), (640, 2285), (430, 2395)), l=((1225, 2180), (690, 2200), (440, 2255)),
                   ra=((800, 1265), (845, 1605), (1120, 1450)), la=((1035, 1265), (1150, 1560), (1140, 1440)), gun=(1150, 1405, 62, 230),
                   hair=((890, 1000, 110), (760, 1330, 95), (660, 1700, 60)), order='l la r torso skirt head ra gun'),
    'rise_2': dict(title='컷 2  돌면서 왼손으로 상판을 짚고 일어남', hip=(700, 1410), waist=(760, 1160), neck=(915, 790), head=(965, 625), look='back',
                   hips=((800, 1420), (610, 1420)), r=(None, (820, 2235), (880, 2400)), l=(None, (395, 2060), (490, 2200)), bend=(1, 1), seen=(1.0, .9),
                   ra=((1035, 850), (1175, 1180), (1195, 890)), la=((770, 830), (520, 1020), (500, 740)), gun=(1195, 850, 84, 210),
                   hair=((960, 615, 118), (850, 900, 120), (700, 1390, 65)), order='la l r gun torso skirt ra head'),
    'rise_3': dict(title='컷 3  무릎을 펴며 상판에 기대고 총을 올림', hip=(665, 1190), waist=(710, 930), neck=(885, 575), head=(925, 400), look='back',
                   hips=((770, 1190), (570, 1190)), r=(None, (820, 2235), (880, 2400)), l=(None, (395, 2060), (490, 2200)), bend=(1, 1), seen=(1.06, .92),
                   ra=((1010, 650), (1235, 785), (1145, 535)), la=((700, 640), (870, 740), (1085, 560)), gun=(1125, 490, 88, 170),
                   hair=((920, 395, 125), (830, 680, 125), (700, 1080, 65)), order='la l gun r torso ra skirt head'),
    'left_40': dict(stand=True, turned=650, title='왼쪽 깊이 40도, 골반과 발도 왼쪽으로', hip=(680, 960), waist=(650, 790), neck=(640, 490), head=(625, 310), look='back left',
                    ra=((830, 560), (760, 730), (390, 470)), la=((500, 560), (330, 735), (360, 490)), gun=(360, 430, 128, 205),
                    hair=((630, 305, 125), (690, 600, 125), (740, 860, 65)), order='la gun ra torso skirt head'),
    'left_20': dict(hem=.22, title='왼쪽 20도, 골반과 발도 조금 왼쪽으로', hip=(650, 1000), waist=(650, 790), hips=((745, 1130), (570, 1130)),
                    l=((525, 1640), (470, 2175), (460, 2335)), r=((775, 1625), (825, 2170), (800, 2325)), neck=(800, 460), head=(830, 290), look='back left',
                    ra=((950, 540), (900, 735), (610, 440)), la=((620, 540), (480, 715), (580, 470)), gun=(590, 385, 108, 150),
                    hair=((830, 285, 125), (770, 580, 125), (690, 760, 65)), order='r l la gun ra torso skirt head'),
    'right_20': dict(stand=True, title='오른쪽 20도', hip=(620, 960), waist=(645, 790), neck=(940, 480), head=(985, 305), look='back right',
                     ra=((1080, 560), (1290, 725), (1275, 455)), la=((770, 520), (980, 700), (1240, 490)), gun=(1270, 405, 70, 150),
                     hair=((975, 300, 125), (850, 590, 125), (690, 800, 65)), order='la gun torso ra skirt head'),
    'right_40': dict(stand=True, title='오른쪽 깊이 40도', hip=(620, 960), waist=(645, 790), neck=(1010, 520), head=(1080, 350), look='back right',
                     ra=((1130, 620), (1340, 740), (1440, 510)), la=((860, 540), (1120, 690), (1400, 540)), gun=(1445, 455, 48, 205),
                     hair=((1065, 345, 125), (900, 620, 125), (710, 820, 65)), order='la gun torso ra skirt head'),
}


FIRE = {l['name'] for l in json.loads((ART / 'cops-fire/manifest.json').read_text())['layers']}
NOT_LEGS = tuple(sorted(FIRE - {'fire_counter', 'shadow', 'fire_leg_left', 'fire_leg_right'}))
NOT_SKIRT = tuple(sorted(FIRE - {'fire_skirt', 'fire_waist', 'fire_lacing'}))


for cut in CUTS.values():
    for i, side in enumerate('rl'):
        if 'seen' in cut:
            cut[side] = (knee(cut['hips'][i], cut[side][1], cut['bend'][i], cut['seen'][i]), *cut[side][1:])


@lru_cache(None)
def figure(name):
    p = CUTS[name]
    image = built('cops-fire', NOT_LEGS).copy() if p.get('stand') and not p.get('turned') else counter().copy()
    mirrored = lambda picture: ImageChops.offset(picture.transpose(Image.FLIP_LEFT_RIGHT), 2 * p['turned'] - SIZE[0], 0)      # the lower body of the front shot, turned the other way
    if p.get('turned'):
        image.alpha_composite(mirrored(built('cops-fire', NOT_LEGS + ('fire_counter',))))
    elif p.get('stand'):
        image = Image.alpha_composite(Image.new('RGBA', SIZE, (200, 202, 214, 255)), image)
    draw = ImageDraw.Draw(image)
    hip, waist, neck = p['hip'], p['waist'], p['neck']
    back = p['look'].startswith('back')

    def leg(side, colour):
        knee, ankle, toe = p[side]
        from_hip = p['hips']['rl'.index(side)]
        shoe(draw, ankle, toe, colour)
        limb(draw, from_hip, knee, ankle, (112, 72, 40), colour)

    def torso():
        blob(draw, [(*p['ra'][0], 62), (*p['la'][0], 62), (*waist, 112)], SHIRT)
        blob(draw, [(*waist, 114), ((waist[0] * 3 + hip[0]) / 4, (waist[1] * 3 + hip[1]) / 4, 116)], (78, 74, 88))
        blob(draw, [(*neck, 46), ((neck[0] + p['head'][0]) / 2, (neck[1] + p['head'][1]) / 2, 42)], SKIN)

    def skirt():
        if p.get('stand'):
            lower = built('cops-fire', NOT_SKIRT)
            image.alpha_composite(mirrored(lower) if p.get('turned') else lower)
            return
        low = p.get('hem', .5)
        thighs = [(hip[0] * (1 - low) + p[s][0][0] * low, hip[1] * (1 - low) + p[s][0][1] * low) for s in 'rl']
        blob(draw, [(*waist, 112), (hip[0] - 45, hip[1], 150), (hip[0] + 45, hip[1], 150), *[(x, y, 104) for x, y in thighs]], SKIRT)
        blob(draw, [(*waist, 114), ((waist[0] * 2 + hip[0]) / 3, (waist[1] * 2 + hip[1]) / 3, 118)], (78, 74, 88))

    def head():
        x, y = p['head']
        if back:
            blob(draw, [(x, y, 130), (x, y + 40, 112)], SKIN)
            blob(draw, p['hair'][:2], HAIR)
            blob(draw, p['hair'][1:], HAIR)
            blob(draw, [(x, y - 20, 138)], HAIR)
            way = {'back': 1, 'back left': -1, 'back right': 1}[p['look']]
            draw.ellipse((x + way * 112 - 24, y + 5, x + way * 112 + 24, y + 75), fill=SKIN, outline=(110, 80, 75), width=5)
        else:
            blob(draw, [(x, y, 135), (x + 40, y + 70, 78)], SKIN)
            blob(draw, [(x - 30, y - 40, 132), (x - 70, y + 50, 90)], HAIR)
            for dx in (45, 118):
                draw.ellipse((x + dx - 17, y + 14, x + dx + 17, y + 44), fill=(190, 24, 40))

    if not back:
        blob(draw, p['hair'][:2], HAIR)
        blob(draw, p['hair'][1:], HAIR)
    for item in p['order'].split():
        if item in 'rl':
            leg(item, RIGHT if item == 'r' else LEFT)
        elif item in ('ra', 'la'):
            colour = RIGHT if item == 'ra' else LEFT
            limb(draw, *p[item], (58, 44, 32), colour)
            blob(draw, [(*p[item][2], 46)], colour)
        elif item == 'gun':
            pistol(draw, *p['gun'], away=p.get('stand') or name in ('rise_3', 'left_20'))
        else:
            dict(torso=torso, skirt=skirt, head=head)[item]()
    return image


def ease(a, b, t):
    u = min(1, max(0, (t - a) / (b - a)))
    return u * u * (3 - 2 * u)


def along(t, keys):
    """Values from one key to the next, soft at both ends."""
    for (a, v), (b, w) in zip(keys, keys[1:]):
        if t <= b:
            return [x + (y - x) * ease(a, b, t) for x, y in zip(v, w)]
    return list(keys[-1][1])


GUN = [(0, (1050, 1935, -48)), (.2, (950, 1640, 40)), (.66, (950, 1640, 40)), (.72, (948, 1622, 43)), (.8, (945, 1640, 24)), (1.02, (945, 1640, 24)), (1.08, (945, 1632, 30)), (1.35, (1050, 1935, -48))]
HAND = [(0, (1000, 1890)), (.16, (1000, 1890)), (.34, (770, 1850)), (.42, (770, 1835)), (.60, (1075, 1850)), (.72, (1050, 1790)), (.86, (1010, 1585)), (.97, (930, 1610)), (1.35, (1000, 1890))]
STEPS = [(0, '총을 가슴 앞으로 올림'), (.2, '빈 탄창이 떨어짐, 시선은 주머니로'), (.42, '새 탄창을 꺼내 올림'), (.66, '탄창을 밀어 넣음 (철컥), 총을 봄'), (.8, '슬라이드 철컥, 시선은 오른쪽으로'), (1.05, '다시 무릎 위로 내림')]


# where she looks (-1 her pouch, 1 over the counter to the enemy, 0 down at the pistol) and how far the upper body leans, -1 to the left of the picture
LOOK = [(0, (0,)), (.1, (0,)), (.2, (-1,)), (.42, (-1,)), (.52, (0,)), (.74, (0,)), (.84, (1,)), (1.12, (1,)), (1.35, (0,))]
SWAY = [(0, (0,)), (.05, (0,)), (.32, (-1,)), (.44, (-1,)), (.66, (.55,)), (.84, (.7,)), (.97, (1,)), (1.12, (.6,)), (1.35, (0,))]
HIP, NECK, FLOOR = (853, 1859), (808, 1390), 2400


def jolt(t):
    """The body gives a little at both clicks."""
    return sum(math.exp(-(t - at) / .05) for at in (.72, .98) if t >= at)


@lru_cache(None)
def cover_group(names):
    every = [l['name'] for l in json.loads((ART / 'cops-cover/manifest.json').read_text())['layers']]
    return built('cops-cover', tuple(n for n in every if n not in names))


def turned_about(image, pivot, degrees, dx=0, dy=0):
    if abs(degrees) < .01 and not dx and not dy:
        return image
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    x, y = pivot
    return image.transform(image.size, Image.AFFINE, (c, s, x - c * (x + dx) - s * (y + dy), -s, c, y + s * (x + dx) - c * (y + dy)), Image.BILINEAR)


def shifted_hips(image, dx, dy):
    """The legs stay on the floor; the higher up, the more they go with the hips."""
    k, tall = dx / (FLOOR - HIP[1]), 1 - dy / (FLOOR - HIP[1])
    return image.transform(image.size, Image.AFFINE, (1, k, -k * FLOOR, 0, 1 / tall, FLOOR * (1 - 1 / tall)), Image.BILINEAR)


def spun(point, pivot, degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    u, v = point[0] - pivot[0], point[1] - pivot[1]
    return pivot[0] + u * c - v * s, pivot[1] + u * s + v * c


def reload(t):
    look, lean = along(t, LOOK)[0], 3.6 * along(t, SWAY)[0]
    nod = 7 * along(max(0, t - .03), LOOK)[0] + 1.2 * jolt(t)      # the eyes go first, the head follows
    # the weight goes to the other side as she reaches, a moment before the upper body, and sinks a little at both clicks
    hx = -20 * along(min(LOAD, t + .04), SWAY)[0] * (1 - ease(LOAD - .2, LOAD, t))
    hy = 4 * abs(hx) / 20 + 7 * jolt(t)
    on = lambda point: tuple(a + b for a, b in zip(spun(point, HIP, lean), (hx, hy)))
    image = counter().copy()
    image.alpha_composite(cover_group(('shadow',)))
    image.alpha_composite(turned_about(cover_group(('cover_hair_back',)), NECK, .5 * lean + .25 * nod, on(NECK)[0] - NECK[0]))
    image.alpha_composite(shifted_hips(cover_group(('cover_lower',)), hx, hy))
    image.alpha_composite(turned_about(cover_group(('cover_torso',)), HIP, lean, hx, hy))
    face = cover_group(('cover_head',)).copy()
    for name, left, right, down in (('cover_iris_right', 13, 3.5, (5, 1.4)), ('cover_iris_left', 8, 3, (2, 1))):
        move = look * (right if look > 0 else left)
        face.alpha_composite(turned_about(cover_group((name,)), (0, 0), 0, move, look * down[0 if look < 0 else 1]))
    face.alpha_composite(cover_group(('cover_lids',)))
    image.alpha_composite(turned_about(face, NECK, lean + nod, on(NECK)[0] - NECK[0], on(NECK)[1] - NECK[1] + 3 * jolt(t)))
    draw = ImageDraw.Draw(image)
    x, y, angle = along(t, GUN)
    (x, y), angle = on((x, y)), angle - lean
    hand = on(along(t, HAND))

    def magazine(mx, my, turn):
        c, s = math.cos(math.radians(turn)), -math.sin(math.radians(turn))
        draw.polygon([(mx + u * c - v * s, my + u * s + v * c) for u, v in ((-24, -65), (24, -65), (24, 65), (-24, 65))], fill=(210, 176, 92), outline=(60, 44, 16))

    limb(draw, on((1000, 1500)), on((1085, 1745 - 30 * ease(.72, .86, t) * (1 - ease(.98, 1.2, t)))), hand, (52, 42, 30), LEFT)
    if .2 < t < .52:
        fall = t - .2
        magazine(x + 85 + 60 * fall, y + 130 + 3000 * fall * fall, angle + 150 * fall)
    if .4 < t < .72:
        turn = 40 * ease(.44, .6, t)
        magazine(hand[0] - 55 * math.sin(math.radians(turn)), hand[1] - 55 * math.cos(math.radians(turn)), turn)
    pistol(draw, x, y, angle)
    if .8 < t < 1.02:
        pull = ease(.86, .97, t) if t < .98 else 0
        c, s = math.cos(math.radians(angle)), -math.sin(math.radians(angle))
        draw.polygon([(x + u * c - v * s, y + u * s + v * c) for u, v in ((-50 - 45 * pull, -48), (140 - 45 * pull, -48), (140 - 45 * pull, -20), (-50 - 45 * pull, -20))], fill=(120, 124, 140))
    blob(draw, [(*hand, 42)], LEFT)
    limb(draw, on((675, 1500)), on((705, 1790 - 40 * ease(0, .2, t) * (1 - ease(1.08, 1.35, t)))), (x - 25, y + 45), (62, 46, 32), RIGHT)
    blob(draw, [(x - 15, y + 55, 46)], RIGHT)
    return image


def shot(name):
    if name in CUTS:
        return figure(name)
    image = counter().copy()
    image.alpha_composite(built('cops-cover' if name == 'cover' else 'cops-fire'))
    return image


shot = lru_cache(None)(shot)


def scenes():
    """name, seconds, label, speed"""
    cuts = ['rise_1', 'rise_2', 'rise_3']
    yield 'cover', 1.0, '엄폐 (완성 그림)', 1
    for cut in cuts:
        yield cut, T1 / 3, '일어서기', 1
    yield 'fire', .9, '정면 사격 (완성 그림)', 1
    for name in ('left_20', 'left_40', 'left_20', 'fire', 'right_20', 'right_40', 'right_20', 'fire'):
        yield name, .5, CUTS[name]['title'] if name in CUTS else '정면', 1
    for cut in cuts[::-1]:
        yield cut, T1 / 3, '다시 숨기', 1
    yield 'reload', LOAD, '재장전', 1
    yield 'cover', .8, '엄폐', 1
    for cut in cuts:
        yield cut, .9, CUTS[cut]['title'], .05
    yield 'fire', .6, '정면 사격 (완성 그림)', .05
    yield 'reload', LOAD * 3, None, 1 / 3
    yield 'cover', .5, '엄폐', 1


def frame(image, label, speed):
    picture, image = image.convert('RGB').resize((832, 1248), Image.LANCZOS), Image.new('RGB', (832, 1340))
    image.paste(picture, (0, 92))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 832, 92), fill=(24, 24, 32))
    draw.text((24, 12), label, font=ImageFont.truetype(FONT, 30, index=6), fill='white')
    draw.text((24, 53), '게임 속도 그대로' if speed == 1 else '천천히 보기', font=ImageFont.truetype(FONT, 22), fill=(190, 190, 206))
    for x, colour, text in ((590, RIGHT, '오른팔·오른다리'), (590, LEFT, '왼팔·왼다리')):
        y = 20 if colour == RIGHT else 54
        draw.ellipse((x, y, x + 20, y + 20), fill=colour)
        draw.text((x + 30, y - 4), text, font=ImageFont.truetype(FONT, 21), fill='white')
    return image


def step(t):
    return [text for start, text in STEPS if start <= t][-1]


def sheet():
    stills = [(name, shot(name), CUTS[name]['title'] if name in CUTS else {'cover': '엄폐', 'fire': '정면'}[name]) for name in
              ('cover', 'rise_1', 'rise_2', 'rise_3', 'fire', 'left_40', 'left_20', 'right_20', 'right_40')]
    stills += [('reload', reload(t), step(t)) for t in (.3, .55, .74, .95)]
    page = Image.new('RGB', (5 * 416, 3 * 624), (200, 202, 214))
    for i, (_, image, label) in enumerate(stills):
        row, column = (0, i) if i < 5 else (1, i - 5) if i < 9 else (2, i - 9)
        small = image.convert('RGB').resize((416, 624), Image.LANCZOS)
        ImageDraw.Draw(small).text((10, 8), label, font=ImageFont.truetype(FONT, 17, index=6), fill=(10, 10, 20))
        page.paste(small, (416 * column, 624 * row))
    page.save(OUT / 'cops_skeleton.png')


def film():
    command = [imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '832x1340', '-r', '60', '-i', '-',
               '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'veryfast', '-movflags', '+faststart', str(OUT / 'cops_skeleton.mp4')]
    pipe = subprocess.Popen(command, stdin=subprocess.PIPE)
    clock = done = 0
    for name, seconds, label, speed in scenes():
        start, clock = clock, clock + seconds
        still = None if name == 'reload' else frame(shot(name), label, speed).tobytes()
        while done / 60 < clock - 1e-6:
            t = (done / 60 - start) * LOAD / seconds
            pipe.stdin.write(still or frame(reload(t), label or '재장전  ' + step(t), speed).tobytes())
            done += 1
    pipe.stdin.close()
    pipe.wait()
    print(done, 'frames', round(done / 60, 2), 's')


if __name__ == '__main__':
    sheet()
    if '--sheet' not in sys.argv:
        film()
