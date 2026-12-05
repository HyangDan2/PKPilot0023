"""Serve dist/ and capture the WO-0002B.1 inspector screens with Playwright.

usage: python3 scripts/wo2b1/shots.py <outdir> [--only name,name]
"""
import asyncio, http.server, socketserver, sys, threading, os, json
from playwright.async_api import async_playwright

ROOT = "dist"
PORT = 4178


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, *a):
        pass


def serve():
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


async def main(outdir, only):
    os.makedirs(outdir, exist_ok=True)
    serve()
    logs = []
    shots = []

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1600, "height": 1000}, device_scale_factor=2)
        page.on("console", lambda m: logs.append((m.type, m.text)))
        page.on("pageerror", lambda e: logs.append(("pageerror", str(e))))

        async def shot(name, query, full=True):
            if only and name not in only:
                return
            await page.goto(f"http://127.0.0.1:{PORT}/inspector.html?{query}", wait_until="networkidle")
            await page.wait_for_timeout(600)
            path = os.path.join(outdir, name + ".png")
            await page.screenshot(path=path, full_page=full)
            shots.append(path)
            print("shot", path)

        await shot("inspector-reference", "mode=reference")
        await shot("inspector-parts", "mode=parts")
        await shot("inspector-composite", "mode=composite")
        await shot("inspector-exploded", "mode=exploded")
        await shot("inspector-composite-half", "mode=composite&eyes=half")
        await shot("inspector-composite-closed", "mode=composite&eyes=closed")
        await shot("inspector-stress-hide-front", "mode=composite&hide=hair_front")
        await browser.close()

    errs = [l for l in logs if l[0] in ("error", "pageerror")]
    print(json.dumps({"console_errors": errs, "logs": len(logs), "shots": shots}, ensure_ascii=False))


if __name__ == "__main__":
    out = sys.argv[1]
    only = set(sys.argv[3].split(",")) if len(sys.argv) > 3 and sys.argv[2] == "--only" else set()
    asyncio.run(main(out, only))
