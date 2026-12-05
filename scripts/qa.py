#!/usr/bin/env python3
"""Screenshot / smoke check for PKPilot0023."""
import asyncio, sys, json
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:4183/"

CHROME_ARGS = [
    "--no-sandbox",
    "--use-gl=angle",
    "--use-angle=swiftshader",
    "--enable-unsafe-swiftshader",
    "--disable-gpu-sandbox",
    "--disable-dev-shm-usage",
]


async def main():
    errors = []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=CHROME_ARGS)

        # ---- desktop ----
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        page = await ctx.new_page()
        page.on("console", lambda m: errors.append(f"[{m.type}] {m.text}") if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: errors.append(f"[pageerror] {e}"))
        await page.goto(URL, wait_until="load")
        try:
            await page.wait_for_function("window.__pkpilot && window.__pkpilot.ready", timeout=15000)
        except Exception as e:
            print("READY TIMEOUT:", e)
            print("collected:", errors)
            body = await page.evaluate("document.body.innerText.slice(0,400)")
            print("body:", body)
            await page.screenshot(path="scripts/fail.png")
            raise
        await page.wait_for_timeout(1000)

        info = await page.evaluate("""() => ({
            buf: [document.getElementById('stage').width, document.getElementById('stage').height],
            renderer: (() => { const gl = document.getElementById('stage').getContext('webgl2');
                if (!gl) return null; const d = gl.getExtension('WEBGL_debug_renderer_info');
                return d ? gl.getParameter(d.UNMASKED_RENDERER_WEBGL) : 'n/a'; })(),
            docW: document.documentElement.scrollWidth, docH: document.documentElement.scrollHeight,
            winW: window.innerWidth, winH: window.innerHeight,
        })""")
        print("desktop", json.dumps(info))
        await page.screenshot(path="scripts/shot-desktop.png")
        await page.evaluate("window.__pkpilot.holdEye('closed')")
        await page.wait_for_timeout(200)
        await page.screenshot(path="scripts/shot-desktop-closed.png")
        await page.evaluate("window.__pkpilot.holdEye('open')")
        box = await page.evaluate("document.getElementById('stage-wrap').getBoundingClientRect().toJSON()")
        # zoomed face crop
        await page.screenshot(path="scripts/shot-face.png", clip={
            "x": box["x"] + box["width"] * 0.30, "y": box["y"] + box["height"] * 0.10,
            "width": box["width"] * 0.40, "height": box["height"] * 0.42})
        await ctx.close()

        # ---- mobile ----
        m = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3,
                                is_mobile=True, has_touch=True)
        mp = await m.new_page()
        mp.on("pageerror", lambda e: errors.append(f"[mobile pageerror] {e}"))
        await mp.goto(URL, wait_until="load")
        await mp.wait_for_function("window.__pkpilot && window.__pkpilot.ready", timeout=15000)
        await mp.wait_for_timeout(900)
        minfo = await mp.evaluate("""() => ({
            docW: document.documentElement.scrollWidth, winW: window.innerWidth,
            docH: document.documentElement.scrollHeight, winH: window.innerHeight,
        })""")
        print("mobile", json.dumps(minfo))
        await mp.screenshot(path="scripts/shot-mobile.png")
        await m.close()

        print("errors:", errors)
        await b.close()


asyncio.run(main())
