#!/usr/bin/env python3
"""PKPilot0023 — WO-0004 · 2단계: 민얼굴 베이스 위에 올릴 눈 3상태·입 파츠.

전제 (1단계 산출물, 승인됨)
  head.blank.png / hair_front.blank.png / hair_side.blank.png
  → 얼굴에 눈·눈썹·속눈썹·입이 없고, 지움 영역 밖은 승인 마스터와 비트 동일.

이 단계의 원칙
  파츠는 '얼굴에 그려진 것'만 담는다. 피부·머리카락은 밑에 깔린 베이스가 그대로
  보여 주고, 파츠는 그 위에 얹히는 얇은 그림층이다. 그래서
    · 경계 이음매가 생길 수 없다 (피부를 두 번 칠하지 않는다),
    · 상태를 바꿔도 이전 상태의 눈이 남을 수 없다 (각 상태는 자기 그림만 갖는다).

  각 상태의 '그림'은 승인 마스터/B 마스터 계열 생성본에서 뽑는다:
    open   : 승인 마스터 원본 픽셀 (베이스와의 차분 = 마스터에만 있는 눈·입)
    half   : assets/wo-0003/gen/eyes_half.png   (마스터에서 반쯤 감은 상태로 생성)
    closed : assets/wo-0003/gen/eyes_closed.png (마스터에서 감은 상태로 생성)
  생성본은 ECC 부분 아핀으로 베이스 좌표계에 재정합한 뒤(scale ≈0.997),
  베이스와의 차분이 큰 픽셀 = 그 상태의 그림 만 알파로 남긴다.

출력  public/parts/stage2-<hash>/{eyes_*,mouth}.png 및 public/parts/manifest.json
재현   python3 scripts/wo3/stage2_parts.py
"""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
ASSETS = os.path.join(ROOT, 'assets', 'wo-0003')
GEN = os.path.join(ASSETS, 'gen')
PARTS = os.path.join(ROOT, 'public', 'parts')
WORK = os.path.join(ROOT, 'work', 'stage2')
os.makedirs(WORK, exist_ok=True)

MANIFEST = Path(PARTS, 'manifest.json')
MAN = json.loads(MANIFEST.read_text(encoding='utf-8'))
cv2.setNumThreads(1)
cv2.ocl.setUseOpenCL(False)
GENERATED = {}
# 1단계에서 승인된 민얼굴 베이스 — 이제 정식 파츠 이름으로 들어가 있다
BLANK = {'head': 'parts/head.png',
         'hair_front': 'parts/hair_front.png',
         'hair_side': 'parts/hair_side.png'}

EYE_RECT = (452, 352, 292, 200)
MOUTH_RECT = (507, 500, 96, 74)
# Approved Open contains a narrow strand missing from the rebuilt hair/head overlap.
# Preserve its exact RGBA in all eye states, away from the moving outer lashes.
RIGHT_HAIR_PATCH = [(705, 499), (712, 501), (711, 515), (707, 532),
                    (699, 537), (695, 530), (700, 516)]


def rgba(path):
    return np.array(Image.open(os.path.join(ROOT, path)).convert('RGBA'), np.float32)


M = np.array(Image.open(os.path.join(ASSETS, 'master.png')).convert('RGB'), np.float32)
H, W = M.shape[:2]

# ------------------------------------------------------------------ 베이스 합성
base = np.zeros((H, W, 3), np.float32)
hair_a = np.zeros((H, W), np.float32)
for L in MAN['layers']:
    if L['name'] in ('eyes', 'mouth'):
        continue
    src = BLANK.get(L['name'], L['src'])
    im = rgba('public/' + src)
    x, y = L['rect'][0], L['rect'][1]
    layer = np.zeros((H, W, 4), np.float32)
    layer[y:y + im.shape[0], x:x + im.shape[1]] = im
    a = layer[:, :, 3:4] / 255.0
    base = layer[:, :, :3] * a + base * (1 - a)
    if L['name'].startswith('hair'):
        hair_a[y:y + im.shape[0], x:x + im.shape[1]] = np.maximum(
            hair_a[y:y + im.shape[0], x:x + im.shape[1]], im[:, :, 3] / 255.0)
base = np.clip(base, 0, 255)

