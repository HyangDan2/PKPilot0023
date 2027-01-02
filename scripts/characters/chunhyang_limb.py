"""Bend a drawn arm at its joints without cutting it: every point follows the two bones next to it, so elbow and wrist stay closed."""
import math

import numpy as np
from scipy import ndimage as nd

from build_hyangdani_cops import H, W

STEP = 7


def ease(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def bone(a, b, p, q, turn=0.0):
    """Matrix that leads the bone a-b to p-q. Only the length changes, the arm stays as wide as it was drawn."""
    u, v = np.subtract(b, a), np.subtract(q, p)
    k = np.hypot(*v) / np.hypot(*u)
    s, t = math.atan2(u[1], u[0]), math.atan2(v[1], v[0]) + math.radians(turn)
    R = lambda w: np.array([[math.cos(w), -math.sin(w)], [math.sin(w), math.cos(w)]])
    m = R(t) @ np.diag([k, 1]) @ R(-s)
    return np.column_stack([m, np.array(p) - m @ np.array(a)])


def turned(about, angle, to=None):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    m = np.array([[c, -s], [s, c]])
    return np.column_stack([m, np.array(about if to is None else to) - m @ np.array(about)])


def across(point, a, joint, b, soft):
    """0 on the side of bone a-joint, 1 on the side of joint-b, soft around the joint."""
    u, v = np.subtract(joint, a), np.subtract(b, joint)
    n = u / np.hypot(*u) + v / np.hypot(*v)
    n = n / max(np.hypot(*n), 1e-6)
    return ease(((point - joint) @ n) / (2 * soft) + .5)


def bent(image, matrices, weights):
    """The picture with its points moved; weights(points) gives one row for every matrix."""
    colour, alpha = image
    ys, xs = np.where(alpha > .02)
    x0, x1, y0, y1 = xs.min() - 3, xs.max() + STEP + 3, ys.min() - 3, ys.max() + STEP + 3
    gx, gy = np.arange(x0, x1 + STEP, STEP), np.arange(y0, y1 + STEP, STEP)
    P = np.stack(np.meshgrid(gx, gy), -1).astype(float).reshape(-1, 2)
    w = weights(P)
    Q = sum(w[i][:, None] * (P @ m[:, :2].T + m[:, 2]) for i, m in enumerate(matrices))
    data = np.dstack([colour * alpha[..., None], alpha * 255])
    nx, used = len(gx), nd.maximum_filter(alpha, STEP * 2 + 1) > .02
    mapx, mapy = np.full((H, W), -9.0), np.full((H, W), -9.0)
    for j in range(len(gy) - 1):
        for i in range(nx - 1):
            a = j * nx + i
            cy, cx = int(min(H - 1, gy[j] + STEP / 2)), int(min(W - 1, gx[i] + STEP / 2))
            if not used[cy, cx]:
                continue
            for tri in ((a, a + 1, a + nx), (a + 1, a + nx + 1, a + nx)):
                q, p = Q[list(tri)], P[list(tri)]
                lo, hi = np.floor(q.min(0)).astype(int), np.ceil(q.max(0)).astype(int) + 1
                lo, hi = np.maximum(lo, 0), np.minimum(hi, (W, H))
                T = np.column_stack([q[1] - q[0], q[2] - q[0]])
                d = T[0, 0] * T[1, 1] - T[0, 1] * T[1, 0]
                if abs(d) < 1e-6 or (hi <= lo).any():
                    continue
                X, Y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]))
                dx, dy = X - q[0, 0], Y - q[0, 1]
                s, t = (T[1, 1] * dx - T[0, 1] * dy) / d, (T[0, 0] * dy - T[1, 0] * dx) / d
                ok = (s > -.02) & (t > -.02) & (s + t < 1.02)
                mapx[Y[ok], X[ok]] = p[0, 0] + s[ok] * (p[1, 0] - p[0, 0]) + t[ok] * (p[2, 0] - p[0, 0])
                mapy[Y[ok], X[ok]] = p[0, 1] + s[ok] * (p[1, 1] - p[0, 1]) + t[ok] * (p[2, 1] - p[0, 1])
    out = np.zeros((H, W, 4))
    ys, xs = np.where(mapx > -5)
    for c in range(4):
        out[ys, xs, c] = nd.map_coordinates(data[..., c], (mapy[ys, xs], mapx[ys, xs]), order=1, cval=0)
    m = (out[..., 3] / 255).clip(0, 1)
    return (out[..., :3] / np.maximum(m, 1e-3)[..., None]).clip(0, 255), m


def elbow(image, joint, side, angle, soft=46):
    """Only the forearm turns. `side` points from the joint to the forearm side."""
    n = np.array(side) / np.hypot(*side)
    def weights(P):
        k = ease(((P - joint) @ n) / (2 * soft) + .5)
        return [1 - k, k]
    return bent(image, [turned(joint, 0), turned(joint, angle)], weights)


def reach(image, drawn, wanted, soft=(40, 16)):
    """Shoulder, elbow, wrist of the drawing go to the wanted places; the hand turns by wanted[3] degrees and keeps its shape."""
    s, e, w = (np.array(p, float) for p in drawn[:3])
    S, E, U, turn = *(np.array(p, float) for p in wanted[:3]), wanted[3]
    def weights(P):
        k = across(P, s, e, w, soft[0])
        n = (w - e) / np.hypot(*(w - e))
        h = ease(((P - w) @ n) / (2 * soft[1]) + .5) * k
        return [1 - k, k - h, h]
    return bent(image, [bone(s, e, S, E), bone(e, w, E, U), turned(w, turn, U)], weights)


def wrist(image, drawn, wanted, soft=24):
    """A forearm without its upper arm: it follows the bone, and the hand turns at the wrist."""
    e, w = (np.array(p, float) for p in drawn[1:3])
    E, U, turn = wanted[1:]
    n = (w - e) / np.hypot(*(w - e))
    def weights(P):
        h = ease(((P - w) @ n) / (2 * soft) + .5)
        return [1 - h, h]
    return bent(image, [bone(e, w, E, U), turned(w, turn, U)], weights)


def follow(image, drawn, wanted, wide=75):
    """Elbow, forearm and hand move as one; the upper arm leads from the shoulder to them."""
    s, e = (np.array(p, float) for p in drawn[:2])
    n = (e - s) / np.hypot(*(e - s))
    def weights(P):
        k = np.maximum(ease(((P - s) @ n - 40) / 120), P[:, 0] < e[0] - wide)
        return [1 - k, k]
    return bent(image, [turned(s, 0, wanted[0]), turned(e, 0, wanted[1])], weights)
