"""Build the separated transparent PNG parts for PKPilot0023 from the painted plates.

Layering (back -> front):
  hair_back  : master hair silhouette below the jaw, drawn behind the body
  body       : torso/neck/collar. Colour = master, except *under the hair* where the
               hair-removed plate is used, so the figure stays continuous at rest.
               Alpha = silhouette of the hair-removed plate (the true torso).
  head       : face + bangs + braids + side locks (master), soft bottom edge
  hair_front : master hair over the torso (moves above everything)
  eyes_*     : thin band around the eyes, pixel aligned to the head

Every moving layer keeps a generous overlap with its neighbours so a few pixels
of deformation never opens a gap.
"""
import sys, json, os
sys.path.insert(0, "/workspace/work/PKPilot0023/scripts")
import numpy as np, cv2
from scipy import ndimage as ndi
from PIL import Image
from partlib import *

ROOT = "/workspace/work/PKPilot0023"
SRC = f"{ROOT}/assets-src"
OUT = f"{ROOT}/public/parts"
os.makedirs(OUT, exist_ok=True)

master = load(f"{SRC}/cand1.png")
under0 = load(f"{SRC}/body_under_edit.png")
closed0 = load(f"{SRC}/eyes_closed_edit.png")
half0 = load(f"{SRC}/eyes_half_edit.png")
H_, W_ = master.shape[:2]


