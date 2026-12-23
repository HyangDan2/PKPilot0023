#!/usr/bin/env python3
"""WO-PKP0023-B02-RESUME evidence: regression, static parts, loop, performance, video.

usage: check.py <baseline-url> <candidate-url>   (both serve a production build)
Runs on the machine's GPU through installed Google Chrome. Writes
docs/b02/resume-evidence/.
"""
import base64
import io
import json
from pathlib import Path
import subprocess
import sys

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'docs/b02/resume-evidence'
WORK = ROOT / 'work/resume'
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
GPU = ['--use-angle=metal', '--ignore-gpu-blocklist', '--enable-gpu']
CAPTURE = """({time,strength,state,only}) => {
  const p=__pkpilot, s=p.scene, all=s.layers;
  p.captureReset(); p.holdEye(state); p.set({breath:strength,hair:strength});
  if(only.length) s.layers=all.filter(l=>only.includes(l.def.name));
  try { p.setTime(time); return [s.canvas.toDataURL(),s.originX,s.originY,s.scale]; }
  finally { s.layers=all; }
}"""
MODES = ['', '?idle=b01', '?articulation=head', '?articulation=arm', '?articulation=both',
         '?gesture=1', '?expressive=1', '?gateb=finger', '?gateb=hair', '?gateb=head-hair',
         '?gateb=arm-finger', '?gateb=combined', '?idle=natural', '?idle=natural&gateb=head-hair',
         '?idle=natural&gateb=arm-finger']


def open_page(browser, url, query='', mobile=False, height=1700):
    options = (dict(viewport={'width': 390, 'height': 844}, device_scale_factor=3,
                    is_mobile=True, has_touch=True) if mobile
               else dict(viewport={'width': 1440, 'height': height}, device_scale_factor=1))
    page = browser.new_page(**options)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.goto(url + query)
    page.wait_for_function('window.__pkpilot?.ready')
    page.wait_for_timeout(300)
    return page, errors


def capture(page, time, strength=.74, state='open', only=()):
    data, x, y, k = page.evaluate(CAPTURE, dict(time=time, strength=strength, state=state, only=list(only)))
    image = Image.open(io.BytesIO(base64.b64decode(data.split(',')[1]))).convert('RGBA')
    return image.transform((1086, 1448), Image.Transform.AFFINE, (k, 0, x, 0, k, y), Image.Resampling.BICUBIC)


def changed(a, b, box=None):
    if box:
        a, b = a.crop(box), b.crop(box)
    return int(np.any(np.asarray(a) != np.asarray(b), axis=2).sum())


def modes(browser, url):
    result = {}
    for query in MODES:
        row = {}
        for mobile in (False, True):
            page, errors = open_page(browser, url, query, mobile)
            page.wait_for_timeout(600)
            row['mobile' if mobile else 'desktop'] = {
                'errors': errors,
                'overflowPx': page.evaluate('document.documentElement.scrollWidth-innerWidth')}
            page.close()
        assert all(not r['errors'] and r['overflowPx'] <= 0 for r in row.values()), (query, row)
        result[query or 'default'] = row
    return result


def invariants(browser, baseline, url):
    result = {}
    new, e1 = open_page(browser, url, '?idle=natural')
    old, e2 = open_page(browser, baseline, '?gateb=combined')
    static = capture(new, 0, 1, only=('background', 'foreground'))
    result['staticLayersChangedPx'] = [changed(static, capture(new, t, 1, only=('background', 'foreground')))
                                       for t in (4.1, 10.2, 15.0, 19.0)]
    rest = capture(new, 0, 0)
    result['loopReturnChangedPx'] = {str(t): changed(rest, capture(new, t, 0)) for t in (23.8, 24, 48, 72)}
    result['poseMovesChangedPx'] = {str(t): changed(rest, capture(new, t, 0)) for t in (4.5, 10.3, 14.8, 19.5)}
    # The collar blend must leave the face itself exactly where it was.
    face = ('head', 'eyes', 'mouth')
    idle_new, e3 = open_page(browser, url)
    idle_old, e4 = open_page(browser, baseline)
    result['faceAboveY590ChangedPx'] = [
        changed(capture(idle_old, t, 1, only=face), capture(idle_new, t, 1, only=face), (400, 180, 760, 585))
        for t in (0, 1.15, 3.45)]
    master = np.asarray(Image.open(ROOT / 'assets/wo-0003/master.png').convert('RGB'), float)
    for label, page in (('baseline', idle_old), ('candidate', idle_new)):
        delta = np.abs(np.asarray(capture(page, 0, .74).convert('RGB'), float) - master).mean(2)[:1285]
        result[f'restVsMasterMean_{label}'] = round(float(delta.mean()), 3)
    assert not (e1 + e2 + e3 + e4)
    assert not any(result['staticLayersChangedPx'] + result['faceAboveY590ChangedPx'])
    assert not any(result['loopReturnChangedPx'].values())
    for page in (new, old, idle_new, idle_old):
        page.close()
    return result


