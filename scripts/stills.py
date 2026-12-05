"""Capture the deliverable stills (PC open / PC blink / mobile) from the final build."""
import asyncio, sys
from playwright.async_api import async_playwright

URL = sys.argv[1]
OUT = "/workspace/downloads/pkpilot0023-idle"

ARGS = ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]


async def snap(b, w, h, dpr, t, path, mobile=False):
    ctx = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=dpr,
                              is_mobile=mobile, has_touch=mobile)
    pg = await ctx.new_page()
    await pg.goto(URL, wait_until="load")
    await pg.wait_for_function("window.__pkpilot && window.__pkpilot.ready")
    await pg.wait_for_timeout(600)
    await pg.evaluate("window.__pkpilot.captureReset()")
    await pg.evaluate("(t) => window.__pkpilot.setTime(t)", t)
    await pg.wait_for_timeout(400)
    state = await pg.evaluate("window.__pkpilot.scene.eyeState")
    await pg.screenshot(path=path)
    print(path, "eye:", state)
    await ctx.close()


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=ARGS)
        await snap(b, 1440, 900, 2, 9.7667, f"{OUT}/idle-frame-a.png")
        await snap(b, 1440, 900, 2, 9.7333, f"{OUT}/idle-frame-blink.png")
        await snap(b, 390, 844, 3, 9.7667, f"{OUT}/idle-mobile.png", mobile=True)
        await b.close()


asyncio.run(main())
