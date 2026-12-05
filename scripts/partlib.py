"""Shared helpers for building character part textures (PIL / numpy / cv2)."""
import numpy as np
import cv2
from scipy import ndimage as ndi
from PIL import Image

BG = np.array([105.0, 105.0, 105.0])


def load(path):
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float32)


def figure_alpha(rgb, bg=BG, t0=10.0, t1=30.0, conn_t=12.0):
    """Soft alpha for a figure painted on a flat background.

    * background = the flat colour *connected to the border* (a tight flood, so dark
      hair that merely resembles the grey is never eaten)
    * the antialiased rim gets a smooth distance ramp
    * small near-grey patches fully enclosed inside the figure are the gaps the artist
      left between hair strands; they must stay transparent, otherwise they read as
      grey blobs once the character sits on a dark backdrop.
    Everything else is opaque.
    """
    dist = np.linalg.norm(rgb - bg[None, None, :], axis=2)
    near = dist < conn_t
    lab, _ = ndi.label(near)
    border = np.unique(np.concatenate([lab[0, :], lab[-1, :], lab[:, 0], lab[:, -1]]))
    border = border[border != 0]
    conn = np.isin(lab, border)

    ramp = np.clip((dist - t0) / (t1 - t0), 0.0, 1.0)
    a = np.where(conn, ramp, 1.0).astype(np.float32)

    mx = rgb.max(axis=2)
    mn = rgb.min(axis=2)
    neutral = ((mx - mn) < 11.0) & (mx < 145.0) & (mx > 70.0)
    gap = neutral & ~conn & (dist < 16.0)
    a = np.where(gap, ramp * 0.9, a)

    # smooth the 1px stairstep of the flood boundary
    a = cv2.GaussianBlur(a, (0, 0), 0.6)
    return np.clip(a, 0.0, 1.0)


def bleed_rgb(rgb, a, iterations=10, thresh=0.02):
    """Push colour of opaque pixels outwards into transparent pixels so that
    bilinear filtering / mip-like resampling never picks up dark fringes."""
    out = rgb.copy()
    known = a > thresh
    for _ in range(iterations):
        if known.all():
            break
        k = known.astype(np.float32)
        # weighted average of known neighbours
        acc = np.zeros_like(out)
        wsum = np.zeros_like(k)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0:
                    continue
                ky = np.roll(k, dy, axis=0)
                kx = np.roll(k, dx, axis=1)
                w = ky * kx
                shifted = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
                acc += shifted * w[..., None]
                wsum += w
        new = (~known) & (wsum > 0)
        out[new] = acc[new] / wsum[new][..., None]
        known = known | new
    return out


def soft_mask(mask, feather):
    m = mask.astype(np.float32)
    if feather <= 0:
        return m
    return cv2.GaussianBlur(m, (0, 0), feather)


def save_rgba(path, rgb, alpha):
    a = np.clip(alpha * 255.0 + 0.5, 0, 255).astype(np.uint8)
    rgba = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), a])
    Image.fromarray(rgba, "RGBA").save(path, optimize=True)


def checker(n=64):
    y, x = np.mgrid[0:n, 0:n]
    c = ((x // 8 + y // 8) % 2).astype(np.float32)
    return (0.55 + 0.25 * c)[..., None] * 255.0


def preview(path_out, layers, scale=0.5):
    """Composite RGBA layers (back to front) over a checkerboard."""
    base = None
    for p in layers:
        im = np.asarray(Image.open(p).convert("RGBA")).astype(np.float32)
        if base is None:
            h, w = im.shape[:2]
            chk = np.tile(checker(32), (h // 32 + 1, w // 32 + 1, 1))[:h, :w]
            base = chk
        a = im[..., 3:4] / 255.0
        base = im[..., :3] * a + base * (1 - a)
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    if scale != 1.0:
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
    img.save(path_out)
