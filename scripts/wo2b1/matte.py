"""WO-0002B.1 — chroma matting for INDEPENDENTLY generated part artworks.

Each part was generated as its own artwork on a flat chroma-key green plate.
This script only removes that flat plate (and, for the eye parts, the flat skin
plate the eye artwork was drawn on) and cleans the alpha edge. It never touches
a composited master: there is no cropping, segmentation or inpainting of a
finished full artwork anywhere in this pipeline.

usage: python3 scripts/wo2b1/matte.py <name> [--skin]
"""
import sys, os, json
import numpy as np
from PIL import Image, ImageFilter

RAW = "assets/wo-0002b1/raw"
OUT = "public/parts"
TARGET_SKIN = (254, 216, 190)   # measured on the head part forehead


def key_color(img):
    """Estimate the flat plate colour from the four corners."""
    h, w, _ = img.shape
    pad = max(4, min(h, w) // 60)
    corners = np.concatenate([
        img[:pad, :pad].reshape(-1, 3), img[:pad, -pad:].reshape(-1, 3),
        img[-pad:, :pad].reshape(-1, 3), img[-pad:, -pad:].reshape(-1, 3)])
    return np.median(corners, axis=0)


def matte(name, skin=False):
    src = Image.open(os.path.join(RAW, name + ".png")).convert("RGB")
    img = np.asarray(src).astype(np.float32)
    key = key_color(img)

    # green dominance relative to the plate key colour
    chroma = img[:, :, 1] - np.maximum(img[:, :, 0], img[:, :, 2])
    key_chroma = key[1] - max(key[0], key[2])          # ~255 for pure green plate
    if key_chroma < 60:
        # full-frame plate (the background part) — no chroma plate to remove
        Image.fromarray(img.astype(np.uint8), "RGB").save(
            os.path.join(OUT, name + ".png"))
        print(json.dumps({"part": name, "file": os.path.join(OUT, name + ".png"),
                          "size": (img.shape[1], img.shape[0]), "plate": "none"}))
        return
    lo, hi = key_chroma * 0.42, key_chroma * 0.78       # soft matte band
    alpha = np.clip((hi - chroma) / (hi - lo), 0.0, 1.0)
    alpha[chroma >= hi] = 0.0

    # unpremultiply against the plate so hair strands keep their own colour
    a = np.clip(alpha, 0.0, 1.0)[:, :, None]
    fg = (img - (1.0 - a) * key[None, None, :]) / np.maximum(a, 0.02)
    fg = np.clip(fg, 0, 255)

    # despill: on every partially transparent edge pixel the green plate must
    # never survive, otherwise a bright green fringe shows against the face.
    g = fg[:, :, 1]
    cap = np.maximum(fg[:, :, 0], fg[:, :, 2]) + 2.0
    edge = np.clip((1.0 - alpha) * 3.0, 0.0, 1.0)
    fg[:, :, 1] = np.where(g > cap, g + (cap - g) * np.maximum(edge, 0.0), g)
    # hard remove any residual green cast (the character palette has no green)
    g2 = fg[:, :, 1]
    hard = np.maximum(fg[:, :, 0], fg[:, :, 2]) + 2.0
    fg[:, :, 1] = np.minimum(g2, hard)

    if skin:
        # The eye artworks were painted on their own flat skin plate. Remove
        # only that flat plate colour and keep the drawn features, so the eye
        # part is a clean transparent overlay that sits on the head's face.
        plate = np.median(fg[alpha > 0.5], axis=0)
        dist = np.linalg.norm(fg - plate[None, None, :], axis=2)
        import cv2
        core = (dist > 26.0).astype(np.uint8)
        core = cv2.dilate(core, np.ones((9, 9), np.uint8))
        core = cv2.GaussianBlur(core.astype(np.float32), (0, 0), 2.0)
        alpha = alpha * np.clip(dist / 22.0, 0.0, 1.0) * np.clip(core, 0.0, 1.0)
        alpha[alpha < 0.45] = 0.0                 # drop plate noise
        # keep only the real drawn clusters (iris / sclera / lashes / brows)
        import cv2
        n_lab, lab, stats, _ = cv2.connectedComponentsWithStats((alpha > 0.2).astype(np.uint8), 8)
        keep = np.zeros_like(alpha)
        for i in range(1, n_lab):
            if stats[i, cv2.CC_STAT_AREA] >= 500:
                keep[lab == i] = 1.0
        alpha = alpha * keep
        fg = np.where((alpha < 0.02)[:, :, None], 0, fg)

    al = Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8), "L")
    # sub-pixel feather only: the plate edge is crisp, so a 1px blur is enough
    al = al.filter(ImageFilter.GaussianBlur(0.7))
    arr = np.array(al, dtype=np.uint8, copy=True)
    arr[arr < 20] = 0

    rgba = np.dstack([fg.astype(np.uint8), arr])
    out = Image.fromarray(rgba, "RGBA")

    bbox = out.getbbox()
    if bbox:
        out = out.crop(bbox)
    # shave faint plate haze rows / columns left on the crop border, so a part
    # never draws a hairline across the scene where its own artwork ends
    a2 = np.asarray(out)[:, :, 3]
    top, bot, left, right = 0, a2.shape[0], 0, a2.shape[1]
    while bot - top > 4 and a2[top, :].max() < 90:
        top += 1
    while bot - top > 4 and a2[bot - 1, :].max() < 90:
        bot -= 1
    while right - left > 4 and a2[:, left].max() < 90:
        left += 1
    while right - left > 4 and a2[:, right - 1].max() < 90:
        right -= 1
    out = out.crop((left, top, right, bot))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".png")
    out.save(path)
    cover = (np.asarray(out)[:, :, 3] > 200).mean()
    print(json.dumps({"part": name, "file": path, "size": out.size,
                      "opaque_ratio": round(float(cover), 3)}))


if __name__ == "__main__":
    name = sys.argv[1]
    matte(name, skin="--skin" in sys.argv)
