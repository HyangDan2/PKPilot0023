"""The leather and the silver of Chunhyang's pistol outfit, the same on every picture of her.

The approved front shot sets the look: black leather with a dashed red seam along its edges, dull lacing holes, a thin chain at the wrist.
"""
import math

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

LUMA = np.array((.299, .587, .114))
SEAM = (126, 34, 30)
FINE = 4      # the seams are drawn this much finer than the canvas
STEP = (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)
# the seams on the two pouches, whose flaps lie inside their outline
POUCH = {
    1: (((797, 838), (794, 880), (788, 944)), ((814, 834), (812, 880), (806, 938)), ((821, 884), (816, 937), (846, 955), (853, 898)),
        ((829, 824), (829, 865), (834, 876), (846, 886), (854, 886), (856, 872), (856, 840)), ((872, 848), (871, 884), (876, 896), (888, 908), (895, 907), (896, 868)),
        ((864, 908), (859, 962), (884, 975), (890, 922))),
    -1: (((1206, 797), (1220, 815), (1230, 825), (1246, 826)), ((1222, 797), (1246, 826)), ((1234, 797), (1252, 821), (1260, 828), (1267, 828)), ((1245, 797), (1267, 826)),
         ((1236, 837), (1266, 875), (1283, 875), (1257, 842)), ((1271, 845), (1297, 876)), ((1192, 821), (1202, 808), (1258, 881), (1250, 895), (1194, 825))),
}
# the lower edge of the cincher, on both sides of the lacing
CINCHER = {
    1: (((540, 782), (554, 793), (566, 810), (592, 800), (624, 792)), ((652, 801), (658, 812), (666, 834), (690, 828), (715, 826), (745, 830), (783, 846))),
    -1: (((1118, 786), (1110, 792), (1097, 811), (1071, 802), (1039, 793)), ((1011, 803), (1005, 812), (995, 832), (970, 828), (942, 826), (915, 830), (882, 845))),
}
# no seam along the outline here: the holster has none, the others have their own
PLAIN = {1: ((300, 690, 537, 1010), (778, 800, 905, 1000), (530, 774, 790, 870)), -1: ((755, 712, 893, 1040), (1122, 760, 1330, 930), (873, 774, 1124, 870))}


def leather(colour, alpha):
    bright = np.where(np.arange(len(alpha)) > 742, 165, 100)[:, None]      # light lies on the cincher
    return (alpha > .5) & (colour @ LUMA < bright) & (colour[..., 2] - colour[..., 0] < 16)


def black(image):
    """Leather without its brown."""
    colour, alpha = image
    light = colour @ LUMA
    near = nd.binary_closing(np.pad(leather(colour, alpha), 8), iterations=4)[8:-8, 8:-8]
    grey = light[..., None] * np.array((.99, .99, 1.04))
    some = nd.gaussian_filter((near & (light < 135) & (colour[..., 2] - colour[..., 0] < 16)).astype(float), .8)[..., None]
    keep = ((light - 55) / 50).clip(0, .6)[..., None]      # the light on it stays a little warm
    return colour + (grey - colour) * some * (1 - keep), alpha


def walk(area):
    """Once round the edge of one connected area (Moore neighbours)."""
    area = np.pad(area, 1)
    here = start = tuple(np.argwhere(area)[0])
    back, path = 6, []
    for _ in range(20000):
        path.append((here[1] - 1, here[0] - 1))
        for k in range(1, 9):
            d = (back + k) % 8
            to = here[0] + STEP[d][0], here[1] + STEP[d][1]
            if area[to]:
                back, here = (d + 4) % 8, to
                break
        else:
            break
        if here == start:
            break
    return np.array(path, float)


def outlines(mask, least=250):
    """The edges of a mask, outside and round its holes."""
    for solid in (mask, ~mask):
        labels, _ = nd.label(solid)
        for n, box in enumerate(nd.find_objects(labels), 1):
            if solid is not mask and (box[0].start == 0 or box[1].start == 0):
                continue      # all around the figure
            one = labels[box] == n
            if one.sum() > least:
                yield walk(one) + (box[1].start, box[0].start)


