#!/usr/bin/env python3
"""Find frames where a leg comes out beside the skirt instead of from under its hem.

thigh.py fall --skirt fall_skirt fall_skirt_seated --legs leg_left leg_right fall_legs_2 fall_leg_back fall_leg_front
Skirt and legs are drawn on their own at every frame. A leg pixel is wrong when it lies further out than the skirt
at a height above the lowest point of that side of the hem. Exits with 1 when a frame has more than --allow pixels in a row.
"""
import argparse

import numpy as np

from stage import options, stage

parser = options(argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter))
parser.add_argument('--skirt', nargs='+', required=True)
parser.add_argument('--legs', nargs='+', required=True)
parser.add_argument('--end', type=float, default=3.2)
parser.add_argument('--step', type=float, default=1 / 30)
parser.add_argument('--allow', type=int, default=2)
args = parser.parse_args()


def outside(skirt, legs):
    """The widest run of leg beside the skirt, to the left and to the right, in stage pixels."""
    found = []
    for flip in (False, True):
        s, l = (m[:, ::-1] if flip else m for m in (skirt, legs))
        width = s.shape[1]
        rows = np.where(s.any(1))[0]
        edge = np.where(s.any(1), width - 1 - s[:, ::-1].argmax(1), -1)
        reach = 0.12 * (edge.max() - np.where(s.any(0))[0].min())
        tip = np.where(s[:, int(edge.max() - reach):].any(1))[0].max()      # the lowest point of the outer end of the hem
        beside = l & (np.arange(width)[None] > edge[:, None] + 1)
        beside[:rows[0]] = beside[tip + 1:] = False
        beside &= ~np.logical_or.accumulate(s, 0)      # below cloth of its own column it comes out from under the hem
        found.append(int(beside.sum(1).max()))
    return found[1], found[0]


worst = []
with stage(args) as draw:
    for t in np.arange(0, args.end, args.step):
        skirt, legs = (np.array(draw(float(t), breath=False, only=names)).astype(int) for names in (args.skirt, args.legs))
        empty = np.array(draw(float(t), breath=False, only=[])).astype(int)
        left, right = outside(*(np.abs(m - empty).max(-1) > 40 for m in (skirt, legs)))
        if max(left, right) > args.allow:
            worst.append((float(t), left, right))
for t, left, right in worst:
    print(f'{t:.3f}  left {left}  right {right}')
print(f'{len(worst)} frames with a leg beside the skirt')
raise SystemExit(bool(worst))