def controls(browser, url):
    page, errors = open_page(browser, url, '?idle=natural')
    page.click('#toggle')
    a = page.evaluate('__pkpilot.scene.time')
    page.wait_for_timeout(700)
    paused = page.evaluate('__pkpilot.scene.time') == a
    page.click('#toggle')
    page.wait_for_timeout(700)
    resumed = page.evaluate('__pkpilot.scene.time') > a
    page.fill('#breath', '20')
    page.fill('#hair', '90')
    values = page.evaluate('[__pkpilot.scene.breath,__pkpilot.scene.hair]')
    page.close()
    assert paused and resumed and values == [.2, .9] and not errors
    return {'pause': paused, 'resume': resumed, 'sliders': values}


def performance(browser, baseline, url):
    rows = {}
    cases = [('baseline default', baseline, ''), ('candidate default', url, ''),
             ('baseline combined', baseline, '?gateb=combined'), ('candidate natural', url, '?idle=natural')]
    for run in range(2):
        for name, root, query in (cases if not run else cases[::-1]):
            page, errors = open_page(browser, root, query, height=900)
            page.wait_for_timeout(1000)
            page.evaluate('__pkpilot.reset()')
            page.wait_for_timeout(8000)
            frames = page.evaluate('__pkpilot.scene.frames')
            info = page.evaluate("""() => { const s=__pkpilot.scene, g=s.gl;
              let count=0, bytes=0;
              for (const l of s.layers) { const n=l.texes?Object.keys(l.texes).length:1; count+=n;
                let [,,w,h]=l.def.rect;
                for(;;){ bytes+=w*h*4*n; if(w===1&&h===1)break; w=Math.max(1,w>>1); h=Math.max(1,h>>1); } }
              const e=g.getExtension('WEBGL_debug_renderer_info');
              return {textures:count,bytes,renderer:g.getParameter(e.UNMASKED_RENDERER_WEBGL)}; }""")
            assert not errors
            rows.setdefault(name, []).append(dict(info, fps=round(1000 / float(np.mean(frames)), 2),
                                                  p95ms=round(float(np.percentile(frames, 95)), 2)))
            page.close()
    return rows


def record(browser, url, query, name, seconds, strength=None):
    page, errors = open_page(browser, url, query)
    if strength is not None:
        page.evaluate(f'__pkpilot.set({{breath:{strength},hair:{strength}}})')
    x, y, k = page.evaluate('[__pkpilot.scene.originX,__pkpilot.scene.originY,__pkpilot.scene.scale]')
    data = page.evaluate("""async seconds => {
      const p=__pkpilot, s=p.scene;
      p.captureReset(); p.setTime(0); p.play();
      const rec=new MediaRecorder(s.canvas.captureStream(60),{mimeType:'video/webm;codecs=vp9',videoBitsPerSecond:16e6});
      const chunks=[]; rec.ondataavailable=e=>chunks.push(e.data);
      rec.start();
      await new Promise(r=>setTimeout(r,seconds*1000));
      await new Promise(r=>{rec.onstop=r; rec.stop();});
      const url=await new Promise(r=>{const f=new FileReader(); f.onload=()=>r(f.result); f.readAsDataURL(new Blob(chunks));});
      return url.slice(url.indexOf('base64,')+7);
    }""", seconds)
    assert not errors
    page.close()
    source = WORK / f'{name}.webm'
    source.write_bytes(base64.b64decode(data))
    crop = f'crop={int(1086*k)//2*2}:{int(1448*k)//2*2}:{round(x)}:{round(y)}'
    return source, f'{crop},scale=720:960,fps=30'


