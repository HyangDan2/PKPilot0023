#!/usr/bin/env python3
"""Lay moments of a motion side by side, to look at joins enlarged.

every frame of a change:  sheet.py fall work/raise.png --from 1.0 --to 1.13
chosen moments, zoomed:   sheet.py fall work/arm.png --times 1.12,1.3,1.45 --crop .47,.52,.2,.16 --columns 3 --width 640
"""
import argparse

from PIL import Image, ImageDraw

from stage import crop, numbers, options, stage

parser = options(argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter))
parser.add_argument('out')
parser.add_argument('--times', type=numbers, help='seconds from the start of the motion')
parser.add_argument('--from', dest='start', type=float)
parser.add_argument('--to', dest='stop', type=float)
parser.add_argument('--fps', type=float, default=60)
parser.add_argument('--crop', type=numbers, default=[0, 0, 1, 1])
parser.add_argument('--columns', type=int, default=6)
parser.add_argument('--width', type=int, default=330)
args = parser.parse_args()
if args.times is None:
    if args.start is None or args.stop is None:
        parser.error('give --times, or --from and --to')
    args.times = [args.start + i / args.fps for i in range(int((args.stop - args.start) * args.fps + 1.001))]

with stage(args) as draw:
    images = [crop(draw(t, breath=False), args.crop) for t in args.times]
height = round(images[0].height * args.width / images[0].width)
sheet = Image.new('RGB', (args.columns * args.width, -(-len(images) // args.columns) * height), 'white')
pen = ImageDraw.Draw(sheet)
for i, (t, image) in enumerate(zip(args.times, images)):
    x, y = i % args.columns * args.width, i // args.columns * height
    sheet.paste(image.resize((args.width, height), Image.LANCZOS), (x, y))
    pen.text((x + 6, y + 4), f'{t:.3f}', fill=(90, 60, 160), font_size=16)
sheet.save(args.out)
print(f'{args.out}: {len(images)} frames')
