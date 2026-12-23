#!/usr/bin/env python3
"""Local headless check of the built PoC: WebGL2, console errors, motion, screenshots."""
import http.server
import json
import os
import socketserver
import threading
import time

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DIST = os.path.join(ROOT, 'dist')
OUT = os.path.join(ROOT, 'work', 'shots')
os.makedirs(OUT, exist_ok=True)


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=DIST, **k)

    def log_message(self, *a):
        pass


httpd = socketserver.TCPServer(('127.0.0.1', 0), Handler)
port = httpd.server_address[1]
threading.Thread(target=httpd.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{port}/'

results = {}
errors = []
with sync_playwright() as p:
    browser = p.chromium.launch(args=['--no-sandbox', '--enable-unsafe-swiftshader', '--use-gl=angle'])
    page = browser.new_page(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
    page.on('console', lambda m: errors.append(f'{m.type}: {m.text}') if m.type in ('error', 'warning') else None)
    page.on('pageerror', lambda e: errors.append(f'pageerror: {e}'))
    t0 = time.time()
    page.goto(base, wait_until='load')
    page.wait_for_function('window.__pkpilot && window.__pkpilot.ready', timeout=30000)
    results['boot_s'] = round(time.time() - t0, 2)
    results['webgl2'] = page.evaluate("""() => {
        const c = document.createElement('canvas');
        const gl = c.getContext('webgl2');
        return gl ? (gl.getParameter(gl.RENDERER) + ' | ' + gl.getParameter(gl.VENDOR)) : 'none';
    }""")
    results['layers'] = page.evaluate('window.__pkpilot.scene.layers.map(l => l.def.name)')
    results['stage'] = page.evaluate('window.__pkpilot.scene.manifest.stage')

    page.evaluate('__pkpilot.captureReset()')
    page.evaluate('__pkpilot.set({breath: 0, hair: 0})')
    page.evaluate('__pkpilot.setTime(0.0)')
    page.screenshot(path=os.path.join(OUT, 'rest.png'))

    page.evaluate('__pkpilot.set({breath: 1, hair: 1})')
    for i, t in enumerate((0.9, 1.35, 1.8, 2.25)):
        page.evaluate(f'__pkpilot.setTime({t})')
        page.screenshot(path=os.path.join(OUT, f'motion_{i}_{t}.png'))

    # eye states
    for st in ('half', 'closed'):
        page.evaluate(f'__pkpilot.holdEye("{st}")')
        page.evaluate('__pkpilot.setTime(0)')
        page.wait_for_timeout(120)
        page.screenshot(path=os.path.join(OUT, f'eyes_{st}.png'))
    page.evaluate('__pkpilot.holdEye("open")')

    # free run
    page.evaluate('__pkpilot.setTime(0)')
    page.evaluate('__pkpilot.play()')
    page.wait_for_timeout(4000)
    stats = page.evaluate('__pkpilot.stats()')
    results['stats'] = stats

    # mobile
    mob = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
    mob.on('pageerror', lambda e: errors.append(f'mobile pageerror: {e}'))
    mob.goto(base, wait_until='load')
    mob.wait_for_function('window.__pkpilot && window.__pkpilot.ready', timeout=30000)
    mob.evaluate('__pkpilot.setTime(0.8)')
    mob.screenshot(path=os.path.join(OUT, 'mobile.png'))
    results['mobile_overflow'] = mob.evaluate('document.documentElement.scrollWidth - window.innerWidth')
    results['mobile_buffer'] = mob.evaluate('[document.querySelector("canvas").width, document.querySelector("canvas").height]')

    browser.close()
httpd.shutdown()

results['console'] = errors
print(json.dumps(results, ensure_ascii=False, indent=1))
