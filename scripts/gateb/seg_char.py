"""Gate B — character silhouette (GrabCut seeded by a hand-drawn outline)."""
import numpy as np, cv2
from PIL import Image

SRC = '/workspace/downloads/pkpilot0023-gate-b/master-candidate.png'
OUT = 'scripts/gateb'

im = np.asarray(Image.open(SRC).convert('RGB'))
H, W = im.shape[:2]
bgr = cv2.cvtColor(im, cv2.COLOR_RGB2BGR)

poly = np.array([
    (560, 88), (700, 110), (800, 170), (880, 250), (905, 400), (960, 620),
    (940, 860), (975, 1060), (900, 1105), (760, 1125), (560, 1135),
    (380, 1125), (270, 1090), (245, 960), (255, 720), (290, 480),
    (360, 300), (450, 170),
], np.int32)

mask = np.full((H, W), cv2.GC_BGD, np.uint8)
cv2.fillPoly(mask, [poly], cv2.GC_PR_FGD)
# definite foreground: face core + chest core + hair masses well inside the outline
for cx, cy, r in [(560, 380, 40), (600, 760, 90), (420, 300, 40), (780, 280, 40),
                  (340, 800, 40), (860, 800, 30)]:
    cv2.circle(mask, (cx, cy), r, cv2.GC_FGD, -1)
# definite background: four corners plus window area
mask[:60, :] = cv2.GC_BGD
mask[:, :70] = cv2.GC_BGD
mask[:, W-60:] = cv2.GC_BGD
mask[H-120:, :] = cv2.GC_BGD

bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
cv2.grabCut(bgr, mask, None, bgd, fgd, 5, cv2.GC_INIT_WITH_MASK)
alpha = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)

# recover soft hair edges: remove small islands, close holes, feather
alpha = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
n, lab, stats, _ = cv2.connectedComponentsWithStats(alpha, 8)
keep = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
alpha = np.where(lab == keep, 255, 0).astype(np.uint8)

Image.fromarray(alpha).save(f'{OUT}/mask_char_raw.png')

# debug overlay
ov = im.copy()
green = np.zeros_like(im); green[..., 1] = 255
ov = np.where(alpha[..., None] > 0, (0.55 * ov + 0.45 * green).astype(np.uint8), ov)
Image.fromarray(ov).save(f'{OUT}/debug_char_overlay.png')
print('done', alpha.mean() / 255)
