"""Grouped offline probe: print bounded diagnostics only, never raw errors."""
import hashlib
import os
from pathlib import Path
from playwright.sync_api import sync_playwright


def console_category(text):
    text = text.lower()
    categories = {
        "device-lost": ("device lost", "device is lost", "device was lost", "device has been lost"),
        "device-destroyed": ("device destroyed", "device is destroyed", "device was destroyed"),
        "buffer-destroyed": ("buffer destroyed", "buffer is destroyed", "buffer was destroyed"),
        "buffer-map": ("mapasync", "mapping", "mapped", "map operation"),
        "validation": ("validation", "invalid"),
        "memory": ("out of memory", "out-of-memory", "allocation"),
        "gpu-process": ("gpu process", "gpu process crashed", "context lost"),
        "panic": ("panic", "unreachable"),
    }
    found = [name for name, needles in categories.items() if any(n in text for n in needles)]
    return "console-error:" + (",".join(found) if found else "other")


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chromium", args=[
            "--enable-unsafe-webgpu", "--enable-features=Vulkan", "--use-angle=vulkan"
        ])
        page = browser.new_page(viewport={"width": 800, "height": 650})
        page.add_init_script("""(() => {
          window.readbackCategories = [];
          const classify = e => {
            const name = ['OperationError', 'AbortError', 'InvalidStateError'].includes(e?.name) ? e.name : 'other';
            const s = String(e?.message || '').toLowerCase();
            const tags = [
              ['device-lost', /device.{0,30}lost|lost.{0,30}device/],
              ['destroyed', /destroy/], ['unmapped', /unmap/],
              ['mapping', /mapping|mapped|mapasync/], ['validation', /validat|invalid/],
              ['aborted', /abort|cancel/], ['memory', /memory|allocation/]
            ].filter(([, re]) => re.test(s)).map(([tag]) => tag);
            return name + ':' + (tags.join(',') || 'other');
          };
          if (globalThis.GPUBuffer) {
            const original = GPUBuffer.prototype.mapAsync;
            GPUBuffer.prototype.mapAsync = function(...args) {
              const result = original.apply(this, args);
              result.catch(e => { window.readbackCategories.push(classify(e)); });
              return result;
            };
          }
          if (globalThis.GPUAdapter) {
            const original = GPUAdapter.prototype.requestDevice;
            GPUAdapter.prototype.requestDevice = function(...args) {
              const result = original.apply(this, args);
              result.then(d => d.lost.then(info => {
                window.readbackCategories.push('device-lost:' +
                  (info.reason === 'destroyed' ? 'destroyed' : 'unknown'));
              }), () => {});
              return result;
            };
          }
        })();""")
        errors = []
        page.on("pageerror", lambda _: errors.append("pageerror"))
        page.on("console", lambda m: errors.append(
            console_category(m.text)
        ) if m.type == "error" else None)
        try:
            page.goto("http://127.0.0.1:8765/blank.html", wait_until="load")
            try:
                probe = page.evaluate("""async () => {
                    if (!navigator.gpu) return 'no-api';
                    try {
                        const a = await navigator.gpu.requestAdapter();
                        if (!a) return 'no-adapter';
                        const i = a.info || {};
                        const d = [i.vendor, i.architecture, i.device, i.description].join(' ').toLowerCase();
                        return i.isFallbackAdapter || /swiftshader|llvmpipe|software/.test(d)
                          ? 'software-adapter' : 'adapter-hardware-unverified';
                    } catch (_) { return 'adapter-request-error'; }
                }""")
            except Exception:
                probe = "probe-evaluation-error"
            print("Blank localhost WebGPU probe:", probe, flush=True)
            print("App phase: same page and browser context", flush=True)
            page.goto("http://127.0.0.1:8765/", wait_until="load")
            for second in range(31):
                sample = page.evaluate("""() => {
                    const c = document.querySelector('#viewer-canvas');
                    const s = document.querySelector('#renderer-status')?.textContent || '';
                    const category = s.startsWith('Limited offline plaza preview') ? 'preview'
                      : s.startsWith('Renderer unavailable') ? 'renderer-unavailable'
                      : s.startsWith('Plaza conversion failed') ? 'conversion-failed'
                      : s === 'Bootstrap failed' ? 'bootstrap-failed' : 'loading';
                    const allowed = ['startup:surface', 'startup:adapter', 'startup:device',
                      'startup:surface-format', 'startup:surface-copy-unavailable',
                      'startup:post', 'startup:scene', 'startup:offline-opaque',
                      'startup:configure', 'startup:other'];
                    const startup = c?.getAttribute('data-offline-startup');
                    return {status:category, startup:allowed.includes(startup) ? startup : null,
                      geometry:c?.getAttribute('data-offline-geometry'),
                      projection:c?.getAttribute('data-offline-projection'),
                      submission:c?.getAttribute('data-offline-submission'), gpu:c?.getAttribute('data-offline-gpu'),
                      frames:c?.getAttribute('data-offline-frames'),
                      gpuErrors:window.gpuErrorCategories || [], readback:window.readbackCategories || []};
                }""")
                print("Scene trace", second, sample, flush=True)
                if sample["status"] in ("renderer-unavailable", "conversion-failed", "bootstrap-failed"):
                    break
                if second < 30:
                    page.wait_for_timeout(1000)
            page.locator("#viewer-canvas").screenshot(path=str(Path(os.environ["RUNNER_TEMP"]) / "browser-demo.png"))
            print("Browser error categories/hashes:", errors, flush=True)
            if sample["status"] != "preview":
                print("FAIL: app did not reach preview; see independent blank probe.", flush=True)
                return 1
            print("Preview reached; screenshot is diagnostic, not visual validation.", flush=True)
            return 0
        except Exception:
            print("FAIL: diagnostic navigation or capture failed; details withheld.", flush=True)
            return 1
        finally:
            browser.close()


if __name__ == "__main__":
    raise SystemExit(main())

