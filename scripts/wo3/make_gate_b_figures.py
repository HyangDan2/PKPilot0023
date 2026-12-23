#!/usr/bin/env python3
"""Summarize Gate B renderer recordings and compare the artwork composites."""
import io
import json
from pathlib import Path
import subprocess

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / 'docs/wo-0005-evidence/gate-b'
BASELINE = '1d444524b8028eea09d3f14395733611302fcbd1'
MANIFEST = 'public/parts/manifest.json'
MASTER = ROOT / 'assets/wo-0003/master.png'


def baseline_file(path):
    return subprocess.check_output(['git', 'show', f'{BASELINE}:{path}'], cwd=ROOT)


def composite(manifest, read, state='open'):
    size = manifest['stage']
    result = Image.new('RGBA', (size['w'], size['h']))
    for layer in sorted(manifest['layers'], key=lambda item: item['z']):
        source = layer['states'][state] if 'states' in layer else layer['src']
        with Image.open(io.BytesIO(read(f'public/{source}'))) as image:
            result.alpha_composite(image.convert('RGBA'), tuple(layer['rect'][:2]))
    return result.convert('RGB')


def contact_sheet(items, size, columns, path):
    width, height = size
    for _, image in items:
        image.thumbnail(size, Image.Resampling.LANCZOS)
    rows = [items[index:index+columns] for index in range(0, len(items), columns)]
    heights = [max(image.height for _, image in row) for row in rows]
    sheet = Image.new('RGB', (columns * width, sum(heights) + 28*len(rows)), '#17141c')
    draw = ImageDraw.Draw(sheet)
    y = 0
    for row, height in zip(rows, heights):
        for index, (label, image) in enumerate(row):
            x = index * width
            sheet.paste(image, (x + (width - image.width) // 2, y))
            draw.text((x + 8, y + height + 8), label, fill='white')
        y += height + 28
    sheet.save(path)


def artwork():
    before = composite(json.loads(baseline_file(MANIFEST)), baseline_file)
    current_manifest = json.loads((ROOT / MANIFEST).read_bytes())
    after = composite(current_manifest, lambda path: (ROOT / path).read_bytes())
    master = Image.open(MASTER).convert('RGB')
    face = (440, 350, 750, 600)
    pairs = [('Approved B master', master), ('Gate A composite', before), ('Gate B composite', after)]
    panel = [(label, image.copy()) for label, image in pairs]
    panel += [(f'{label} - face', image.crop(face)) for label, image in pairs]
    contact_sheet(panel, (370, 475), 3, EVIDENCE / 'artwork-comparison.png')
    states = []
    for state in ('open', 'half', 'closed'):
        picture = composite(current_manifest, lambda path: (ROOT / path).read_bytes(), state)
        states.append((state, picture.crop(face)))
    contact_sheet(states, (310, 250), 3, EVIDENCE / 'face-states.png')

    def compare(left, right):
        delta = np.abs(np.asarray(left, np.int16) - np.asarray(right, np.int16))
        return {'mean_absolute_channel_error': round(float(delta.mean()), 4),
                'p99_absolute_channel_error': int(np.percentile(delta, 99)),
                'changed_pixels': int(np.any(delta, axis=2).sum())}

    comparisons = {
        'gate_a_vs_master': compare(before, master),
        'gate_b_vs_master': compare(after, master),
        'gate_b_vs_gate_a': compare(after, before),
        'gate_a_face_vs_master': compare(before.crop(face), master.crop(face)),
        'gate_b_face_vs_master': compare(after.crop(face), master.crop(face)),
    }
    diff = np.any(np.asarray(after) != np.asarray(before), axis=2)
    allowed = np.zeros(diff.shape, bool)
    for layer in current_manifest['layers']:
        if layer['name'] in ('eyes', 'mouth'):
            x, y, w, h = layer['rect']
            allowed[y:y+h, x:x+w] = True
    comparisons['changes_outside_eye_and_mouth_rectangles'] = int((diff & ~allowed).sum())
    (EVIDENCE / 'artwork-qa.json').write_text(json.dumps(comparisons, indent=2) + '\n')
    assert not comparisons['changes_outside_eye_and_mouth_rectangles']


def runtime():
    qa = json.loads((EVIDENCE / 'runtime-qa.json').read_text())
    fig, axes = plt.subplots(2, 1, figsize=(10.2, 6.3), sharex=True, layout='constrained')
    for axis, key in zip(axes, ('desktop', 'mobile_emulation')):
        profile = qa[key]
        frames = np.asarray(profile['frame_times_ms'])
        axis.plot(frames.cumsum()/1000, frames, color='#11796e', linewidth=.8)
        axis.axhline(1000/60, linestyle='--', color='#554561', label='60 Hz reference')
        axis.axhline(profile['p95_frame_ms'], linestyle=':', color='#be5c25', label='P95')
        axis.set_title(f"{key.replace('_', ' ').title()} — {profile['wall_fps']:.1f} fps, "
                       f"P95 {profile['p95_frame_ms']:.1f} ms")
        axis.set_ylabel('Frame time (ms)')
        axis.legend(loc='upper right', frameon=False)
    axes[-1].set_xlabel('Elapsed seconds')
    fig.savefig(EVIDENCE / 'frame-times.png', dpi=135)
    plt.close(fig)

    video = EVIDENCE / 'runtime.mp4'
    probe = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0',
        '-show_entries', 'format=duration:stream=codec_name,width,height,nb_read_frames',
        '-of', 'json', str(video),
    ]))
    assert float(probe['format']['duration']) >= 30 and int(probe['streams'][0]['nb_read_frames']) > 100
    (EVIDENCE / 'video-probe.json').write_text(json.dumps(probe, indent=2) + '\n')
    frames = []
    end = round(float(probe['format']['duration']) - .3, 1)
    for seconds in (0.5, 5, 10, 15, 20, 25, 29, end):
        image = subprocess.check_output([
            'ffmpeg', '-hide_banner', '-loglevel', 'error', '-ss', str(seconds), '-i', str(video),
            '-frames:v', '1', '-threads', '1', '-f', 'image2pipe', '-vcodec', 'png', '-',
        ])
        frames.append((f'{seconds:g} s - live canvas', Image.open(io.BytesIO(image)).convert('RGB')))
    contact_sheet(frames, (246, 223), 4, EVIDENCE / 'runtime-contact-sheet.png')


if __name__ == '__main__':
    artwork()
    runtime()
