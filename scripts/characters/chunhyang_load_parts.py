"""The separated pieces of Chunhyang's seated pistol poses: arms without a gun, and the gun as body, slide and magazine.

The received arms cover BOX of the character canvas; the gun sheet has a scale of its own. Every piece is cut once and placed on the canvas.
"""
import math

import numpy as np
from PIL import Image
from scipy import ndimage as nd

from build_hyangdani import ROOT
from build_hyangdani_cops import H, W, xx, yy

SRC = ROOT / 'sources/chunhyang/gemini-pistol/load'
BOX = 540, 1320, 1300, 2460          # the part of the canvas that the arm pictures show
GUN = .1435                          # canvas pixels for one pixel of the gun sheet
SLIDE = 26, 352                      # where the slide sits on the body, in pixels of the sheet
blur = lambda mask, size=1.5: nd.gaussian_filter(mask.astype(float), size)


def keyed(name):
    """One received picture without its green; the star of the picture service goes too."""
    a = np.asarray(Image.open(SRC / f'{name}.png').convert('RGB')).astype(float)
    most = np.maximum(a[..., 0], a[..., 2])
    alpha = np.clip(1 - (a[..., 1] - most - 20) / 90, 0, 1)
    alpha = np.clip(blur(nd.grey_erosion(alpha, size=3), .7) * 1.15 - .1, 0, 1)
    a[..., 1] = np.minimum(a[..., 1], most)
    return a, alpha


def pieces(alpha, smallest=20000):
    """Masks of the separate things in a picture, from the top down."""
    labels, count = nd.label(alpha > .3)
    found = [n + 1 for n, size in enumerate(nd.sum(alpha > .3, labels, range(1, count + 1))) if size > smallest]
    masks = [nd.binary_dilation(labels == n, iterations=2) for n in found]
    return sorted(masks, key=lambda m: np.where(m)[0].mean())


def onto(colour, alpha, matrix):
    """A picture on the character canvas. `matrix` (a, b, c, d, e, f) leads from picture to canvas: x' = a x + b y + c."""
    a, b, c, d, e, f = matrix
    k = math.sqrt(abs(a * e - b * d))
    data = np.dstack([colour * alpha[..., None], alpha * 255])
    if k < 1:      # soften first, so that shrinking keeps clean lines
        data = np.dstack([nd.gaussian_filter(data[..., i], .42 / k) for i in range(4)])
    inverse = np.linalg.inv([[a, b, c], [d, e, f], [0, 0, 1]])
    x, y = (inverse[i, 0] * xx + inverse[i, 1] * yy + inverse[i, 2] for i in (0, 1))
    out = np.dstack([nd.map_coordinates(data[..., i], (y, x), order=1, cval=0) for i in range(4)])
    m = (out[..., 3] / 255).clip(0, 1)
    m[m < .004] = 0
    return (out[..., :3] / np.maximum(m, 1e-3)[..., None]).clip(0, 255), m


def arm(name):
    colour, alpha = keyed(name)
    mask = max(pieces(alpha), key=lambda m: m.sum())
    k = (BOX[2] - BOX[0]) / colour.shape[1]
    return onto(colour, alpha * mask, (k, 0, BOX[0], 0, k, BOX[1]))


def gun(at, angle):
    """Body, slide and magazine as three canvas pictures. `at` is the top of the grip on the canvas; the magazine sits in the grip."""
    colour, alpha = keyed('load_gun')
    slide, body, magazine = sorted(sorted(pieces(alpha), key=lambda m: -m.sum())[:3], key=lambda m: np.where(m)[0].min())
    c, s = math.cos(math.radians(angle)) * GUN, math.sin(math.radians(angle)) * GUN
    grip = 640, 760                  # of the sheet

    def place(mask, dx=0, dy=0, turn=0, about=(0, 0)):
        t = math.radians(turn)
        m = np.array([[math.cos(t), -math.sin(t), 0], [math.sin(t), math.cos(t), 0], [0, 0, 1]])
        m[:2, 2] = np.array(about) - m[:2, :2] @ np.array(about) + (dx, dy)
        g = np.array([[c, -s, at[0] - c * grip[0] + s * grip[1]], [s, c, at[1] - s * grip[0] - c * grip[1]], [0, 0, 1]]) @ m
        return onto(colour, alpha * mask, g[:2].ravel())
    return {'body': place(body), 'slide': place(slide, *SLIDE), 'mag': place(magazine, *MAG)}


