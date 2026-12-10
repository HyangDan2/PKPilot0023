#!/usr/bin/env python3
"""Measure the production WebGL2 runtime and save the WO-0005 Gate B evidence."""
import argparse
import base64
import io
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SEQUENCE = ['open', 'half', 'closed', 'half', 'open']
CHROMIUM_FLAGS = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']

PIXELS = """() => {
  const {scene:s} = __pkpilot, layers = s.layers;
  const dynamic = layer => layer.def.motion.breath > 0 || layer.def.motion.hair > 0;
  const capture = (subset, t, strength) => {
    s.layers = subset;
    s.time = t;
    s.breath = strength;
    s.hair = strength;
    s.draw();
    return s.canvas.toDataURL();
  };
  const result = {};
  try {
    // Include both directions of breathing and different hair phases.
    for (const t of [1.15, 3.45, 6.1]) {
      result[t] = [layers, layers.filter(dynamic), layers.filter(l => !dynamic(l))]
        .map(subset => [capture(subset,t,0), capture(subset,t,1)]);
    }
    capture(layers,0,0);
    return result;
  } finally {
    s.layers = layers;
  }
}"""

def image(data_url):
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(data_url.split(',')[1]))).convert('RGBA'))


def pixel_checks(page, out):
    phases = []
    for time, captures in page.evaluate(PIXELS).items():
        (still, moving), (actor_still, actor_moving), (scenery_still, scenery_moving) = [
            tuple(map(image, pair)) for pair in captures
        ]
        visible = (scenery_still[..., 3] > 0) & (actor_still[..., 3] == 0) & (actor_moving[..., 3] == 0)
        changed = np.any(still != moving, axis=2)
        actor = np.any(actor_still != actor_moving, axis=2)
        scenery = np.any(scenery_still != scenery_moving, axis=2)
        assert visible.any() and actor.any()
        phases.append({
            'time': float(time), 'unoccluded_static_pixels': int(visible.sum()),
            'unoccluded_static_changed': int((visible & changed).sum()),
            'isolated_static_changed': int(scenery.sum()),
            'dynamic_changed': int(actor.sum()),
            'occlusion_coverage_changed': int(((actor_still[..., 3] > 0) != (actor_moving[..., 3] > 0)).sum()),
        })
        if time == '1.15':
            heat = np.full(still.shape[:2] + (3,), (22, 22, 24), np.uint8)
            heat[visible] = (34, 85, 75)
            heat[changed & ~visible] = (244, 174, 54)
            heat[visible & changed] = (255, 45, 45)
            Image.fromarray(heat).save(out / 'static-region-difference.png')
    return phases


def check_sequences(changes):
    states = [frame['state'] for frame in changes]
    completed = 0
    while len(states) >= len(SEQUENCE):
        assert states[:len(SEQUENCE)] == SEQUENCE, states
        states = states[len(SEQUENCE) - 1:]
        completed += 1
    assert states == SEQUENCE[:len(states)] and completed >= 2, changes
    return completed


