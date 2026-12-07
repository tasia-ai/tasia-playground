"""Offline browser smoke. Never print private source diagnostics."""
import io
import hashlib
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image
from playwright.sync_api import sync_playwright


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chromium",
            args=["--enable-unsafe-webgpu", "--enable-features=Vulkan", "--use-angle=vulkan"],
        )
        page = browser.new_page(viewport={"width": 800, "height": 650})
        errors = []
        requests = []
        def response(res):
            path = urlsplit(res.url).path
            category = ("document" if path == "/" else "favicon" if path == "/favicon.ico"
                        else "wasm" if path == "/aurora_browser_bg.wasm"
                        else "wasm-glue" if path == "/aurora_browser.js" else "other")
            requests.append((category, res.status))
        page.on("response", response)
        page.on("pageerror", lambda _: errors.append("pageerror"))
        def console(msg):
            if msg.type != "error":
                return
            text = msg.text.lower()
            category = ("resource-404" if "failed to load resource" in text and "404" in text
                        else "webgpu-validation" if "validation" in text
                        else "other")
            errors.append((category, hashlib.sha256(msg.text.encode()).hexdigest()[:16]))
        page.on("console", console)
        try:
            page.goto("http://127.0.0.1:8765/", wait_until="load")
            adapter = page.evaluate("""async () => {
              if (!navigator.gpu) return null;
              const a = await navigator.gpu.requestAdapter();
              if (!a) return null;
              const i = a.info || {};
              return {fallback: !!i.isFallbackAdapter,
                description: [i.vendor, i.architecture, i.device, i.description].join(' ')};
            }""")
            if not adapter:
                print("FAIL: WebGPU adapter unavailable; hardware acceleration not verified.")
                return 1
            desc = adapter["description"].lower()
            software = adapter["fallback"] or any(x in desc for x in ("swiftshader", "llvmpipe", "software"))
            print("WebGPU adapter: " + ("software (hardware acceleration unavailable)" if software else
                                        "available; hardware acceleration not independently verified"))
            page.wait_for_function("""() => {
              const s = document.querySelector('#renderer-status').textContent;
              return s.startsWith('Limited offline plaza preview') ||
                s.startsWith('Renderer unavailable') || s.startsWith('Plaza conversion failed') ||
                s === 'Bootstrap failed';
            }""", timeout=120000)
            status = page.locator("#renderer-status").inner_text()
            print("Status category:", "preview" if status.startswith("Limited offline plaza preview") else "failure")
            print("Canvas dimensions:", page.locator("#viewer-canvas").evaluate("(c) => ({width:c.width,height:c.height,clientWidth:c.clientWidth,clientHeight:c.clientHeight})"))
            if not status.startswith("Limited offline plaza preview"):
                print("FAIL: renderer initialization failed; private diagnostics withheld.")
                return 1
            page.wait_for_timeout(3000)
            print("GPU uncaptured error categories:", page.evaluate("() => window.gpuErrorCategories || []"))
            print("Canvas after delay:", page.locator("#viewer-canvas").evaluate("(c) => ({width:c.width,height:c.height,clientWidth:c.clientWidth,clientHeight:c.clientHeight})"))
            print("Offline diagnostics:", page.locator("#viewer-canvas").evaluate("""c => ({
              geometry:c.getAttribute('data-offline-geometry'),
              projection:c.getAttribute('data-offline-projection'),
              submission:c.getAttribute('data-offline-submission'),
              frames:c.getAttribute('data-offline-frames')
            })"""))
            print("Request categories and status:", requests)
            png = page.locator("#viewer-canvas").screenshot()
            image = Image.open(io.BytesIO(png)).convert("RGB")
            colors = image.getcolors(image.width * image.height)
            pixels = image.width * image.height
            image.thumbnail((400, 300))
            image.save(Path(os.environ["RUNNER_TEMP"], "browser-demo.png"))
            print("Browser errors:", errors)
            print("Colors:", len(colors) if colors else "too many", "dominant:", max(colors) if colors else "unknown")
            if not colors or len(colors) < 10 or max(count for count, _ in colors) > pixels * .995:
                print("FAIL: canvas is blank or nearly uniform.")
                return 1
            if errors:
                print(f"FAIL: {len(errors)} browser console/page errors; diagnostics withheld.")
                return 1
            print(f"PASS: offline canvas nonblank ({len(colors)} colors); no console/page errors.")
            return 0
        except Exception:
            print("FAIL: browser smoke timed out or encountered an error; diagnostics withheld.")
            return 1
        finally:
            browser.close()


sys.exit(main())