def encode(inputs, filters, target, crf=25):
    args = [FFMPEG, '-v', 'error', '-y']
    for source in inputs:
        args += ['-i', str(source)]
    args += ['-filter_complex', filters, '-map', '[v]', '-c:v', 'libx264', '-crf', str(crf),
             '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(OUT / target)]
    subprocess.run(args, check=True)


def videos(browser, baseline, url):
    old, old_f = record(browser, baseline, '?gateb=combined', 'baseline', 26)
    new, new_f = record(browser, url, '?idle=natural', 'natural', 26)
    top, top_f = record(browser, url, '?idle=natural', 'natural-max', 24, strength=1)
    encode([new], f'[0:v]{new_f}[v]', 'natural.mp4')
    encode([top], f'[0:v]{top_f}[v]', 'natural-max.mp4')
    encode([old, new], f'[0:v]{old_f}[a];[1:v]{new_f}[b];[a][b]hstack=shortest=1[v]', 'before-after.mp4')
    zoom = 'crop=470:500:130:20,scale=640:-2'
    encode([old, new], f'[0:v]{old_f},{zoom}[a];[1:v]{new_f},{zoom}[b];[a][b]hstack=shortest=1[v]',
           'before-after-zoom.mp4', crf=23)


def stills(browser, baseline, url):
    old, _ = open_page(browser, baseline, '?articulation=both')
    new, _ = open_page(browser, url, '?articulation=both')
    for name, box, time, scale in (('hair-ghost', (260, 100, 900, 420), 5.95, 1),
                                   ('wrist', (800, 740, 1070, 1030), 4.5, 3),
                                   ('collar', (420, 640, 660, 730), 3.75, 4)):
        size = ((box[2] - box[0]) * scale, (box[3] - box[1]) * scale)
        sheet = Image.new('RGB', (size[0] * 2 + 8, size[1] + 18), '#222')
        draw = ImageDraw.Draw(sheet)
        for i, (label, page) in enumerate((('before', old), ('after', new))):
            sheet.paste(capture(page, time, 1).crop(box).resize(size, Image.Resampling.LANCZOS).convert('RGB'),
                        (i * (size[0] + 8), 0))
            draw.text((i * (size[0] + 8) + 4, size[1] + 3), label, fill='white')
        sheet.save(OUT / f'{name}.png', optimize=True)
    old.close()
    new.close()
    page, _ = open_page(browser, url, '?idle=natural')
    times = (0, 4.5, 10.3, 14.8, 19.5, 23.8)
    sheet = Image.new('RGB', (360 * len(times), 498), '#222')
    for i, t in enumerate(times):
        sheet.paste(capture(page, t, .74).convert('RGB').resize((360, 480), Image.Resampling.LANCZOS), (360 * i, 0))
        ImageDraw.Draw(sheet).text((360 * i + 4, 483), f'{t}s', fill='white')
    sheet.save(OUT / 'natural-poses.jpg', quality=88)
    page.close()
    mobile, errors = open_page(browser, url, '?idle=natural', mobile=True)
    mobile.screenshot(path=str(OUT / 'mobile-emulation.png'), scale='css')
    assert not errors
    mobile.close()


def main():
    baseline, url = sys.argv[1:3]
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='chrome', args=GPU)
        qa = {'browser': browser.version, 'modes': modes(browser, url),
              'invariants': invariants(browser, baseline, url), 'controls': controls(browser, url),
              'performance': performance(browser, baseline, url)}
        stills(browser, baseline, url)
        videos(browser, baseline, url)
        browser.close()
    (OUT / 'qa.json').write_text(json.dumps(qa, indent=2) + '\n')
    print(json.dumps({k: v for k, v in qa.items() if k != 'modes'}, indent=1))


if __name__ == '__main__':
    main()
