#!/usr/bin/env python3
"""Extract the raised hand and exposed forearm from the approved body part."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
PARTS = ROOT / 'public/parts'
# Body-local coordinates. The lower cut follows the top edge of the sheer cuff.
POLYGON = [(925, 248), (1055, 248), (1055, 432), (940, 432), (902, 450),
           (842, 450), (858, 415), (873, 361), (894, 306)]


def main():
    source = Image.open(PARTS / 'body.png').convert('RGBA')
    selection = Image.new('1', source.size)
    ImageDraw.Draw(selection).polygon(POLYGON, fill=1)
    # Keep the exact RGB and alpha values on each side of the cut.
    empty = Image.new('RGBA', source.size)
    arm = Image.composite(source, empty, selection)
    body = Image.composite(empty, source, selection)
    combined = Image.alpha_composite(body, arm)
    rgba = np.asarray(source)
    visible = rgba[..., 3] > 0
    assert np.array_equal(np.asarray(combined)[visible], rgba[visible])
    assert np.array_equal(np.asarray(combined)[..., 3], rgba[..., 3])
    assert arm.getbbox() and body.getbbox()

    destination = PARTS / 'raised-arm'
    destination.mkdir(exist_ok=True)
    body.save(destination / 'body-without-raised-arm.png', optimize=True)
    arm.save(destination / 'raised-hand-forearm.png', optimize=True)
    print(f'Visible RGBA mismatch: 0; cutout nontransparent pixels: '
          f'{np.count_nonzero(np.asarray(arm)[..., 3])}')


if __name__ == '__main__':
    main()
