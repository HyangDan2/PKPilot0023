import asyncio, json, sys
from playwright.async_api import async_playwright

URL = sys.argv[1]
W, H = (int(x) for x in (sys.argv[2:4] if len(sys.argv) > 3 else ("1440", "900")))
DPR = float(sys.argv[4]) if len(sys.argv) > 4 else 2

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        ctx = await b.new_context(viewport={"width": W, "height": H}, device_scale_factor=DPR)
        pg = await ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(f"{m.type}: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        t0 = await pg.evaluate("performance.now()")
        await pg.goto(URL, wait_until="load")
        await pg.wait_for_function("window.__pkpilot && window.__pkpilot.ready")
        t_ready = await pg.evaluate("performance.now()")
        nav = await pg.evaluate("""() => {
            const n = performance.getEntriesByType('navigation')[0];
            const paints = performance.getEntriesByType('paint').map(p => [p.name, p.startTime]);
            return {domContentLoaded: n.domContentLoadedEventEnd, load: n.loadEventEnd, paints};
        }""")
        await pg.wait_for_timeout(1200)
        await pg.evaluate("window.__pkpilot.reset()")
        await pg.wait_for_timeout(6000)
        stats = await pg.evaluate("window.__pkpilot.stats()")
        # long-task / jank check
        print(json.dumps({"ready_ms": t_ready, "nav": nav, "stats": stats, "errors": errs}, indent=1))
        await b.close()

asyncio.run(main())