def align(a, b, exclude, blur=40):
    ga = cv2.cvtColor(a.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    gb = cv2.cvtColor(b.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    win = np.ones_like(ga, np.float32)
    for y0, y1, x0, x1 in exclude:
        win[y0:y1, x0:x1] = 0.0
    win = cv2.GaussianBlur(win, (0, 0), blur)
    (dx, dy), resp = cv2.phaseCorrelate(ga * win, gb * win)
    print(f"  align dx={dx:+.2f} dy={dy:+.2f} resp={resp:.3f}")
    return cv2.warpAffine(b, np.float32([[1, 0, -dx], [0, 1, -dy]]), (W_, H_),
                          flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)


print("aligning plates")
closed = align(master, closed0, [(250, 520, 0, W_)])
half = align(master, half0, [(250, 520, 0, W_)])
under = align(master, under0, [(0, 620, 0, W_)])

# ---------------- masks ----------------
a_m = figure_alpha(master)
a_u = figure_alpha(under)

hsv = cv2.cvtColor(master.astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
Hh, Ss, Vv = hsv[..., 0], hsv[..., 1] / 255.0, hsv[..., 2] / 255.0
B, G = master[..., 2], master[..., 1]
purple = (B - G >= 7) & (Vv > 0.18)
lav = (Hh >= 108) & (Hh <= 178) & (Ss < 0.72) & (Vv > 0.18)
# cool/neutral bright pixels: white specular highlights inside the hair mass, which
# the hue test misses because near-white has no stable hue
cool = (B >= G - 1) & (Vv > 0.42) & (Ss < 0.40)
hair = ((purple | lav | cool) & (a_m > 0.4)).astype(np.uint8)
hair = cv2.morphologyEx(hair, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
hair = cv2.morphologyEx(hair, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
hair = ndi.binary_fill_holes(hair).astype(np.uint8)
hair = cv2.dilate(hair, np.ones((5, 5), np.uint8)) > 0     # generous: never expose a seam

yy = np.arange(H_)[:, None].astype(np.float32)
def fade(y0, y1):
    """0 at/below y0, 1 at/above y1 (soft cut that opens downward)"""
    return np.clip((yy - y0) / (y1 - y0), 0, 1)

hair_low = hair & (yy >= 540)

# body colour: master everywhere; the hair-removed reconstruction is used only deep
# inside the hair mass, so every soft/translucent hair edge still recomposites to the
# original painting exactly (no smudge, no seam at rest).
hair_core = cv2.erode(hair.astype(np.uint8), np.ones((13, 13), np.uint8)) > 0
body_rgb = master.copy()
body_rgb[hair_core] = under[hair_core]
# body alpha: the master figure silhouette from the neck down. Using the painting's own
# matte (instead of the hair-removed plate's) guarantees the torso never shows a hole.
body_a = np.clip(a_m * fade(600, 645), 0, 1)

# hair_back: whole hair mass below the jaw, drawn behind the body
hb_a = np.clip(soft_mask(hair_low.astype(np.float32), 2.0) * a_m, 0, 1) * fade(545, 620)
# head: master above the jaw
head_a = np.clip(soft_mask((a_m * (1.0 - fade(660, 725))).astype(np.float32), 3.0), 0, 1)
# hair_front: master hair over the torso
hf_a = np.clip(soft_mask(hair_low.astype(np.float32), 2.0) * a_m, 0, 1) * fade(565, 640)

# ---------------- eye band ----------------
diff_c = np.linalg.norm(closed - master, axis=2)
diff_h = np.linalg.norm(half - master, axis=2)
BAND = (462, 332, 380, 180)          # x, y, w, h around both eyes
bx, by, bw, bh = BAND
band = np.zeros((H_, W_), np.float32)
band[by:by + bh, bx:bx + bw] = 1.0
band = cv2.GaussianBlur(band, (0, 0), 14)
eye_core = (((diff_c > 24) | (diff_h > 24)) & (band > 0.55))
eye_core = cv2.morphologyEx(eye_core.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
eye_core = cv2.dilate(eye_core, np.ones((9, 9), np.uint8)) > 0
eye_a = cv2.GaussianBlur(eye_core.astype(np.float32), (0, 0), 3.5)
eye_a = np.clip(eye_a * 1.5, 0, 1) * band
print("eye band cov", (eye_a > 0.5).sum())

def bbox(a, pad=32):
    ys, xs = np.where(a > 0.004)
    y0, y1 = max(0, ys.min() - pad), min(H_, ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(W_, xs.max() + pad + 1)
    return int(x0), int(y0), int(x1 - x0), int(y1 - y0)

layers = []
def emit(name, rgb, alpha, z, note=""):
    # 32px of *transparent* padding around the content: the renderer draws a mesh over
    # this rect, so an edge vertex that the displacement field pushes a little never
    # stretches real pixels (that used to smear cut edges into ghost rectangles).
    x, y, w, h = bbox(alpha)
    sub = rgb[y:y + h, x:x + w]
    suba = alpha[y:y + h, x:x + w]
    rgb_b = bleed_rgb(sub.copy(), suba, iterations=44)
    save_rgba(f"{OUT}/{name}.png", rgb_b, suba)
    bytes_ = os.path.getsize(f"{OUT}/{name}.png")
    layers.append({"name": name, "src": f"parts/{name}.png", "rect": [x, y, w, h], "z": z, "note": note})
    print(f"{name:14s} rect={x},{y},{w},{h}  {bytes_/1024:.0f} KB")

emit("hair_back", master, hb_a, 0, "뒷머리 - 몸 뒤")
emit("body", body_rgb, body_a, 1, "상체/의상/목")
emit("head", master, head_a, 2, "얼굴/머리")
emit("hair_front", master, hf_a, 3, "앞/옆머리")
emit("eyes_open", master, eye_a, 4, "eye band - open")
emit("eyes_half", master * (1 - eye_a[..., None]) + half * eye_a[..., None], eye_a, 4, "eye band - half")
emit("eyes_closed", master * (1 - eye_a[..., None]) + closed * eye_a[..., None], eye_a, 4, "eye band - closed")

# ---------------- hair weight map (512) ----------------
crown_y = 70.0
fall = np.clip((yy - crown_y) / (1180.0 - crown_y), 0, 1) ** 1.30
w = hair.astype(np.float32) * fall
# the face never follows the hair field
w[300:600, 440:840] = 0.0
w = cv2.GaussianBlur(w, (0, 0), 14.0)
w512 = cv2.resize(w, (512, 512), interpolation=cv2.INTER_AREA)
Image.fromarray((np.clip(w512, 0, 1) * 255).astype(np.uint8)).save(f"{OUT}/hairmask.png")
print("hairmask 512 ok")

# ---------------- rest pose verification -------------
# Re-composite every part over the original flat grey (the colour the painting was
# made on) and compare with the source plate. Any part that eats or adds pixels shows
# up here, which is the objective test for "경계가 벌어지거나 누끼가 깨지지 않는가".
flat = np.full((H_, W_, 3), 105.0, np.float32)
for layer in sorted(layers, key=lambda l: l["z"]):
    if layer["name"] in ("eyes_half", "eyes_closed"):
        continue  # only one eye state is on screen at a time
    im = np.asarray(Image.open(f"{OUT}/{layer['name']}.png").convert("RGBA")).astype(np.float32)
    x, y, w_, h_ = layer["rect"]
    a = im[..., 3:4] / 255.0
    sub = flat[y:y + h_, x:x + w_]
    flat[y:y + h_, x:x + w_] = im[..., :3] * a + sub * (1 - a)
diff = np.abs(flat - master).max(axis=2)
stats = {
    "mean": float(diff.mean()),
    "p99": float(np.percentile(diff, 99)),
    "frac_over_16": float((diff > 16).mean() * 100),
    "frac_over_40": float((diff > 40).mean() * 100),
}
print("rest-pose recomposite vs source:", json.dumps(stats))
Image.fromarray(np.clip(diff * 3, 0, 255).astype(np.uint8)).resize((627, 627), Image.LANCZOS).save(f"{SRC}/verify_diff.png")
Image.fromarray(np.clip(flat, 0, 255).astype(np.uint8)).resize((627, 627), Image.LANCZOS).save(f"{SRC}/verify_rest.png")

manifest = {
    "stage": {"w": W_, "h": H_},
    "layers": sorted(layers, key=lambda l: l["z"]),
    "eyeStates": {"open": "eyes_open", "half": "eyes_half", "closed": "eyes_closed"},
    "crownY": crown_y,
}
with open(f"{OUT}/manifest.json", "w") as f:
    json.dump(manifest, f, indent=1, ensure_ascii=False)
print("manifest written")

# ---------------- debug composites ----------------
def composite(names, out, scale=0.55, bg=None):
    base = None
    for n in names:
        im = np.asarray(Image.open(f"{OUT}/{n}.png").convert("RGBA")).astype(np.float32)
        rgba = np.zeros((H_, W_, 4), np.float32)
        L = next(l for l in layers if l["name"] == n)
        x, y, w_, h_ = L["rect"]
        rgba[y:y + h_, x:x + w_] = im
        if base is None:
            base = np.zeros((H_, W_, 3), np.float32) if bg is None else np.full((H_, W_, 3), bg, np.float32)
            if bg is None:
                base = np.tile(checker(40), (H_ // 40 + 1, W_ // 40 + 1, 1))[:H_, :W_]
        a = rgba[..., 3:4] / 255.0
        base = rgba[..., :3] * a + base * (1 - a)
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    img.resize((int(W_ * scale), int(H_ * scale)), Image.LANCZOS).save(out)

composite(["hair_back", "body", "head", "hair_front", "eyes_open"], f"{SRC}/dbg_rest.png")
composite(["hair_back", "body", "head", "hair_front", "eyes_closed"], f"{SRC}/dbg_rest_closed.png")
composite(["hair_back", "body", "head", "hair_front", "eyes_closed"], f"{SRC}/dbg_rest_closed_face.png", 1.0)
# and the same with no hair in front, to inspect the body plate that hides underneath
composite(["hair_back", "body", "head", "eyes_open"], f"{SRC}/dbg_nofront.png")

for n in ("body", "head", "hair_front", "hair_back"):
    im = Image.open(f"{OUT}/{n}.png")
    bg = Image.new("RGB", im.size, (44, 34, 52))
    bg.paste(im, (0, 0), im)
    s = 0.45
    bg.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS).save(f"{SRC}/dbg_part_{n}.png")
print("debug previews ok")
