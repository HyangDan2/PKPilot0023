#!/usr/bin/env python3
"""Record a motion for review: three times at normal speed with idle around it, then the given parts five times slower.

video.py fall work/fall.mp4 --slow 0-0.25 --slow 0.86-1.36
"""
import argparse
import json
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image

from stage import crop, numbers, options, stage

parser = options(argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter))
parser.add_argument('out')
parser.add_argument('--slow', action='append', default=[], help='from-to in seconds. Repeat for more parts')
parser.add_argument('--crop', type=numbers, default=[0.07, 0.08, 0.72, 0.91])
args = parser.parse_args()

motion = Path(__file__).parents[2] / 'assets/characters' / args.character / args.action / 'motion.json'
end = json.loads(motion.read_text())['duration']
once = [i / 60 for i in range(-42, int((end + 0.8) * 60))]
times = once * 3
for part in args.slow:
    a, b = map(float, part.split('-'))
    times += [a + i / 300 for i in range(int((b - a) * 300))]

size = (720, round(720 * args.crop[3] * 1448 / (args.crop[2] * 1086) / 16) * 16)
seen = {}
with stage(args) as draw:
    writer = imageio_ffmpeg.write_frames(args.out, size, fps=60, codec='libx264', output_params=['-crf', '17', '-movflags', '+faststart'])
    writer.send(None)
    for t in times:
        if t not in seen:
            seen[t] = np.asarray(crop(draw(t, end), args.crop).resize(size, Image.LANCZOS)).tobytes()
        writer.send(seen[t])
    writer.close()
print(f'{args.out}: {len(times) / 60:.1f} s')
