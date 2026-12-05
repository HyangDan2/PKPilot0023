"""Capture the QA screenshots (canvas element shots) for WO-0002B.1."""
import asyncio, http.server, socketserver, sys, threading, os, json
from playwright.async_api import async_playwright

ROOT = "dist"
PORT = 4179
OUT = sys.argv[1] if len(sys.argv) > 1 else "qa/shots"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, *a):
        pass


def serve():
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()


GRID = [
    ("hair_front", "앞머리"),
    ("hair_side", "옆머리"),
    ("head", "머리"),
]


async def main():
    os.makedirs(OUT, exist_ok=True)
    serve()
    logs = []
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1600, "height": 1000}, device_scale_factor=2)
        page.on("console", lambda m: logs.append((m.type, m.text)))
        page.on("pageerror", lambda e: logs.append(("pageerror", str(e))))

        async def go(query, name, full=False):
            await page.goto(f"http://127.0.0.1:{PORT}/inspector.html?{query}", wait_until="networkidle")
            await page.wait_for_timeout(500)
            path = os.path.join(OUT, name + ".png")
            if full:
                await page.screenshot(path=path)
            else:
                await (await page.query_selector("#stage")).screenshot(path=path)
            print("shot", path)

        await go("mode=composite", "composite")
        await go("mode=composite&eyes=half", "composite-half")
        await go("mode=composite&eyes=closed", "composite-closed")
        for part, _ in GRID:
            await go(f"mode=composite&hide={part}", f"stress-{part}-hidden")
            await go(f"mode=composite&move={part}&idle=1", f"stress-{part}-idle1")
            await go(f"mode=composite&move={part}&idle=2", f"stress-{part}-idle2")
        await browser.close()

    errs = [l for l in logs if l[0] in ("error", "pageerror")]
    print(json.dumps({"console_errors": errs}, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