bx, by, bw, bh = EYE_RECT
base_band = base[by:by + bh, bx:bx + bw]
mx, my, mw, mh = MOUTH_RECT

# 입 영역은 눈 파츠에서 뺀다 (입은 별도 레이어)
mouth_zone = np.zeros((bh, bw), bool)
mouth_zone[max(0, my - by + 6):my - by + mh - 6, max(0, mx - bx + 6):mx - bx + mw - 6] = True


def band_alpha(d, t0, t1):
    return np.clip((d - t0) / float(t1), 0.0, 1.0)


def smooth_offset(delta, weight, sigma=26.0):
    """피부 픽셀에서만 잰 (베이스 - 생성본) 차이를 부드럽게 메워 만든 색 보정장."""
    num = cv2.GaussianBlur(delta * weight[..., None].astype(np.float32), (0, 0), sigma)
    den = cv2.GaussianBlur(weight.astype(np.float32), (0, 0), sigma)[..., None]
    return num / np.maximum(den, 1e-4)


def luma(img):
    return 0.299 * img[..., 0] + 0.587 * img[..., 1] + 0.114 * img[..., 2]


def border_ramp(h, w, px=1.5):
    """파츠 rect 테두리에서 알파를 0으로 떨어뜨린다 — rect 경계에 걸친 1px 선이 보이지 않게."""
    yy = np.minimum(np.arange(h) + 0.5, np.arange(h)[::-1] + 0.5)[:, None]
    xx = np.minimum(np.arange(w) + 0.5, np.arange(w)[::-1] + 0.5)[None, :]
    return np.clip(np.minimum(yy, xx) / px, 0.0, 1.0)


def save_part(name, rgba_img):
    rgba_img = rgba_img.copy()
    rgba_img[:, :, 3] *= border_ramp(rgba_img.shape[0], rgba_img.shape[1])
    data = io.BytesIO()
    Image.fromarray(np.clip(rgba_img, 0, 255).astype(np.uint8)).save(data, format='PNG', optimize=True)
    GENERATED[name] = data.getvalue()


# ------------------------------------------------------------------ open (마스터)
d_open = np.abs(M[by:by + bh, bx:bx + bw] - base_band).max(2)
a_open = band_alpha(d_open, 4.0, 5.0)
a_open[mouth_zone] = 0.0
open_rgba = np.dstack([M[by:by + bh, bx:bx + bw], a_open * 255.0])
save_part('eyes_open', open_rgba)
patch = Image.new('1', (bw, bh))
ImageDraw.Draw(patch).polygon([(x - bx, y - by) for x, y in RIGHT_HAIR_PATCH], fill=1)
right_hair = np.asarray(patch)
print(f'open   : alpha>0 {int((a_open > 0.02).sum())} px, full {int((a_open > 0.98).sum())}')

# 눈 그림이 있을 수 있는 자리: open 파츠(마스터 원본)의 실제 눈·속눈썹 영역을 넓혀 둔 것.
# half/closed 생성본에는 얼굴에 그어진 머리카락 그늘이 마스터와 미세하게 달라, 그 위에 얹으면
# 가닥이 두 겹으로 보인다. 눈 자리 밖은 아예 받지 않는다.
eye_area = (d_open > 20).astype(np.uint8)
eye_area = cv2.morphologyEx(eye_area, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
n_e, lab_e, st_e, _ = cv2.connectedComponentsWithStats(eye_area, 8)
keep_e = np.zeros_like(eye_area)
for i in range(1, n_e):
    if st_e[i, cv2.CC_STAT_AREA] >= 200:
        keep_e |= (lab_e == i).astype(np.uint8)
eye_area = cv2.dilate(keep_e, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (29, 29)))
print(f'eye area: {int(eye_area.sum())} px')

