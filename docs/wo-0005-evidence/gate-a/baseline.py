import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path(__file__).parent
base = sys.argv[1]
issues = []
result = {}

def watch(page):
    page.on('pageerror', lambda error: issues.append(str(error)))
    page.on('console', lambda msg: issues.append(msg.text) if msg.type == 'error' else None)
    page.on('response', lambda res: issues.append(f'{res.status} {res.url}') if res.status >= 400 else None)

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/chromium', args=[
        '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
    desktop = browser.new_page(viewport={'width': 1440, 'height': 900})
    for name, page in [('desktop', desktop), ('mobile-emulation', browser.new_page(
            viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True))]:
        watch(page)
        page.goto(base)
        page.wait_for_function('window.__pkpilot?.ready')
        result[name] = page.evaluate("""() => {
          const {scene} = __pkpilot;
          const ext = scene.gl.getExtension('WEBGL_debug_renderer_info');
          return {layers: scene.layers.length, textures: scene.layers.every(l => !!l.tex),
            overflow: document.documentElement.scrollWidth - innerWidth,
            webgl: scene.gl instanceof WebGL2RenderingContext,
            renderer: ext && scene.gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)};
        }""")
        assert result[name]['layers'] == 9 and result[name]['textures']
        assert result[name]['webgl'] and result[name]['overflow'] == 0
        if name != 'desktop':
            page.screenshot(path=out / 'mobile-emulation.png')
            page.close()

    desktop.evaluate("""() => {
      const {scene} = __pkpilot;
      const draw = scene.draw.bind(scene);
      let previous = '';
      window.rendered = [];
      scene.draw = () => {
        draw();
        if (scene.eyeState !== previous) {
          previous = scene.eyeState;
          rendered.push({state: previous, time: +scene.time.toFixed(3)});
        }
      };
    }""")
    desktop.wait_for_function("rendered.some(s => s.state === 'closed') && rendered.at(-1).state === 'open'")
    result['automatic_first_blink'] = desktop.evaluate('rendered')
    result['short_run_stats'] = desktop.evaluate('__pkpilot.stats()')
    desktop.locator('#toggle').click()
    frozen = desktop.evaluate('__pkpilot.scene.time')
    desktop.wait_for_timeout(100)
    assert desktop.evaluate('__pkpilot.scene.time') == frozen
    desktop.locator('#toggle').click()
    desktop.wait_for_function('t => __pkpilot.scene.time > t', arg=frozen)
    desktop.locator('#toggle').click()
    for slider in ('breath', 'hair'):
        desktop.locator(f'#{slider}').press('End')
        assert desktop.evaluate(f'__pkpilot.scene.{slider}') == 1
        assert desktop.locator(f'#{slider}-out').inner_text() == '100'

    # Sample the real renderer with each supposedly fixed layer in isolation.
    result['breath_only_changed_pixels'] = desktop.evaluate("""() => {
      const {scene} = __pkpilot;
      const gl = scene.gl;
      const layers = scene.layers;
      const read = (breath) => {
        scene.breath = breath;
        scene.draw();
        const pixels = new Uint8Array(gl.drawingBufferWidth * gl.drawingBufferHeight * 4);
        gl.readPixels(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight,
                       gl.RGBA, gl.UNSIGNED_BYTE, pixels);
        if (gl.getError() !== gl.NO_ERROR) throw Error('Readback failed');
        return pixels;
      };
      scene.time = 1.15;
      scene.hair = 0;
      try {
        return Object.fromEntries(['background','foreground'].map(name => {
          scene.layers = layers.filter(l => l.def.name === name);
          const a = read(0), b = read(1);
          let diff = 0;
          for (let i = 0; i < a.length; i += 4)
            if (a[i] !== b[i] || a[i+1] !== b[i+1] || a[i+2] !== b[i+2] || a[i+3] !== b[i+3]) diff++;
          return [name, diff];
        }));
      } finally { scene.layers = layers; }
    }""")
    desktop.evaluate('__pkpilot.set({breath:0,hair:0}); __pkpilot.setTime(0)')
    desktop.screenshot(path=out / 'desktop-rest.png')
    desktop.evaluate('__pkpilot.set({breath:1,hair:1}); __pkpilot.setTime(1.15)')
    desktop.screenshot(path=out / 'desktop-max-controls.png')

    inspector = browser.new_page(viewport={'width': 1440, 'height': 900})
    watch(inspector)
    inspector.goto(base + 'inspector.html')
    inspector.wait_for_function("document.querySelector('#facts').children.length > 0")
    inspector.locator('[data-eyes=closed]').click()
    assert inspector.locator('[data-eyes=closed]').get_attribute('aria-pressed') == 'true'
    inspector.screenshot(path=out / 'inspector-closed.png')
    browser.close()

result['browser_errors'] = issues
result['full_automatic_blink'] = [s['state'] for s in result['automatic_first_blink']] == [
    'open', 'half', 'closed', 'half', 'open']
result['fixed_background_and_table'] = all(v == 0 for v in result['breath_only_changed_pixels'].values())
result['controls_and_inspector'] = 'PASS'
print(json.dumps(result, indent=2))
raise SystemExit(1 if issues or not result['full_automatic_blink'] or not result['fixed_background_and_table'] else 0)
