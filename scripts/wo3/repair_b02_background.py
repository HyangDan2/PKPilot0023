#!/usr/bin/env python3
"""Rebuild only the occluded arm corridor from the registered WO-0003 plate."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
PARTS = ROOT/'public/parts'
PLATE = ROOT/'assets/wo-0003/gen/background.png'
SOURCE = PARTS/'background.png'
OUTPUT = PARTS/'b02-rev01/arm-background.png'
# The original and swept hand/forearm footprint. Keep the light on the far right out.
CORRIDOR = [(958,782),(1001,780),(1035,794),(1038,829),(1005,886),
            (950,926),(912,966),(878,1000),(850,1000),(843,964),
            (851,915),(870,870),(908,817)]
FEATHER = 6
ROI = (823,760,1060,1020)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    original = Image.open(SOURCE).convert('RGBA')
    plate = Image.open(PLATE).convert('RGBA')
    assert original.size == plate.size
    mask = Image.new('L', original.size)
    ImageDraw.Draw(mask).polygon(CORRIDOR,fill=255)
    # Feather only the boundary; the whole interior uses the actual restoration plate.
    mask = mask.filter(ImageFilter.GaussianBlur(FEATHER))
    clipped = Image.new('L',original.size)
    clipped.paste(mask.crop(ROI),ROI[:2])
    repaired = Image.composite(plate,original,clipped)
    delta=np.any(np.asarray(original)!=np.asarray(repaired),axis=2)
    supported=np.zeros(delta.shape,bool)
    x0,y0,x1,y1=ROI
    supported[y0:y1,x0:x1]=True
    assert delta.any() and not (delta & ~supported).any()
    OUTPUT.parent.mkdir(exist_ok=True)
    repaired.save(OUTPUT,optimize=True)
    print(json.dumps({'layer':'background','src':str(OUTPUT.relative_to(ROOT/'public')),
                      'roi':ROI,'polygon':CORRIDOR,'feather':FEATHER,
                      'baseSha256':sha(SOURCE.read_bytes()),'plateSha256':sha(PLATE.read_bytes()),
                      'sha256':sha(OUTPUT.read_bytes()),'rgbaSha256':sha(repaired.tobytes()),
                      'changedPixels':int(delta.sum())},indent=2))


if __name__=='__main__':
    main()
