#!/usr/bin/env python3
"""Open an action folder or zip in the studio page and save what it draws.

usage: render.py <folder-or-zip> <out-dir> [--url http://127.0.0.1:4183/] [--fps 0] [--action 0] [--skeleton]
Writes sheet.jpg (every key time plus the midpoints) and, with --fps, action.mp4.
Exits 1 with the loader's message when the pack is rejected.
"""
import argparse
import base64
import io
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

from pack import action_files, write


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('source', type=Path)
    cli.add_argument('out', type=Path)
    cli.add_argument('--url', default='http://127.0.0.1:4183/')
    cli.add_argument('--fps', type=int, default=0)
    cli.add_argument('--action', type=int, default=0)
    cli.add_argument('--skeleton', action='store_true', help='draw the joint lines over the art')
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as p:
        source = args.source
        if source.is_dir():
            source = Path(temp) / f'{args.source.resolve().name}.zip'
            write(source, action_files(args.source))
        browser = p.chromium.launch(channel='chrome',
                                    args=['--use-angle=metal', '--ignore-gpu-blocklist', '--enable-gpu'])
        page = browser.new_page(viewport={'width': 1200, 'height': 1000})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.goto(args.url.rstrip('/') + '/studio.html')
        page.wait_for_function('window.__studio?.scene')
        page.set_input_files('#file', source)
        page.wait_for_function("() => { const s=document.querySelector('#message').textContent;"
                               "return s && !s.endsWith('여는 중…') }")
        print(page.text_content('#message') or 'opened')
        if page.evaluate("document.querySelector('#message').classList.contains('is-error')"):
            sys.exit(1)
        actions = page.evaluate('__studio.actions')
        if not actions:
            sys.exit('no action in this package')
        action = actions[args.action]
        page.evaluate('i => __studio.select(i)', args.action)
        page.wait_for_timeout(200)

        def frame(at, idle=0, skeleton=False):
            data = page.evaluate('([at,idle,s]) => __studio.frame(at,idle,s)', [at, idle, skeleton])
            image = Image.open(io.BytesIO(base64.b64decode(data.split(',')[1]))).convert('RGB')
            box = page.evaluate("""() => { const s=__studio.scene, {w,h}=s.manifest.stage;
              return [s.originX,s.originY,s.originX+w*s.scale,s.originY+h*s.scale].map(Math.round) }""")
            return image.crop(box)

        idle = frame(None)
        for name, at in (('start', 0), ('end', action['duration'])):
            box = ImageChops.difference(idle, frame(at)).getbbox()
            print(f'{name} frame vs idle:', 'identical' if box is None else f'differs inside {box}')
        keys = action['keyTimes']
        times = sorted({*keys, *((a + b) / 2 for a, b in zip(keys, keys[1:]))})
        if len(times) > 48:
            times = keys
        cells = []
        for at in times:
            image = frame(at, at, args.skeleton)
            image.thumbnail((300, 400))
            cell = Image.new('RGB', (image.width, image.height + 20), '#1d1b24')
            cell.paste(image)
            ImageDraw.Draw(cell).text((6, image.height + 4), f'{at:.2f}s' + ('  key' if at in keys else ''), fill='white')
            cells.append(cell)
        w, h, columns = cells[0].width + 4, cells[0].height + 4, 6
        sheet = Image.new('RGB', (w * columns, h * -(-len(cells) // columns)))
        for i, cell in enumerate(cells):
            sheet.paste(cell, (i % columns * w, i // columns * h))
        sheet.save(args.out / 'sheet.jpg', quality=88)
        print(args.out / 'sheet.jpg')
        if args.fps:
            import imageio_ffmpeg
            video = args.out / 'action.mp4'
            encoder = None
            for i in range(round(action['duration'] * args.fps) + 1):
                image = frame(min(i / args.fps, action['duration']), i / args.fps, args.skeleton)
                image = image.crop((0, 0, image.width & ~1, image.height & ~1))
                encoder = encoder or subprocess.Popen(
                    [imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                     '-s', f'{image.width}x{image.height}', '-r', str(args.fps), '-i', '-',
                     '-pix_fmt', 'yuv420p', '-crf', '18', str(video)], stdin=subprocess.PIPE)
                encoder.stdin.write(image.tobytes())
            encoder.stdin.close()
            if encoder.wait():
                sys.exit('video encoding failed')
            print(video)
        browser.close()
        if errors:
            sys.exit('page errors: ' + '; '.join(errors))


if __name__ == '__main__':
    main()
