"""Deterministic 30 fps capture of the real app frame.

Each frame = the static page chrome (screenshot once, with the preview hidden) plus the
actual WebGL canvas drawn at that animation instant, composited inside the browser and
exported as JPEG. That keeps the capture independent of the container's software
rasteriser speed while still being genuine render output of every frame.
"""
import asyncio, sys, os, shutil, time, base64, json
from playwright.async_api import async_playwright

URL = sys.argv[1]
FPS = int(sys.argv[2]) if len(sys.argv) > 2 else 30
DUR = float(sys.argv[3]) if len(sys.argv) > 3 else 31.0
OUT = sys.argv[4] if len(sys.argv) > 4 else "scripts/frames"
START = float(sys.argv[5]) if len(sys.argv) > 5 else 0.0

SETUP = """(chromeDataUrl) => new Promise(async (res) => {
  const bg = new Image();
  bg.src = chromeDataUrl;
  await bg.decode();
  window.__cap = { bg };
  res([bg.naturalWidth, bg.naturalHeight]);
})"""

FRAME = """(t) => {
  window.__pkpilot.setTime(t);
  const c = document.getElementById('stage');
  const r = c.getBoundingClientRect();
  const cap = window.__cap;
  if (!cap.out) {
    cap.out = document.createElement('canvas');
    cap.out.width = cap.bg.naturalWidth;
    cap.out.height = cap.bg.naturalHeight;
    cap.ctx = cap.out.getContext('2d');
  }
  const ctx = cap.ctx;
  ctx.clearRect(0, 0, cap.out.width, cap.out.height);
  ctx.drawImage(cap.bg, 0, 0);
  ctx.drawImage(c, Math.round(r.x), Math.round(r.y), c.width, c.height);
  return { img: cap.out.toDataURL('image/jpeg', 0.95), eye: window.__pkpilot.scene.eyeState };
}"""


async def main():
    if START == 0:
        shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: print("PAGEERROR", e))
        await pg.goto(URL, wait_until="load")
        await pg.wait_for_function("window.__pkpilot && window.__pkpilot.ready")
        await pg.wait_for_timeout(900)
        await pg.evaluate("window.__pkpilot.captureReset()")

        await pg.evaluate("document.getElementById('stage').style.opacity = '0'")
        await pg.wait_for_timeout(150)
        await pg.screenshot(path="scripts/chrome.png")
        await pg.evaluate("document.getElementById('stage').style.opacity = '1'")

        with open("scripts/chrome.png", "rb") as fh:
            chrome_url = "data:image/png;base64," + base64.b64encode(fh.read()).decode()
        print("chrome loaded", await pg.evaluate(SETUP, chrome_url))

        i0 = int(round(START * FPS))
        n = int(FPS * DUR)
        t0 = time.time()
        states = {}
        for i in range(i0, i0 + n):
            res = await pg.evaluate(FRAME, i / FPS)
            with open(f"{OUT}/f{i:05d}.jpg", "wb") as fh:
                fh.write(base64.b64decode(res["img"].split(",", 1)[1]))
            st = res["eye"]
            states[st] = states.get(st, 0) + 1
            if (i - i0) % 100 == 0:
                print(f"  {i}/{i0+n}  {time.time()-t0:.1f}s", flush=True)
        print("captured", n, "frames in", round(time.time() - t0, 1), "s; eye states:", states)
        await b.close()


asyncio.run(main())
