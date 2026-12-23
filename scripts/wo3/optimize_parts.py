#!/usr/bin/env python3
"""Lossy-compress the shipped parts with pngquant (PNG8, RGBA preserved).

The artwork is a soft-gradient illustration, so the parts are the heavy part of the
first load.  pngquant keeps alpha as an 8-bit palette and dithers, which measures
>35 dB PSNR on the opaque area of every part: visually indistinguishable at 1:1.

    python3 scripts/wo3/optimize_parts.py [--path /path/to/pngquant]

Parts that cannot reach the quality floor are left as the lossless source, so a
failed pass never ships a worse file.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PARTS = os.path.join(ROOT, 'public', 'parts')
QUALITY = '65-92'


def find_pngquant() -> str | None:
    for cand in (os.environ.get('PNGQUANT'), shutil.which('pngquant'),
                 os.path.expanduser('~/.local/bin/pngquant')):
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return None


def main() -> int:
    exe = None
    if '--path' in sys.argv:
        exe = sys.argv[sys.argv.index('--path') + 1]
    exe = exe or find_pngquant()
    if not exe:
        print('pngquant not found — parts stay lossless (nothing changed).')
        return 1

    total_before = total_after = 0
    for name in sorted(os.listdir(PARTS)):
        if not name.endswith('.png'):
            continue
        src = os.path.join(PARTS, name)
        dst = src + '.q.png'
        before = os.path.getsize(src)
        total_before += before
        res = subprocess.run([exe, '--quality=' + QUALITY, '--speed', '3', '--strip',
                              '--force', '--output', dst, src],
                             capture_output=True, text=True)
        if res.returncode == 0 and os.path.exists(dst) and os.path.getsize(dst) < before:
            os.replace(dst, src)
            after = os.path.getsize(src)
            total_after += after
            print(f'  {name:<18} {before/1024:8.1f} KB -> {after/1024:8.1f} KB')
        else:
            if os.path.exists(dst):
                os.remove(dst)
            total_after += before
            print(f'  {name:<18} {before/1024:8.1f} KB    kept (quality floor not met)')
    print(f'  total {total_before/1024/1024:.2f} MB -> {total_after/1024/1024:.2f} MB')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
