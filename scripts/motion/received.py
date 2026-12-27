#!/usr/bin/env python3
"""Put a received picture beside its input and over it, to see whether it stayed in place.

received.py input.png received.png work/compare.png
Left: input. Middle: received. Right: received over the input. Also prints the size and how much of it is the same.
"""
import sys

import numpy as np
from PIL import Image

source, received = (Image.open(path).convert('RGB') for path in sys.argv[1:3])
print('input', source.size, 'received', received.size)
if abs(source.width / source.height - received.width / received.height) > 0.01:
    print('WARNING: the shape of the picture changed, so positions cannot be trusted')
received = received.resize(source.size, Image.LANCZOS)
a, b = np.array(source).astype(int), np.array(received).astype(int)
drawn = b[..., 1] - np.maximum(b[..., 0], b[..., 2]) < 80
if not drawn.any():
    raise SystemExit('nothing but green was received')
ys, xs = np.where(drawn)
print('drawn box', xs.min(), ys.min(), xs.max(), ys.max())
print('same as the input', round(float((np.abs(a - b).max(-1)[drawn] < 40).mean()), 3), '(new or uncovered areas lower it)')
over = np.where(drawn[..., None], b, a).astype(np.uint8)
sheet = Image.new('RGB', (source.width * 3, source.height))
for i, image in enumerate((source, received, Image.fromarray(over))):
    sheet.paste(image, (source.width * i, 0))
sheet.save(sys.argv[3])
