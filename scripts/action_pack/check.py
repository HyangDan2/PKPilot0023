#!/usr/bin/env python3
"""Studio checks on a running production preview: bad zips are refused, playback works, layout fits.

usage: check.py [url]   (default http://127.0.0.1:4183/)
"""
import base64
import io
import json
import math
from pathlib import Path
import sys
import zipfile

from playwright.sync_api import sync_playwright

from PIL import Image

from pack import action_files, character_files

ROOT = Path(__file__).resolve().parents[2]
URL = (sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:4183/').rstrip('/') + '/studio.html'


def zipped(files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, content in files.items():
            z.writestr(name, content)
    return data.getvalue()


def part_pack():
    """A small box on a stick: two linked parts, passing from behind the table to in front of it."""
    def png(size, colour):
        data = io.BytesIO()
        Image.new('RGBA', size, colour).save(data, 'PNG')
        return data.getvalue()
    action = {
        'format': 'pkp-action/1', 'id': 'parts', 'characterId': 'hyangdan', 'label': 'parts', 'duration': 4,
        'parts': [
            {'name': 'stick', 'src': 'stick.png', 'rect': [500, 1000, 20, 300], 'z': 7.5, 'pivot': [510, 1000]},
            {'name': 'box', 'src': 'box.png', 'rect': [460, 1300, 100, 100], 'z': 7.6, 'pivot': [510, 1300],
             'parent': 'stick', 'placeholder': True}],
        'tracks': {'stick.rotate': [[0, 0], [2, -30], [4, 0]], 'box.z': [[0, 7.6], [1, 9, 'step'], [3, 7.6, 'step']]}}
    return {'action.json': json.dumps(action), 'stick.png': png((20, 300), 'red'), 'box.png': png((100, 100), 'lime')}


def changed(files, edit, name='action.json'):
    value = json.loads(files[name])
    edit(value)
    return zipped({**files, name: json.dumps(value)})


def main():
    greet = action_files(ROOT / 'samples/greet')
    offer = part_pack()
    full = character_files([ROOT / 'samples/greet'])
    good = zipped(greet)
    # name, zip, text the message must contain
    cases = [
        ('not a zip', b'hello', 'not a zip'),
        ('truncated', good[:len(good) // 2], 'not a zip'),
        ('no manifest', zipped({'x.json': '{}'}), 'neither'),
        ('other character', changed(greet, lambda a: a.update(characterId='x')), 'characterId'),
        ('unknown target', changed(greet, lambda a: a['tracks'].update({'tail.x': [[0, 0]]})), 'no such target'),
        ('unknown property', changed(greet, lambda a: a['tracks'].update({'body.skew': [[0, 0]]})), 'not animatable'),
        ('joint limit', changed(greet, lambda a: a['tracks'].update({'rig.headTilt': [[0, 0], [1, 40], [2, 0]]})), 'range'),
        ('no return', changed(greet, lambda a: a['tracks'].update({'rig.headTilt': [[0, 0], [1, 4]]})), 'start and end'),
        ('time order', changed(greet, lambda a: a['tracks'].update({'rig.headTilt': [[0, 0], [1, 4], [1, 0]]})), 'increase'),
        ('missing image', zipped({k: v for k, v in offer.items() if k != 'box.png'}), 'box.png is not in the zip'),
        ('wrong size', changed(offer, lambda a: a['parts'][1].update(rect=[0, 0, 10, 10])), 'unexpected dimensions'),
        ('late parent', changed(offer, lambda a: a['parts'][0].update(parent='box')), 'listed earlier'),
        ('path escape', changed(offer, lambda a: a['parts'][1].update(src='../box.png')), 'relative asset path'),
        ('package gap', zipped({k: v for k, v in full.items() if k != 'parts/head.png'}), 'parts/head.png is not in the zip'),
        ('folder zip', zipped({f'my/{k}': v for k, v in greet.items()} | {'__MACOSX/my/._action.json': b'x'}), None),
    ]
    failures = []

    def report(name, ok, detail=''):
        print('PASS' if ok else 'FAIL', name, detail)
        if not ok:
            failures.append(name)

    with sync_playwright() as p:
        browser = p.chromium.launch(channel='chrome',
                                    args=['--use-angle=metal', '--ignore-gpu-blocklist', '--enable-gpu'])
        page = browser.new_page(viewport={'width': 1280, 'height': 800})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.goto(URL)
        page.wait_for_function('window.__studio?.scene')

        def load(name, data):
            page.set_input_files('#file', {'name': name, 'mimeType': 'application/zip', 'buffer': data})
            page.wait_for_function("() => { const s=document.querySelector('#message').textContent;"
                                   "return s && !s.endsWith('여는 중…') }")
            return page.text_content('#message')

        for name, data, expected in cases:
            text = load('case.zip', data)
            alive = page.evaluate('Boolean(__studio.scene)')
            report(name, alive and (expected in text if expected else not text.startswith('열지')), text)

        text = load('parts.zip', zipped(offer))
        report('stand-in art is flagged', '임시 그림 1장' in text, text)

        def pixel(at, x, y):
            data = page.evaluate('at => __studio.frame(at)', at)
            image = Image.open(io.BytesIO(base64.b64decode(data.split(',')[1]))).convert('RGB')
            ox, oy, k = page.evaluate('[__studio.scene.originX, __studio.scene.originY, __studio.scene.scale]')
            return image.getpixel((round(ox + x * k), round(oy + y * k)))
        # The box centre hangs 350 px below the stick's pivot, over the table.
        turn = lambda degrees: (510 + 350 * math.sin(math.radians(degrees)), 1000 + 350 * math.cos(math.radians(degrees)))
        report('table hides the box', pixel(0, *turn(0)) != (0, 255, 0))
        report('box moves in front with its parent', pixel(2, *turn(30)) == (0, 255, 0), str(pixel(2, *turn(30))))

        page.evaluate('() => { __studio.scene.actionTime = null; __studio.scene.paused = false }')
        page.wait_for_timeout(100)
        page.click('#play')
        page.wait_for_timeout(1200)
        page.click('#play')
        held = page.evaluate('__studio.scene.actionTime')
        page.wait_for_timeout(300)
        report('pause holds', held > .5 and page.evaluate('__studio.scene.actionTime') == held, f'{held:.2f}s')
        # Play once ends by itself.
        page.click('#play')
        report('resume', not page.evaluate('__studio.scene.paused'))
        page.evaluate('() => { __studio.scene.actionTime = __studio.scene.action.def.duration - .3; __studio.scene.frames = [] }')
        page.wait_for_timeout(800)
        report('plays once', page.evaluate('__studio.scene.actionTime') is None)
        page.click('#play')
        page.evaluate('__studio.scene.frames = []')
        page.wait_for_timeout(3000)
        frames = sorted(page.evaluate('__studio.scene.frames'))
        print(f'INFO {len(frames)} frames, mean {sum(frames) / len(frames):.1f} ms, P95 {frames[int(len(frames) * .95)]:.1f} ms')
        page.select_option('#actions', 'samples/idle.zip')
        page.wait_for_function("__studio.actions[0]?.id === 'idle'")
        page.wait_for_timeout(500)
        report('loop starts by itself', page.evaluate('__studio.scene.actionTime') > 0)

        def still(**view):
            return page.evaluate("""([view, at]) => { const s=__studio.scene; s.paused=true; s.time=s.actionTime=at;
              Object.assign(s, {skeleton:false, partColumns:null}, view); s.draw(); return s.canvas.toDataURL() }""",
                                 [view, 4.6])
        report('art, joints and parts differ', len({still(), still(skeleton=True), still(partColumns=3)}) == 3)
        page.click('label:has(#split)')
        report('one cell per moving part', page.locator('#cells span').all_text_contents()
               == ['뒷머리 · 흔들림 5배', '몸', '얼굴', '눈', '입', '옆머리 · 흔들림 5배', '앞머리 · 흔들림 5배'])
        # Every cell must change during the idle: the head by 4.6 s, the arm by 10.6 s.
        moved = page.evaluate("""() => { const s=__studio.scene, gl=s.gl, out={}; const shot=t=>{ s.time=s.actionTime=t; s.draw();
            const r={}; for (const [n,c] of s.partCells()) { const p=new Uint8Array(c.w*c.h*4);
              gl.readPixels(c.x, s.viewH-c.y-c.h, c.w, c.h, gl.RGBA, gl.UNSIGNED_BYTE, p); r[n]=p } return r };
            s.paused=true; const a=shot(0), later=[shot(4.6), shot(10.6)];
            for (const n in a) out[n]=[Math.max(...later.map(b=>a[n].reduce((c,v,i)=>c+(Math.abs(v-b[n][i])>8),0))), a[n].some(v=>v>0)]; return out }""")
        report('every part is drawn and moves', all(n > 50 and seen for n, seen in moved.values()), str({k: v[0] for k, v in moved.items()}))

        out = ROOT / 'work/action_pack'
        out.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=out / 'desktop.png')
        page.click('#hd2ThemeToggle')
        report('theme is stored', page.evaluate("[document.documentElement.dataset.theme, localStorage['hd2-theme']]") == ['dark', 'dark'])
        page.wait_for_timeout(300)
        page.screenshot(path=out / 'desktop-dark.png')
        page.set_viewport_size({'width': 390, 'height': 844})
        page.wait_for_timeout(400)
        page.screenshot(path=out / 'mobile.png')
        report('cells fit the phone', page.locator('#cells').bounding_box()['width'] == 390)
        report('drawer starts closed', not page.is_visible('#actions') and page.is_visible('#play'))
        box = page.locator('#handle').bounding_box()
        x, y = box['x'] + box['width'] / 2, box['y'] + 14
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x, y - 80, steps=4)
        page.mouse.up()
        page.wait_for_timeout(400)
        bottom = page.locator('#panel').bounding_box()
        report('swipe opens the drawer', page.is_visible('#actions') and abs(bottom['y'] + bottom['height'] - 844) < 1)
        page.screenshot(path=out / 'mobile-open.png')
        page.click('#handle')
        page.wait_for_timeout(400)
        report('tap closes the drawer', not page.is_visible('#actions'))
        report('no scrolling', page.evaluate('document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight'))
        report('no page errors', not errors, '; '.join(errors))
        browser.close()
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
