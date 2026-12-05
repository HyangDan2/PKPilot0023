"""Gate B — Part Inspector screenshots (Chromium + WebGL2 via SwiftShader)."""
import asyncio, sys
from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:4183'
OUT = '/workspace/downloads/pkpilot0023-gate-b'
ARGS = ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=ARGS)
        ctx = await b.new_context(viewport={'width': 1500, 'height': 1000}, device_scale_factor=1.5)
        pg = await ctx.new_page()
        await pg.goto(f'{BASE}/inspector.html', wait_until='load')
        await pg.wait_for_function("document.getElementById('status').textContent.includes('composite')")
        await pg.wait_for_timeout(900)

        for mode in ('composite', 'parts', 'original', 'idle'):
            await pg.click(f'button[data-mode="{mode}"]')
            await pg.wait_for_timeout(1200 if mode == 'idle' else 500)
            await pg.screenshot(path=f'{OUT}/inspector-{mode}.png')
            print('shot', mode)

        # idle with a half-closed eye, to show the eye states drive the rig
        await pg.evaluate("""() => {
          const b = document.getElementById('blink');
          b && b.click();
        }""")
        await pg.wait_for_timeout(1200)
        await pg.screenshot(path=f'{OUT}/inspector-idle-blink.png')
        print('shot idle-blink')
        await ctx.close()
        await b.close()


asyncio.run(main())
