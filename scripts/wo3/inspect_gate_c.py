#!/usr/bin/env python3
"""Read back WebGL2 pixels for the Gate B regression and expressive cue timing."""
import argparse
import base64
import io
import json

import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

from check_gate_c import OUT, SOFTWARE, visit

CAPTURE = """({time, strength, isolate}) => {
  const p = __pkpilot, s = p.scene, layers = s.layers;
  p.captureReset(); p.holdEye('open'); p.set({breath:strength,hair:strength});
  if (isolate.length) s.layers = layers.filter(layer => isolate.includes(layer.def.name));
  try {
    p.setTime(time);
    return [s.canvas.toDataURL(),s.originX,s.originY,s.scale];
  } finally {
    s.layers = layers;
  }
}"""


def capture(page, time, strength=0, isolate=()):
    png, x, y, scale = page.evaluate(CAPTURE, dict(time=time, strength=strength, isolate=list(isolate)))
    return Image.open(io.BytesIO(base64.b64decode(png.split(',')[1]))).convert('RGBA'), (x, y, scale)


def diff(a, b):
    return int(np.count_nonzero(np.any(np.asarray(a) != np.asarray(b), axis=2)))


def normalized_crop(image, geo, rect):
    x, y, k = geo
    l, t, r, b = rect
    return image.crop(tuple(round(c) for c in (x+l*k, y+t*k, x+r*k, y+b*k)))


def boundaries(idle):
    regions = [
        ('Face / neck', (427, 355, 744, 696)),
        ('Shoulder / hair', (305, 559, 790, 942)),
        ('Raised hand / cuff', (800, 748, 1052, 1020)),
        ('Hand / bar', (0, 1280, 310, 1448)),
    ]
    panel = Image.new('RGB', (1040, 330), '#221e28')
    draw = ImageDraw.Draw(panel)
    for row, strength in enumerate((.5, 1)):
        # Combine opposite phases so the contact points can be compared side by side.
        frames = [capture(idle, time, strength) for time in (1.15, 3.45)]
        for col, (title, rect) in enumerate(regions):
            for index, (im, geo) in enumerate(frames):
                piece = normalized_crop(im, geo, rect).convert('RGB')
                piece.thumbnail((128, 230), Image.Resampling.LANCZOS)
                panel.paste(piece, (col*260 + index*130, row*165))
            draw.text((col*260+5, row*165+143), f'{title}, {int(strength*100)}% / opposite phases', fill='white')
    panel.save(OUT / 'part-boundaries.png')


def verify(browser, url, baseline_url):
    seen_errors = []
    pages = []
    for base, suffix in ((url, ''), (url, '?expressive=1'), (baseline_url, '')):
        page, errors = visit(browser, base, suffix=suffix)
        page.wait_for_function('window.__pkpilot?.ready')
        pages.append(page)
        seen_errors.append(errors)
    idle, trial, baseline = pages
    baseline_counts = {}
    for strength in (.5, 1):
        baseline_counts[str(strength)] = [
            diff(capture(idle, t, strength)[0], capture(baseline, t, strength)[0])
            for t in (0, 1.15, 3.45, 6.5)
        ]
        assert not any(baseline_counts[str(strength)])
    fixed = ['background', 'foreground']
    scenery = []
    for t in (1.15, 3.45, 4.6, 6.0):
        reference = capture(idle, t, isolate=fixed)[0]
        scenery.append({
            'time': t,
            'idle_changes': diff(reference, capture(idle, t, 1, fixed)[0]),
            'trial_changes': diff(reference, capture(trial, t, 1, fixed)[0]),
        })
    assert all(not (s['idle_changes'] or s['trial_changes']) for s in scenery)

    samples = []
    layers = ['eyes', 'body', 'hair_front']
    neutral = {layer: capture(trial, 0, isolate=[layer])[0] for layer in layers}
    times = (3.1, 3.5, 3.95, 4.35, 4.7, 5.7, 6.6, 7.2)
    for time in times:
        changes = {layer: diff(neutral[layer], capture(trial, time, isolate=[layer])[0])
                   for layer in layers}
        samples.append(dict(time=time, changes=changes))
    assert [tuple(v > 0 for v in sample['changes'].values()) for sample in samples[:4]] == [
        (False, False, False), (True, False, False), (True, True, False), (True, True, True)]
    assert not any(samples[-1]['changes'].values())

    panel = Image.new('RGB', (1000, 242), '#191720')
    draw = ImageDraw.Draw(panel)
    for i, (time, label) in enumerate(((3.1, 'Idle'), (3.5, 'Gaze'), (3.95, 'Hand'),
                                      (4.7, 'Fringe follows'), (7.2, 'Idle restored'))):
        frame, geo = capture(trial, time, .5)
        crop = normalized_crop(frame, geo, (365, 220, 1055, 986)).convert('RGB')
        crop.thumbnail((195, 420), Image.Resampling.LANCZOS)
        panel.paste(crop, (i*200, 0))
        draw.text((i*200+3, 224), f'{time:g}s  {label}', fill='white')
    panel.save(OUT / 'expressive-cues.png')
    boundaries(idle)
    result = {'gate_b_idle_mismatched_pixels':baseline_counts, 'scenery':scenery,
              'trial_isolated_layer_changes':samples, 'console_errors':sum(seen_errors, [])}
    assert not result['console_errors']
    (OUT / 'pixel-qa.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('url')
    parser.add_argument('baseline_url')
    args = parser.parse_args()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path='/usr/bin/chromium', args=SOFTWARE)
        verify(browser, args.url, args.baseline_url)
        browser.close()