def measure(browser, url, out, mobile=False):
    name = 'mobile-emulation' if mobile else 'desktop'
    viewport = {'width': 390, 'height': 844} if mobile else {'width': 1440, 'height': 900}
    page = browser.new_page(viewport=viewport, device_scale_factor=2 if mobile else 1,
                            is_mobile=mobile, has_touch=mobile)
    errors = []
    page.on('console', lambda message: errors.append(message.text) if message.type == 'error' else None)
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('response', lambda response: errors.append(f'{response.status} {response.url}')
            if response.status >= 400 else None)
    page.add_init_script("""window.contextLosses = 0;
      document.addEventListener('webglcontextlost', () => contextLosses++, true);""")
    page.goto(url)
    page.wait_for_function('window.__pkpilot?.ready')
    page.evaluate("""record => {
      const p = __pkpilot, s = p.scene;
      p.captureReset();
      const draw = s.draw.bind(s);
      window.gateB = {frames: [], changes: []};
      s.draw = () => {
        draw();
        if (s.paused) return;
        const now = performance.now();
        gateB.frames.push(now);
        if (gateB.changes.at(-1)?.state !== s.eyeState) {
          gateB.changes.push({state:s.eyeState, sceneSeconds:s.time, wallMs:now});
        }
      };
      if (record) {
        const stream = s.canvas.captureStream(60);
        const recorder = new MediaRecorder(stream, {mimeType: 'video/webm;codecs=vp8',
                                                      videoBitsPerSecond: 3500000});
        const chunks = [];
        recorder.ondataavailable = event => chunks.push(event.data);
        gateB.finish = () => new Promise(resolve => {
          recorder.onstop = () => {
            stream.getTracks().forEach(track => track.stop());
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.readAsDataURL(new Blob(chunks, {type: recorder.mimeType}));
          };
          recorder.stop();
        });
        recorder.start(1000);
      }
      gateB.started = performance.now();
      p.play();
    }""", not mobile)
    page.wait_for_function('performance.now() - gateB.started >= 32000', timeout=55000)
    result = page.evaluate("""() => {
      const p = __pkpilot, s = p.scene;
      const {frames,changes,started} = gateB;
      const ext = s.gl.getExtension('WEBGL_debug_renderer_info');
      const textures = s.manifest.layers.flatMap(l => Object.values(l.states ?? {only: l.src}));
      const dimensions = textures.map(path => s.manifest.assets[path].rect.slice(2));
      const textureBytes = dimensions.reduce((total,[w,h]) => {
        for (;;) {
          total += 4*w*h;
          if (w === 1 && h === 1) return total;
          w = Math.max(1, Math.floor(w/2));
          h = Math.max(1, Math.floor(h/2));
        }
      },0);
      return {frames,changes,wallSeconds:(performance.now()-started)/1000,sceneSeconds:s.time,
        renderer:ext && s.gl.getParameter(ext.UNMASKED_RENDERER_WEBGL),
        textureCount:s.layers.reduce((n,l) => n + (l.texes ? Object.keys(l.texes).length : 1),0),
        rgba8MipmapBytes:textureBytes, initialLoadingMs:s.bootAt + s.firstFrameMs,
        buffer:[s.canvas.width,s.canvas.height], dpr:devicePixelRatio,
        horizontalOverflow:document.documentElement.scrollWidth-innerWidth};
    }""")
    if not mobile:
        video = page.evaluate('gateB.finish()')
        (out / 'runtime.webm').write_bytes(base64.b64decode(video.split(',')[1]))
    result['context_losses'] = page.evaluate('contextLosses')
    page.locator('#toggle').click()
    times = np.diff(result.pop('frames'))
    result['frame_times_ms'] = [round(t, 3) for t in times.tolist()]
    result.update({
        'wall_fps': float(1000 / times.mean()), 'p95_frame_ms': float(np.percentile(times, 95)),
        'dropped_frames_estimate_vs_60hz': sum(max(0, math.floor(t / (1000 / 60) + .5) - 1) for t in times),
        'longest_frame_ms': float(times.max()), 'frame_intervals': len(times),
        'completed_blinks': check_sequences(result['changes']),
    })
    page.evaluate('__pkpilot.holdEye("open"); __pkpilot.setTime(0)')
    page.screenshot(path=out / f'{name}.png')
    if not mobile:
        result['pixel_phases'] = pixel_checks(page, out)
        page.evaluate("""() => {
          const p = __pkpilot, s = p.scene;
          p.setBlink({strength: 1.6, period: 0.5});
          gateB.changes = [];
          gateB.eyeImages = [];
          const draw = s.draw.bind(s);
          const crop = document.createElement('canvas');
          crop.width = 310;
          crop.height = 250;
          const ctx = crop.getContext('2d');
          s.draw = () => {
            draw();
            const count = gateB.changes.length;
            if (!s.paused && count > gateB.eyeImages.length && count <= 5) {
              ctx.drawImage(s.canvas, s.originX + 440*s.scale, s.originY + 350*s.scale,
                            310*s.scale, 250*s.scale, 0, 0, crop.width, crop.height);
              gateB.eyeImages.push(crop.toDataURL());
              if (s.eyeState === 'closed') document.getElementById('toggle').click();
            }
          };
          p.play();
        }""")
        page.wait_for_function('__pkpilot.scene.paused && __pkpilot.scene.eyeState === "closed"')
        paused = page.evaluate('({time:__pkpilot.scene.time, eye:__pkpilot.scene.eyeState})')
        page.wait_for_timeout(300)
        assert paused == page.evaluate('({time:__pkpilot.scene.time, eye:__pkpilot.scene.eyeState})')
        page.locator('#toggle').click()
        page.wait_for_function('gateB.changes.length >= 9')
        eye_frames = page.evaluate('gateB.eyeImages')
        assert len(eye_frames) == 5 and eye_frames[1] != eye_frames[2] and eye_frames[2] != eye_frames[3]
        strip = Image.new('RGB', (5 * 310, 276), '#17141c')
        labels = ImageDraw.Draw(strip)
        for index, (state, frame) in enumerate(zip(SEQUENCE, eye_frames)):
            strip.paste(Image.fromarray(image(frame)).convert('RGB'), (index * 310, 0))
            labels.text((index * 310 + 8, 255), state.upper(), fill='white')
        strip.save(out / 'automatic-blink.png')
        adjusted = page.evaluate('gateB.changes')
        result['adjusted_blinks'] = check_sequences(adjusted)
        result['adjusted_blink_first_start_delay'] = adjusted[1]['sceneSeconds'] - adjusted[0]['sceneSeconds']
        result['adjusted_first_blink_dwell'] = [
            adjusted[i+1]['sceneSeconds'] - adjusted[i]['sceneSeconds'] for i in range(1, 4)
        ]
        assert paused['eye'] == 'closed'
        assert 1 <= result['adjusted_blink_first_start_delay'] <= 1.25
        assert np.allclose(result['adjusted_first_blink_dwell'], [.096, .12, .088], atol=.10)
        for slider in ('breath', 'hair'):
            page.locator(f'#{slider}').press('End')
            assert page.evaluate(f'__pkpilot.scene.{slider}') == 1
            assert page.locator(f'#{slider}-out').inner_text() == '100'
        page.evaluate('''() => {
          __pkpilot.setBlink({strength:0});
          gateB.changes = [];
        }''')
        page.wait_for_timeout(2400)
        assert page.evaluate('gateB.changes.length === 1 && gateB.changes[0].state === "open"')
        result['pause_resume_and_intensity'] = 'PASS'
        page.goto(url + 'inspector.html')
        page.locator('[data-eyes=closed]').click()
        assert page.locator('[data-eyes=closed]').get_attribute('aria-pressed') == 'true'
        result['inspector'] = 'PASS'
    result['context_losses'] += page.evaluate('contextLosses') if not mobile else 0
    result['console_errors'] = errors
    result['viewport'] = viewport
    page.close()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('url', help='Production preview root, including trailing slash')
    parser.add_argument('--out', type=Path, default=ROOT / 'docs/wo-0005-evidence/gate-b')
    parser.add_argument('--chromium', default='/usr/bin/chromium')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chromium, args=CHROMIUM_FLAGS)
        data = {'chromium': browser.version}
        data['desktop'] = measure(browser, args.url, args.out)
        data['mobile_emulation'] = measure(browser, args.url, args.out, mobile=True)
    data['physical_mobile'] = 'NOT RUN'
    (args.out / 'runtime-qa.json').write_text(json.dumps(data, indent=2) + '\n')
    for profile in (data['desktop'], data['mobile_emulation']):
        assert not profile['console_errors'] and profile['context_losses'] == 0
        assert not profile['horizontalOverflow'] and profile['wallSeconds'] >= 30
        assert profile['textureCount'] == 11
    assert all(not (phase['unoccluded_static_changed'] or phase['isolated_static_changed'])
               for phase in data['desktop']['pixel_phases'])


if __name__ == '__main__':
    main()
