#!/usr/bin/env python3
"""Collect separate, live WebGL2 timing and recording passes for WO-0005C."""
import argparse
import base64
import json
from pathlib import Path
import subprocess

import numpy as np
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'docs/wo-0005-evidence/gate-c'
SOFTWARE = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']

START = """({strength, record}) => {
  const q = __pkpilot, s = q.scene;
  q.captureReset();
  // Use the app controls to set intensity and keep their labels synchronized.
  for (const id of ['breath', 'hair']) {
    const input = document.getElementById(id);
    input.value = String(strength * 100);
    input.dispatchEvent(new Event('input'));
  }
  const draw = s.draw.bind(s);
  window.gateC = {frames: [], eyes: [], started: performance.now()};
  s.draw = () => {
    draw();
    if (s.paused) return;
    gateC.frames.push(performance.now());
    if (gateC.eyes.at(-1)?.[0] !== s.eyeState) gateC.eyes.push([s.eyeState, s.time]);
  };
  if (record) {
    const stream = s.canvas.captureStream(60);
    const recorder = new MediaRecorder(stream, {mimeType:'video/webm;codecs=vp8', videoBitsPerSecond:3500000});
    const chunks = [];
    recorder.ondataavailable = e => chunks.push(e.data);
    gateC.finish = () => new Promise(resolve => {
      recorder.onstop = () => {
        stream.getTracks().forEach(track => track.stop());
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result);
        reader.readAsDataURL(new Blob(chunks, {type:recorder.mimeType}));
      };
      recorder.stop();
    });
    recorder.start(1000);
  }
  q.play();
}"""


def visit(browser, url, mobile=False, suffix=''):
    viewport = {'width': 390, 'height': 844} if mobile else {'width': 1440, 'height': 900}
    page = browser.new_page(viewport=viewport, device_scale_factor=2 if mobile else 1,
                            has_touch=mobile, is_mobile=mobile)
    errors = []
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('response', lambda r: errors.append(f'{r.status} {r.url}') if r.status >= 400 else None)
    page.add_init_script("""window.losses = 0;
      document.addEventListener('webglcontextlost', () => losses++, true)""")
    page.goto(url + suffix)
    return page, errors


def renderer(page):
    return page.evaluate("""() => {
      const gl = __pkpilot.scene.gl;
      const ext = gl.getExtension('WEBGL_debug_renderer_info');
      return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
    }""")


def performance(playwright, url):
    flags = []
    browser = playwright.chromium.launch(executable_path='/usr/bin/chromium')
    probe, errors = visit(browser, url)
    probe.wait_for_function('window.__pkpilot?.ready || !document.getElementById("fallback").hidden')
    active = probe.evaluate('Boolean(window.__pkpilot?.ready)')
    default_renderer = renderer(probe) if active else None
    probe.close()
    if not active:
        browser.close()
        flags = SOFTWARE
        browser = playwright.chromium.launch(executable_path='/usr/bin/chromium', args=flags)

    result = {'chromium': browser.version, 'default_launch_renderer': default_renderer,
              'default_launch_errors': errors, 'flags': flags, 'recording': False,
              'dri_present': Path('/dev/dri').exists(), 'physical_mobile': 'NOT RUN'}
    for label in ('desktop', 'mobile_emulation'):
        page, errors = visit(browser, url, mobile=label == 'mobile_emulation')
        page.wait_for_function('window.__pkpilot?.ready')
        page.evaluate(START, {'strength': .5, 'record': False})
        page.wait_for_function('performance.now() - gateC.started >= 32000', timeout=55000)
        timings = page.evaluate("""() => ({frames:gateC.frames, eyes:gateC.eyes,
          seconds:__pkpilot.scene.time, losses,
          overflow:document.documentElement.scrollWidth-innerWidth})""")
        gaps = np.diff(timings.pop('frames'))
        result[label] = dict(timings, fps=float(1000/gaps.mean()), p95_ms=float(np.percentile(gaps, 95)),
                             intervals_ms=gaps.round(3).tolist(), renderer=renderer(page), errors=errors)
        assert not errors and not timings['losses'] and not timings['overflow']
        page.close()
    (OUT / 'performance.json').write_text(json.dumps(result, indent=2) + '\n')
    print({key: (result[key]['renderer'], result[key]['fps'], result[key]['p95_ms'])
           for key in ('desktop', 'mobile_emulation')}, flush=True)
    browser.close()


def record(playwright, url):
    browser = playwright.chromium.launch(executable_path='/usr/bin/chromium', args=SOFTWARE)
    result = {}
    for name, duration, strength, suffix in (
        ('idle-default', 33000, .5, ''), ('idle-max', 33000, 1, ''),
        ('expressive', 12000, .5, '?expressive=1'),
    ):
        page, errors = visit(browser, url, suffix=suffix)
        page.wait_for_function('window.__pkpilot?.ready')
        page.evaluate(START, {'strength': strength, 'record': True})
        page.wait_for_function('duration => performance.now() - gateC.started >= duration',
                               arg=duration, timeout=55000)
        result[name] = page.evaluate("""() => ({eyes:gateC.eyes, sceneSeconds:__pkpilot.scene.time,
          wallSeconds:(performance.now()-gateC.started)/1000, losses, frames:gateC.frames.length})""")
        result[name]['errors'] = errors
        assert not errors and not result[name]['losses']
        raw = ROOT / 'work' / f'gate-c-{name}.webm'
        raw.write_bytes(base64.b64decode(page.evaluate('gateC.finish()').split(',')[1]))
        page.close()
        print(name, result[name]['frames'], flush=True)
    browser.close()
    (OUT / 'recordings.json').write_text(json.dumps(result, indent=2) + '\n')
    for name in result:
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i',
                        str(ROOT / 'work' / f'gate-c-{name}.webm'), '-an', '-c:v', 'libx264',
                        '-threads', '3', '-crf', '19', '-pix_fmt', 'yuv420p', '-fps_mode', 'vfr',
                        '-movflags', '+faststart', str(OUT / f'{name}.mp4')], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('performance', 'record'))
    parser.add_argument('url')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    (ROOT / 'work').mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        {'performance': performance, 'record': record}[args.mode](playwright, args.url)


if __name__ == '__main__':
    main()
