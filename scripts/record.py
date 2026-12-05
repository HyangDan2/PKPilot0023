import asyncio, sys, os, glob, shutil
from playwright.async_api import async_playwright

URL = sys.argv[1]
SECONDS = float(sys.argv[2]) if len(sys.argv) > 2 else 33
OUTDIR = "scripts/rec"

async def main():
    shutil.rmtree(OUTDIR, ignore_errors=True)
    os.makedirs(OUTDIR, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        ctx = await b.new_context(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=1,
            record_video_dir=OUTDIR,
            record_video_size={"width": 1440, "height": 900},
        )
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        await pg.goto(URL, wait_until="load")
        await pg.wait_for_function("window.__pkpilot && window.__pkpilot.ready")
        t0 = await pg.evaluate("performance.now()")
        await pg.wait_for_timeout(int(SECONDS * 1000))
        st = await pg.evaluate("window.__pkpilot.stats()")
        print("playback stats:", st)
        print("errors:", errs)
        await ctx.close()
        await b.close()
    vids = sorted(glob.glob(f"{OUTDIR}/*.webm"))
    print("video:", vids)
    if vids:
        os.rename(vids[0], f"{OUTDIR}/idle-raw.webm")

asyncio.run(main())
