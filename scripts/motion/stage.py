"""Frames of a motion, drawn by the engine in the studio. Used by sheet.py and video.py.

Needs a running site: npm run build, then npm run preview (http://127.0.0.1:4173).
Do not build again while a script here is running, because the build empties dist/.
"""
import base64
import io
from contextlib import contextmanager

from PIL import Image
from playwright.sync_api import sync_playwright

DRAW = """([t, action, end, breath, only]) => {
  const k = window.__pkpilot;
  if (t < 0) k.seek(0); else if (end && t >= end) k.seek(t - end); else k.seek(t, action);
  if (!breath) k.scene.breath = 0;
  const before = new Set(k.scene.hidden);
  if (only) for (const name of k.scene.drawn) if (!only.includes(name)) k.scene.hidden.add(name);
  k.scene.draw();
  const data = document.getElementById('stage').toDataURL('image/png');
  k.scene.hidden.clear();
  before.forEach(name => k.scene.hidden.add(name));
  return data;
}"""


@contextmanager
def stage(args):
    """draw(seconds) gives the whole stage. Below 0 it is the idle, and from `end` on it is the idle again.
    only: names of the layers to draw."""
    with sync_playwright() as p:
        browser = p.chromium.launch(args=['--enable-gpu'])
        page = browser.new_page(viewport={'width': 1086, 'height': 1448})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(f'{args.url}/?character={args.character}&background=none&at={args.at}&pose={args.action}&tab=make')
        page.wait_for_function('window.__pkpilot && window.__pkpilot.ready', timeout=30000)
        page.evaluate('window.__pkpilot.pause()')

        def draw(t, end=None, breath=True, only=None):
            data = page.evaluate(DRAW, [t, args.action, end, breath, only])
            image = Image.open(io.BytesIO(base64.b64decode(data.split(',')[1]))).convert('RGBA')
            back = Image.new('RGBA', image.size, args.back)
            back.alpha_composite(image)
            return back.convert('RGB')

        yield draw
        browser.close()
    if errors:
        raise SystemExit(f'page errors: {errors}')


def options(parser):
    parser.add_argument('action', help='id of the motion, for example fall')
    parser.add_argument('--character', default='hyangdani')
    parser.add_argument('--url', default='http://127.0.0.1:4173')
    parser.add_argument('--at', default='190,252,0.42', help='x,y,scale of the character on the 1086x1448 stage')
    parser.add_argument('--back', default='#ece9f6', help='background colour. Look at a dark one too')
    return parser


def crop(image, part):
    """part: x,y,w,h as shares of the stage"""
    x, y, w, h = part
    return image.crop((int(x * image.width), int(y * image.height), int((x + w) * image.width), int((y + h) * image.height)))


def numbers(text):
    return [float(value) for value in text.split(',')]
