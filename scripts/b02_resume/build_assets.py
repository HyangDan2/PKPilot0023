#!/usr/bin/env python3
"""Derived parts for WO-PKP0023-B02-RESUME. Approved PNGs are never overwritten.

1. background: the shipped plate drops an unmatched generated scene inside the
   character mask, which shows as a dark character-shaped ghost once anything
   moves. Keep the master outside the character and colour-match the generated
   plate to it inside.
2. hair_back / hair_side: cuff and sleeve fragments below the hair ends were
   owned by hair layers, so they swayed with the hair and stayed behind when the
   arm moved. Hand them back to the body layer.

3. body: the head layer also holds the lower neck and collar, butted against a
   hole in the body. Extend the body a few pixels under it so the two soft edges
   no longer let the background through.

Writes public/parts/b02-resume/*.png and repoints the manifest. Re-runnable: it
always reads the original parts, never its own output.
"""
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / 'public'
OUT = PUBLIC / 'parts/b02-resume'
MANIFEST = PUBLIC / 'parts/manifest.json'
SOURCES = {name: f'parts/{name}.png' for name in ('background', 'body', 'hair_back', 'hair_side')}
ARMLESS = 'parts/raised-arm/body-without-raised-arm.png'
# Stage row below which hair layers hold no hair, only misassigned clothing.
HAIR_END = 735
# Rows and columns of the collar boundary between head and body.
COLLAR = (640, 705, 440, 700)
SIZE = (1086, 1448)


def rgba(path):
    return Image.open(path).convert('RGBA')


def place(image, rect):
    canvas = Image.new('RGBA', SIZE)
    canvas.paste(image, tuple(rect[:2]))
    return canvas


def character_mask(master_alpha, layers):
    mask = master_alpha > 3
    for layer in layers:
        if layer['name'] in ('background', 'foreground'):
            continue
        source = SOURCES.get(layer['name'], layer['src'])
        mask |= np.asarray(place(rgba(PUBLIC / source), layer['rect']))[..., 3] > 8
    return cv2.dilate(mask.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))


def background(layers):
    master = np.asarray(rgba(ROOT / 'assets/wo-0003/master.png').convert('RGB'), np.float32)
    plate = np.asarray(rgba(ROOT / 'assets/wo-0003/gen/background.png').convert('RGB'), np.float32)
    alpha = np.asarray(rgba(ROOT / 'assets/wo-0003/derived-char-alpha.png'))[..., 3]
    mask = character_mask(alpha, layers)
    outside = 1.0 - mask.astype(np.float32)
    # Push the master-minus-plate colour difference seen outside the character
    # inwards: fine scale next to the edge, coarse scale deep inside.
    difference = np.clip(master - plate, -70, 70) * outside[..., None]
    field, filled = np.zeros_like(master), np.zeros(mask.shape, np.float32)
    for sigma in (5, 14, 40, 120):
        weight = cv2.GaussianBlur(outside, (0, 0), sigma)
        value = cv2.GaussianBlur(difference, (0, 0), sigma) / np.maximum(weight, 1e-6)[..., None]
        take = np.clip(weight / 0.12, 0, 1) * (1 - filled)
        field += value * take[..., None]
        filled += take
    fill = np.clip(plate + field / np.maximum(filled, 1e-6)[..., None], 0, 255)
    cover = cv2.GaussianBlur(cv2.dilate(mask, np.ones((5, 5), np.uint8)).astype(np.float32), (0, 0), 1.6)
    cover = np.maximum(cover, mask)[..., None]
    result = master * (1 - cover) + fill * cover
    return Image.fromarray(np.rint(result).astype(np.uint8), 'RGB').convert('RGBA')


def underlap(body, head, rect):
    """Put opaque master pixels under the head/body boundary, hidden there at rest."""
    top = place(head, rect)
    pixels = np.asarray(top)
    solid = np.asarray(body)[..., 3]
    near = cv2.dilate((solid > 128).astype(np.uint8), np.ones((13, 13), np.uint8)) > 0
    band = np.zeros(near.shape, bool)
    band[COLLAR[0]:COLLAR[1], COLLAR[2]:COLLAR[3]] = True
    master = np.asarray(rgba(ROOT / 'assets/wo-0003/master.png'))
    character = np.asarray(rgba(ROOT / 'assets/wo-0003/derived-char-alpha.png'))[..., 3]
    take = band & near & (solid < 255) & (pixels[..., 3] > 0) & (character >= 250)
    under = np.zeros_like(pixels)
    under[take] = master[take]
    under[take, 3] = 255
    result = Image.fromarray(under)
    result.alpha_composite(body)
    return result


def split_hair(image, rect):
    """Return (hair, fragments) of one hair layer, both in layer coordinates."""
    pixels = np.asarray(image).copy()
    cut = max(0, HAIR_END - rect[1])
    fragments = np.zeros_like(pixels)
    fragments[cut:] = pixels[cut:]
    pixels[cut:] = 0
    return Image.fromarray(pixels), Image.fromarray(fragments)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    manifest = json.loads(MANIFEST.read_text())
    layers = {layer['name']: layer for layer in manifest['layers']}
    OUT.mkdir(exist_ok=True)

    outputs = {'background': background(manifest['layers'])}
    moved = {}
    for name in ('hair_back', 'hair_side'):
        rect = layers[name]['rect']
        hair, fragments = split_hair(rgba(PUBLIC / SOURCES[name]), rect)
        outputs[name] = hair
        moved[name] = place(fragments, rect)

    # Same stacking as before: hair_back sits under the body, hair_side over it.
    body_rect = layers['body']['rect']
    box = (body_rect[0], body_rect[1], body_rect[0] + body_rect[2], body_rect[1] + body_rect[3])

    head = rgba(PUBLIC / layers['head']['src'])

    def with_fragments(source):
        result = moved['hair_back'].copy()
        result.alpha_composite(place(rgba(PUBLIC / source), body_rect))
        result.alpha_composite(moved['hair_side'])
        return underlap(result, head, layers['head']['rect']).crop(box)

    outputs['body'] = with_fragments(SOURCES['body'])
    outputs['body-without-raised-arm'] = with_fragments(ARMLESS)

    for name, image in outputs.items():
        image.save(OUT / f'{name}.png', optimize=True)

    for name in SOURCES:
        src = f'parts/b02-resume/{name}.png'
        layer = layers[name]
        manifest['assets'].pop(layer['src'], None)
        layer['src'] = src
        image = rgba(PUBLIC / src)
        channel = np.asarray(image)[..., 3]
        manifest['assets'][src] = {
            'layer': name, 'rect': layer['rect'], 'pngMode': 'RGBA',
            'alphaRange': [int(channel.min()), int(channel.max())],
            'sha256': digest((PUBLIC / src).read_bytes()), 'rgbaSha256': digest(image.tobytes()),
        }
    manifest['rig']['gesture']['pieces'][0] = 'parts/b02-resume/body-without-raised-arm.png'
    # The rebuilt background is clean everywhere, so the arm-only patch plate is retired.
    manifest['rig']['articulation']['arm'].pop('backgroundRepair', None)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    for name in outputs:
        print(name, digest((OUT / f'{name}.png').read_bytes())[:16])


if __name__ == '__main__':
    main()
