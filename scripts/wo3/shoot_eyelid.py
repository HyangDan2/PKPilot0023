#!/usr/bin/env python3
"""Render the built PoC (desktop / eye zoom / mobile) with Playwright.

    python3 scripts/wo3/shoot_eyelid.py <dist-dir> <out-dir>

Screenshots use the real renderer (WebGL2, GPU path as shipped), hold each eye state
and crop the eye band from the canvas geometry the renderer reports, so the zooms are
the actual composited pixels rather than an offline blend.
"""
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

DIST = os.path.abspath(sys.argv[1])
OUT = os.path.abspath(sys.argv[2])
os.makedirs(OUT, exist_ok=True)


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=DIST, **k)

    def log_message(self, *a):
        pass


httpd = socketserver.TCPServer(('127.0.0.1', 0), Handler)
port = httpd.server_address[1]
threading.Thread(target=httpd.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{port}/'

EYE = (452, 352, 292, 200)      # eye band rect in stage px
eye_clip_css = None
errors = []


def geometry(page, pad=18):
    g = page.evaluate("""() => {
        const c = document.getElementById('stage');
        const r = c.getBoundingClientRect();
        const s = window.__pkpilot.scene;
        return {x: r.x, y: r.y, w: r.width, h: r.height,
                scale: s.scale, ox: s.originX, oy: s.originY,
                vw: s.viewW, vh: s.viewH};
    }""")
    dpr = g['vw'] / g['w']          # canvas buffer px per CSS px
    k = g['scale'] / dpr            # stage px -> CSS px
    x = g['x'] + (g['ox'] + EYE[0] * g['scale']) / dpr
    y = g['y'] + (g['oy'] + EYE[1] * g['scale']) / dpr
    return {'x': x - pad, 'y': y - pad, 'width': EYE[2] * k + 2 * pad, 'height': EYE[3] * k + 2 * pad}


with sync_playwright() as p:
    browser = p.chromium.launch(args=['--no-sandbox', '--enable-unsafe-swiftshader', '--use-gl=angle'])

    # ---- desktop (app frame)
    page = browser.new_page(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
    page.on('console', lambda m: errors.append(f'{m.type}: {m.text}') if m.type == 'error' else None)
    page.on('pageerror', lambda e: errors.append(f'pageerror: {e}'))
    page.goto(URL, wait_until='load')
    page.wait_for_function('window.__pkpilot && window.__pkpilot.ready', timeout=30000)
    page.evaluate('__pkpilot.captureReset(); __pkpilot.set({breath: 0, hair: 0})')
    for st in ('open', 'half', 'closed'):
        page.evaluate(f'__pkpilot.holdEye("{st}")')
        page.evaluate('__pkpilot.setTime(0)')
        page.wait_for_timeout(140)
        page.screenshot(path=os.path.join(OUT, f'desktop_{st}.png'))
    page.evaluate('__pkpilot.set({breath: 0.5, hair: 0.5}); __pkpilot.setTime(1.35)')
    page.wait_for_timeout(140)
    page.screenshot(path=os.path.join(OUT, 'desktop_motion.png'))
    page.evaluate('__pkpilot.set({breath: 0, hair: 0})')
    page.close()

    # ---- big stage zoom (eye band at ~4x native sampling)
    # QA-only layout override: the shipped app caps the stage at 900 px wide, and the
    # renderer caps dpr at 2, so the biggest on-screen detail is 1.5x native.  Widening
    # the app frame here lets the same renderer sample the texture ~4x for the review
    # crops; no artwork, layer or shader changes.
    zoom = browser.new_page(viewport={'width': 2200, 'height': 3000}, device_scale_factor=2)
    zoom.on('pageerror', lambda e: errors.append(f'zoom pageerror: {e}'))
    zoom.goto(URL, wait_until='load')
    zoom.wait_for_function('window.__pkpilot && window.__pkpilot.ready', timeout=30000)
    zoom.add_style_tag(content='.app{max-width:none !important;}')
    zoom.evaluate('__pkpilot.captureReset(); __pkpilot.set({breath: 0, hair: 0})')
    for st in ('open', 'half', 'closed'):
        zoom.evaluate(f'__pkpilot.holdEye("{st}")')
        zoom.evaluate('__pkpilot.setTime(0)')
        zoom.wait_for_timeout(200)
        clip = geometry(zoom, pad=26)
        zoom.screenshot(path=os.path.join(OUT, f'zoom_{st}.png'), clip=clip)
        print('zoom', st, {k: round(v, 1) for k, v in clip.items()})
    zoom.close()

    # ---- mobile
    mob = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=3)
    mob.on('pageerror', lambda e: errors.append(f'mobile pageerror: {e}'))
    mob.goto(URL, wait_until='load')
    mob.wait_for_function('window.__pkpilot && window.__pkpilot.ready', timeout=30000)
    mob.evaluate('__pkpilot.captureReset(); __pkpilot.set({breath: 0.5, hair: 0.5})')
    mob.evaluate('__pkpilot.holdEye("half")')
    mob.evaluate('__pkpilot.setTime(0.9)')
    mob.wait_for_timeout(200)
    mob.screenshot(path=os.path.join(OUT, 'mobile.png'))
    print(json.dumps({'mobile_overflow': mob.evaluate('document.documentElement.scrollWidth - window.innerWidth'),
                      'errors': errors}, ensure_ascii=False))
    mob.close()
    browser.close()
httpd.shutdown()
