"""Measure the two eye anchors in each eye state so all three states share one
placement (same inter-ocular distance, same midpoint). Writes eye-metrics.json.
"""
import json
import numpy as np
from PIL import Image


def mask_iris(rgb):
    r, g, b = rgb[:, :, 0].astype(int), rgb[:, :, 1].astype(int), rgb[:, :, 2].astype(int)
    return (b > g + 25) & (b > 60) & (r < b)


def mask_lash(rgb):
    r, g, b = rgb[:, :, 0].astype(int), rgb[:, :, 1].astype(int), rgb[:, :, 2].astype(int)
    v = rgb.max(axis=2).astype(int)
    return (v < 120) & (r >= b)


def anchors(name):
    im = Image.open(f"public/parts/{name}.png").convert("RGBA")
    a = np.asarray(im)
    rgb, al = a[:, :, :3], a[:, :, 3]
    m = (al > 160)
    mm = mask_iris(rgb) & m
    if mm.sum() < 400:                      # closed lids: use the lash line only
        lash = mask_lash(rgb) & m
        ys0, xs0 = np.where(m)
        top, bot = ys0.min(), ys0.max()
        band = np.zeros_like(m)
        band[int(top + 0.52 * (bot - top)):, :] = True
        mm = lash & band
    ys, xs = np.where(mm)
    mid = np.median(xs)
    out = []
    for side in (xs < mid, xs >= mid):
        cx, cy = xs[side].mean(), ys[side].mean()
        out.append((float(cx), float(cy)))
    d = ((out[0][0] - out[1][0]) ** 2 + (out[0][1] - out[1][1]) ** 2) ** 0.5
    center = ((out[0][0] + out[1][0]) / 2, (out[0][1] + out[1][1]) / 2)
    return {"size": [im.width, im.height], "anchors": out, "D": d,
            "center": center, "method": "iris" if mask_iris(rgb).sum() > 400 else "lash"}


if __name__ == "__main__":
    res = {}
    for n in ("eyes_open", "eyes_half", "eyes_closed"):
        res[n] = anchors(n)
        print(n, {k: (round(v, 1) if isinstance(v, float) else v) for k, v in res[n].items()})
    json.dump(res, open("public/parts/eye-metrics.json", "w"), indent=2)