# ------------------------------------------------------------------ half / closed
PLATE = {'half': 'eyes_half.png', 'closed': 'eyes_closed.png'}
reports = {}
for st, fn in PLATE.items():
    P = np.array(Image.open(os.path.join(GEN, fn)).convert('RGB'), np.float32)
    if P.shape[:2] != (bh, bw):
        P = cv2.resize(P, (bw, bh), interpolation=cv2.INTER_LANCZOS4)
    # 얼굴(눈 제외) 구조로 부분 아핀 재정합
    mask = np.full((bh, bw), 255, np.uint8)
    for r in [(-10, 10, 130, 140), (140, 80, 262, 190), (60, 150, 140, 200)]:
        mask[max(0, r[1]):r[3], max(0, r[0]):r[2]] = 0
    g1 = cv2.cvtColor(base_band.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
    g2 = cv2.cvtColor(P.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
    warp = np.eye(2, 3, dtype=np.float32)
    cc, warp = cv2.findTransformECC(g1, g2, warp, cv2.MOTION_AFFINE,
                                    (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 400, 1e-8),
                                    inputMask=mask)
    Pw = cv2.warpAffine(P, warp, (bw, bh), flags=cv2.INTER_LANCZOS4 + cv2.WARP_INVERSE_MAP,
                        borderMode=cv2.BORDER_REPLICATE)
    # 색 보정: 생성본과 베이스의 피부 톤 차이를 저주파장으로 맞춘다
    ha = hair_a[by:by + bh, bx:bx + bw]
    bb = base_band
    skin = ((bb[..., 0] - bb[..., 2]) > 16) & (luma(bb) > 140) & (ha < 0.35)
    skin = cv2.erode(cv2.dilate(skin.astype(np.uint8), np.ones((3, 3), np.uint8)),
                     np.ones((3, 3), np.uint8)).astype(bool)
    Pn = Pw + smooth_offset(bb - Pw, skin)
    # 그림(어두운 획) = 베이스보다 어두운 픽셀. 피부 하이라이트(따뜻하고 밝은 픽셀)는 제외.
    dl = luma(bb) - luma(Pn)
    warm = (Pn[..., 0] - Pn[..., 2]) > 8
    a = band_alpha(dl, 4.0, 10.0)
    a[(dl < -6) & warm] = 0.0
    # 홍채·흰자는 색으로 잡는다(밝은 라벤더 하이라이트 포함, 피부와 구분되는 보라 계열)
    iris = ((Pn[..., 2] - Pn[..., 0]) > 7) & (luma(Pn) < 235)
    iris = cv2.morphologyEx(iris.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    a = np.maximum(a, np.clip((np.abs(Pn[..., 2] - Pn[..., 0]) - 7) / 8.0, 0, 1) * iris)
    # 머리카락이 덮는 곳에는 그림을 얹지 않는다. 생성본의 가닥은 마스터 가닥과 1~2px
    # 어긋나 있어서, 그 위에 얹으면 가닥이 두 겹(이중선)으로 보인다. 반투명 가닥 밑으로
    # 비치던 속눈썹은 이 상태에서만 살짝 끊기지만, 두 겹 가닥보다 훨씬 눈에 덜 띈다.
    a *= (ha <= 0.02)
    # 가닥 밑에서도 되살릴 것: 속눈썹과 홍채. 가닥 자체는 dl≈40(반투명 머리카락이 피부보다
    # 살짝 어두움)이고 홍채는 80~120, 속눈썹은 150+라서 70을 경계로 가른다.
    a = np.maximum(a, np.clip((dl - 70) / 12.0, 0, 1) * 0.92)
    a *= (eye_area > 0)
    a[mouth_zone] = 0.0
    rgba_img = np.dstack([Pn, a * 255.0])
    rgba_img[right_hair] = open_rgba[right_hair]
    save_part('eyes_' + st, rgba_img)
    reports[st] = {'ecc': float(cc), 'warp': warp.tolist(),
                   'alpha_px': int((a > 0.02).sum()), 'full_px': int((a > 0.98).sum())}
    print(f'{st:6s}: ecc {cc:.4f} scale {warp[0,0]:.4f} shift ({warp[0,2]:.2f},{warp[1,2]:.2f}) '
          f'alpha {int((a > 0.02).sum())} px')

# ------------------------------------------------------------------ mouth (마스터)
d_m = np.abs(M[my:my + mh, mx:mx + mw] - base[my:my + mh, mx:mx + mw]).max(2)
a_m = band_alpha(d_m, 0.8, 1.2)
save_part('mouth', np.dstack([M[my:my + mh, mx:mx + mw], a_m * 255.0]))
print(f'mouth  : alpha>0 {int((a_m > 0.02).sum())} px')

# ------------------------------------------------------------------ 상태별 합성 검증
def composite_state(state):
    """head 위, hair_side/hair_front 아래에 눈·입을 넣은 합성."""
    order_heads = [L for L in MAN['layers'] if L['name'] in ('background', 'hair_back', 'body', 'head')]
    order_hair = [L for L in MAN['layers'] if L['name'] in ('hair_side', 'hair_front', 'foreground')]
    canvas = np.zeros((H, W, 3), np.float32)

    def put(im, rect):
        nonlocal canvas
        x, y = rect[0], rect[1]
        layer = np.zeros((H, W, 4), np.float32)
        layer[y:y + im.shape[0], x:x + im.shape[1]] = im
        a = layer[:, :, 3:4] / 255.0
        canvas = layer[:, :, :3] * a + canvas * (1 - a)

    for L in order_heads:
        put(rgba('public/' + L['src']), L['rect'])
    for name, rect in ((f'eyes_{state}', EYE_RECT), ('mouth', MOUTH_RECT)):
        with Image.open(io.BytesIO(GENERATED[name])) as image:
            put(np.array(image, np.float32), rect)
    for L in order_hair:
        put(rgba('public/' + L['src']), L['rect'])
    return np.clip(canvas, 0, 255)


def zoom(img, box, s):
    x0, y0, x1, y1 = box
    c = img[y0:y1, x0:x1]
    return cv2.resize(c, ((x1 - x0) * s, (y1 - y0) * s), interpolation=cv2.INTER_LANCZOS4)


FACE = (440, 350, 750, 600)
panels = []
for st in ('open', 'half', 'closed'):
    comp = composite_state(st)
    err = np.abs(comp[by:by + bh, bx:bx + bw] - M[by:by + bh, bx:bx + bw]).max(2)
    print(f'{st:6s}: composite vs master in band — mean {err.mean():.2f} p50 {np.percentile(err,50):.1f} '
          f'p99 {np.percentile(err,99):.1f} max {err.max():.0f}')
    z = zoom(comp.astype(np.uint8), FACE, 3)
    bar = np.full((30, z.shape[1], 3), 24, np.uint8)
    cv2.putText(bar, f'{st}', (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (240, 240, 240), 1, cv2.LINE_AA)
    panels.append(np.vstack([bar, z]))
    cv2.imwrite(os.path.join(WORK, f'comp_{st}.png'), cv2.cvtColor(comp.astype(np.uint8), cv2.COLOR_RGB2BGR))
gap = np.full((panels[0].shape[0], 6, 3), 30, np.uint8)
cv2.imwrite(os.path.join(WORK, 'states_row.png'),
            cv2.cvtColor(np.hstack([panels[0], gap, panels[1], gap, panels[2]]), cv2.COLOR_RGB2BGR))

json.dump({'eye_rect': EYE_RECT, 'mouth_rect': MOUTH_RECT, 'states': reports},
          open(os.path.join(WORK, 'stage2_report.json'), 'w'), ensure_ascii=False, indent=1)
def sha(data):
    return hashlib.sha256(data).hexdigest()


def asset_entry(data, rect, layer, require_rgba=False):
    x, y, w, h = rect
    if not (0 <= x < x + w <= W and 0 <= y < y + h <= H):
        raise ValueError(f'{layer}: outside stage: {rect}')
    with Image.open(io.BytesIO(data)) as image:
        if image.format != 'PNG' or image.size != (w, h):
            raise ValueError(f'{layer}: invalid PNG or dimensions: {image.size}')
        if require_rgba and image.mode != 'RGBA':
            raise ValueError(f'{layer}: generated PNG must contain RGBA channels')
        pixels = image.convert('RGBA')
        alpha_min, alpha_max = pixels.getchannel('A').getextrema()
        if alpha_max == 0 or (layer != 'background' and alpha_min == 255):
            raise ValueError(f'{layer}: unexpected alpha range: {alpha_min}, {alpha_max}')
        return {
            'layer': layer, 'rect': list(rect), 'pngMode': image.mode,
            'alphaRange': [alpha_min, alpha_max],
            'sha256': sha(data), 'rgbaSha256': sha(pixels.tobytes()),
        }


def publish():
    if (MAN['stage']['w'], MAN['stage']['h']) != (W, H):
        raise ValueError('Approved master dimensions do not match the stage')
    generation = sha(b''.join(GENERATED[name] for name in sorted(GENERATED)))
    directory = f'stage2-{generation}'
    eyes = {state: f'parts/{directory}/eyes_{state}.png' for state in ('open', 'half', 'closed')}
    mouth = f'parts/{directory}/mouth.png'
    order = ['background', 'hair_back', 'body', 'head', 'eyes', 'mouth',
             'hair_side', 'hair_front', 'foreground']
    existing = {layer['name']: layer for layer in MAN['layers']}
    if len(existing) != len(MAN['layers']) or set(existing) - set(order):
        raise ValueError('Invalid or duplicate layer names')
    existing['eyes'] = {**existing.get('eyes', {}), 'name': 'eyes', 'src': eyes['open'],
                        'states': eyes, 'rect': EYE_RECT, 'sway': 0}
    existing['mouth'] = {**existing.get('mouth', {}), 'name': 'mouth', 'src': mouth,
                         'rect': MOUTH_RECT, 'sway': 0}
    assets = {}
    sources = [Path(ASSETS, 'master.png'), Path(ROOT, 'public', MAN['reference'])]
    sources.extend(Path(GEN, plate) for plate in PLATE.values())
    layers = []
    for z, name in enumerate(order):
        layer = existing[name]
        fixed = name in ('background', 'foreground')
        hair_weight = min(float(layer['sway']), 0.55) if name.startswith('hair_') else 0
        layer.update(z=z, motion={'breath': int(not fixed), 'hair': hair_weight})
        layers.append(layer)
        for path in layer.get('states', {'default': layer['src']}).values():
            generated = name in ('eyes', 'mouth')
            if generated:
                data = GENERATED[Path(path).stem]
            else:
                source = Path(ROOT, 'public', path)
                sources.append(source)
                data = source.read_bytes()
            assets[path] = asset_entry(data, layer['rect'], name, require_rgba=generated)

    script = Path(__file__)
    manifest = {**MAN, 'eyeStates': eyes, 'layers': layers, 'assets': assets,
                'pipeline': 'WO-0005 · B master · Stage 2 independent eyes and mouth',
                'generation': {
                    'sources': {str(path.resolve().relative_to(Path(ROOT))): sha(path.read_bytes())
                                for path in sources},
                    'script': str(script.resolve().relative_to(Path(ROOT))),
                    'scriptSha256': sha(script.read_bytes()),
                    'configuration': {
                        'openAlpha': [4.0, 5.0], 'mouthAlpha': [0.8, 1.2],
                        'ecc': {'motion': 'affine', 'iterations': 400, 'epsilon': 1e-8},
                        'png': {'mode': 'RGBA', 'optimize': True},
                        'workers': 1, 'opencl': False,
                        'eyeRect': list(EYE_RECT), 'mouthRect': list(MOUTH_RECT),
                        'sharedOuterHairPolygon': RIGHT_HAIR_PATCH,
                    },
                    'versions': {'opencv': cv2.__version__, 'numpy': np.__version__,
                                 'pillow': Image.__version__},
                }}
    encoded = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
    target = Path(PARTS, directory)
    with TemporaryDirectory(prefix='.stage2-', dir=PARTS) as temp:
        workspace = Path(temp)
        staged = workspace / directory
        staged.mkdir()
        for name, data in GENERATED.items():
            (staged / f'{name}.png').write_bytes(data)
        try:
            staged.rename(target)
        except OSError:
            if not target.is_dir():
                raise
        # Publish the manifest only after its complete immutable generation exists.
        for name, data in GENERATED.items():
            if (target / f'{name}.png').read_bytes() != data:
                raise ValueError(f'Generation already exists with different content: {name}')
        if MANIFEST.read_bytes() != encoded:
            candidate = workspace / 'manifest.json'
            candidate.write_bytes(encoded)
            candidate.replace(MANIFEST)
    print(f'Published {directory}: {len(assets)} verified PNGs; manifest SHA-256 {sha(encoded)}')


publish()