def dashes(draw, path, closed, allowed=None, dash=7.5, gap=4.5):
    if closed:
        path = nd.gaussian_filter1d(path, 2.5, axis=0, mode='wrap')
    at = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
    for s in np.arange(gap, at[-1] - dash / 2, dash + gap):
        t = np.linspace(s, min(s + dash, at[-1]), 5)
        points = np.stack([np.interp(t, at, path[:, i]) for i in (0, 1)], 1)
        if allowed is None or all(allowed[int(round(y)), int(round(x))] for x, y in points):
            draw.line([tuple((p + .5) * FINE) for p in points], fill=255, width=6, joint='curve')


def sewn(image, side):
    """The clothes with the red seam along the edges of the leather."""
    colour, alpha = image
    light = colour @ LUMA
    solid = nd.binary_closing(leather(colour, alpha), iterations=2)
    solid = nd.binary_opening(solid, iterations=5)      # no lines of the shirt
    metal = (alpha > .5) & (light > 120) & (nd.uniform_filter(solid.astype(float), 25) > .55)
    allowed = ~nd.binary_dilation(metal, iterations=3)
    for x0, y0, x1, y1 in PLAIN[side]:
        allowed[y0:y1, x0:x1] = False
    h, w = alpha.shape
    canvas = Image.new('L', (w * FINE, h * FINE))
    draw = ImageDraw.Draw(canvas)
    for path in outlines(nd.distance_transform_edt(solid) > 5):
        dashes(draw, path, True, allowed)
    for path in POUCH[side]:
        dashes(draw, np.array(path, float), False, dash=5.5, gap=3.5)
    return stitched(image, side, canvas)


def stitched(image, side, canvas=None):
    """The seams of `canvas` and those of the cincher."""
    colour, alpha = image
    h, w = alpha.shape
    light = colour @ LUMA
    canvas = canvas or Image.new('L', (w * FINE, h * FINE))
    draw = ImageDraw.Draw(canvas)
    for path in CINCHER[side]:
        dashes(draw, np.array(path, float), False, dash=6.5, gap=4)
    seam = np.asarray(canvas.resize((w, h), Image.BOX)) / 255 * (alpha > .9)
    tone = np.array(SEAM) * (.75 + light / 130).clip(.75, 1.25)[..., None]
    return colour + (tone - colour) * (.9 * seam)[..., None], alpha


def dull(colour, area):
    """The lacing holes are no bright rings."""
    light = colour @ LUMA
    k = np.where(light > 70, (70 + (light - 70) * .25) / np.maximum(light, 1), 1)
    return colour * (1 + (k - 1) * area)[..., None]


GAP = .42      # a pistol: one heavy shot at a time


def foot(leg):
    """Where a leg stands: it turns about this point, so the shoe stays on the floor."""
    ys, xs = np.where(leg[1] > .5)
    return float(xs[ys > ys.max() - 60].mean()), float(ys.max())


def kicks(shots):
    """Three movements after each shot: of the hand (at once), of the hips (a little later, with one swing past rest) and of the knees."""
    def total(one):
        return lambda t: sum(one(t - s) for s in shots if t > s)
    hand = total(lambda u: min(1, u / .025) * math.exp(-max(0, u - .035) / .07))
    hips = total(lambda u: math.sin(min(1, u / .06) * math.pi / 2) * math.exp(-max(0, u - .06) / .11) * math.cos(max(0, u - .06) * 2 * math.pi / .36))
    knees = total(lambda u: math.sin(min(1, max(0, u - .015) / .07) * math.pi / 2) * math.exp(-max(0, u - .085) / .09))
    return hand, hips, knees


def lower(name, feet, top, hips, knees, back, sink=7):
    """The shot goes down through the hips into both legs. `back`: how far the hips move at height `top`, to the right of the picture if positive."""
    legs = {}
    for side, share in (('left', .95), ('right', 1)):
        x, y = feet[side]
        legs[f'{name}_leg_{side}.rotate'] = lambda t, share=share, y=y: math.degrees(back * share * hips(t) / (y - top))
        legs[f'{name}_leg_{side}.scale'] = lambda t, y=y: 1 - sink * knees(t) / (y - top)      # the knees give way a little
    return {**legs, f'{name}_skirt.x': lambda t: back * hips(t), f'{name}_skirt.y': lambda t: sink * knees(t)}


def tolerance(track):
    return .015 if track.endswith('rotate') else .0002 if track.endswith('scale') else .08