MAG = -1500, 0
HAND_SHIFT, HAND_TURN = (104, 2), 8    # of the hand below the grip
ELBOW = 741, 1800                    # the joint of the right arm
CUT = .93, .37                       # the line across the elbow: what lies on this side of it is the forearm
ROUND = 50


def split(image, joint=ELBOW, side=CUT, radius=ROUND, away=0):
    """Upper arm and forearm of one drawing. Both keep a round end at the joint, so that no gap opens when the forearm turns.
    With `away` the corners at the inner bend are cut off by so many pixels; `crook` lies under both and turns half as far."""
    colour, alpha = image
    u = (xx - joint[0]) * side[0] + (yy - joint[1]) * side[1]
    cap = np.clip((radius - np.hypot(xx - joint[0], yy - joint[1])) / 2, 0, 1)
    return (colour, alpha * np.maximum(np.clip(.5 - (u + away) / 3, 0, 1), cap)), (colour, alpha * np.maximum(np.clip((u - away) / 3 + .5, 0, 1), cap))


def crook(image, joint=ELBOW, radius=92):
    return image[0], image[1] * np.clip((radius - np.hypot(xx - joint[0], yy - joint[1])) / 4, 0, 1)


def outlined(image, width=2.6, ink=(126, 62, 58)):
    """An edge that was inside the drawing gets the thin line that the others have."""
    colour, alpha = image
    rim = np.clip(width - nd.distance_transform_edt(alpha > .5), 0, 1)[..., None] * .85
    return colour * (1 - rim) + np.array(ink) * rim, alpha


def moved(image, dx=0.0, dy=0.0, turn=0.0, about=(0, 0), scale=1.0):
    colour, alpha = image
    c, s = math.cos(math.radians(turn)) * scale, math.sin(math.radians(turn)) * scale
    x, y = about
    return onto(colour, alpha, (c, -s, x - c * x + s * y + dx, s, c, y - s * x - c * y + dy))


def stacked(back, front):
    (c, a), (d, b) = back, front
    total = b + a * (1 - b)
    return (d * b[..., None] + c * (a * (1 - b))[..., None]) / np.maximum(total, 1e-3)[..., None], total


def arm_under_grip(shift=HAND_SHIFT, turn=HAND_TURN):
    """The left arm that pushes the magazine in. It was drawn with a long forearm; here the forearm comes towards us, so the hand lies over its near end."""
    colour, alpha = arm('load_arm_left_mag')
    wrist = 540 + 512 * .8444, 1320 + 535 * .8444
    u = (xx - wrist[0]) * .97 + (yy - wrist[1]) * .25
    lower = (yy > 1660) & ((xx < 992) | (yy > 1752))      # without the shoulder and the upper arm
    hand = colour, alpha * np.clip(.5 - u / 3, 0, 1) * lower
    rest = colour, alpha * np.maximum(np.clip((u - 50) / 3, 0, 1), ~lower)
    colour, alpha = stacked(rest, moved(hand, *shift, turn, wrist))
    # the old outline of the forearm now runs over its near end
    x0, y0, x1, y1 = 1054, 1736, 1104, 1778
    near = colour[y0:y1, x0:x1]
    grey = nd.binary_dilation((near.max(-1) - near.min(-1) < 38) & (xx[y0:y1, x0:x1] < 1063), iterations=2)
    smooth = nd.median_filter(near, (31, 31, 1))
    colour[y0:y1, x0:x1] = np.where(grey[..., None], near, nd.gaussian_filter(smooth, (4, 4, 0)))
    return colour, alpha * max(pieces(alpha, 300), key=lambda m: m.sum())


GRIP, GUN_TURN, UP = (999, 1596), -5.5, 60      # where the pistol is with the arm up, and how far the forearm goes up from the cover pose


def held_low(painted):
    """The cover pose with hand and pistol apart: (arm without its hand, hand, pistol). The received hand runs softly into the forearm."""
    _, lower = split(arm('load_arm_right'), away=8)
    along = ((xx - ELBOW[0]) * .857 - (yy - ELBOW[1]) * .515 - 120) / 80
    down = lambda image: moved(image, turn=UP, about=ELBOW)
    hand = down((lower[0], lower[1] * ease(along)))
    bare = painted[0], painted[1] * (1 - ease(((xx - 737) * .88 + (yy - 1800) * .47 - 205) / 30))
    pieces_ = gun(GRIP, GUN_TURN)
    return bare, hand, down(stacked(stacked(pieces_['mag'], pieces_['body']), pieces_['slide']))


def ease(t):
    t = t.clip(0, 1)
    return t * t * (3 - 2 * t)
