import './style.css';
import { IdleScene } from '../engine/renderer';
import { secondaryMode } from '../engine/secondary';
import { createBlink } from '../engine/blink';
import { ArtworkError } from '../engine/artwork';
import { loadSelected, selectIdle } from './package-selection';

const canvas = document.getElementById('stage') as HTMLCanvasElement;
const wrap = document.getElementById('stage-wrap') as HTMLElement;
const fallback = document.getElementById('fallback') as HTMLElement;
const toggle = document.getElementById('toggle') as HTMLButtonElement;
const toggleLabel = document.getElementById('toggle-label') as HTMLElement;
const breath = document.getElementById('breath') as HTMLInputElement;
const breathOut = document.getElementById('breath-out') as HTMLOutputElement;
const hair = document.getElementById('hair') as HTMLInputElement;
const hairOut = document.getElementById('hair-out') as HTMLOutputElement;

let scene: IdleScene;

function setPlaying(playing: boolean): void {
  scene.paused = !playing;
  toggle.setAttribute('aria-pressed', String(playing));
  toggleLabel.textContent = playing ? '일시정지' : '재생';
}

function syncRange(el: HTMLInputElement, out: HTMLOutputElement, value: number): void {
  el.value = String(Math.round(value * 100));
  out.textContent = String(Math.round(value * 100));
  el.style.setProperty('--fill', `${Math.round(value * 100)}%`);
}

async function init(): Promise<void> {
  let blink: ReturnType<typeof createBlink>;
  let initialStrength: number;
  try {
    const params = new URLSearchParams(location.search);
    const loaded = await loadSelected();
    const { artwork, strength } = selectIdle(loaded.artwork, params);
    const { action, moves } = loaded;
    const trial = params.get('articulation');
    initialStrength = strength;
    scene = IdleScene.create(canvas, artwork, {
      action,
      moves,
      gesture: params.get('gesture') === '1',
      expressive: params.get('expressive') === '1',
      trial: trial === 'head' || trial === 'arm' || trial === 'both' ? trial : undefined,
      range: params.has('range') ? Number(params.get('range')) : undefined,
      // The natural idle is the whole combined loop; ?gateb still isolates one motion.
      secondary: secondaryMode(params.get('gateb') ?? (params.get('idle') === 'natural' ? 'combined' : null)),
      spring: params.get('spring') ?? undefined,
    });
    scene.view = loaded.view;
    if (action) scene.actionTime = 0;
    const list = document.getElementById('moves') as HTMLElement;
    list.hidden = !moves.length;
    list.append(...moves.map(({ def }) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'btn';
      button.textContent = def.label;
      button.addEventListener('click', () => { if (scene.paused) setPlaying(true); scene.play(def.id); });
      return button;
    }));
    blink = createBlink(scene, artwork.manifest.rig.blink);
  } catch (err) {
    if (err instanceof ArtworkError) fallback.textContent = err.message;
    fallback.hidden = false;
    wrap.classList.add('no-webgl');
    console.error(err);
    return;
  }

  scene.breath = initialStrength;
  scene.hair = initialStrength;
  syncRange(breath, breathOut, scene.breath);
  syncRange(hair, hairOut, scene.hair);

  const fit = () => scene.resize();
  fit();
  new ResizeObserver(fit).observe(wrap);
  window.addEventListener('resize', fit);
  window.addEventListener('orientationchange', fit);

  toggle.addEventListener('click', () => setPlaying(scene.paused));
  breath.addEventListener('input', () => {
    scene.breath = Number(breath.value) / 100;
    syncRange(breath, breathOut, scene.breath);
  });
  hair.addEventListener('input', () => {
    scene.hair = Number(hair.value) / 100;
    syncRange(hair, hairOut, scene.hair);
  });
  window.addEventListener('keydown', (e) => {
    if (e.code === 'Space') {
      e.preventDefault();
      setPlaying(scene.paused);
    }
  });

  scene.onFrame = (t) => blink.update(t);
  scene.start();

  // ----------------- test / measurement hooks -----------------
  const pct = (arr: number[], p: number): number => {
    if (arr.length === 0) return 0;
    const s = [...arr].sort((a, b) => a - b);
    return s[Math.min(s.length - 1, Math.floor((p / 100) * s.length))];
  };
  (window as unknown as Record<string, unknown>).__pkpilot = {
    ready: true,
    scene,
    play: () => setPlaying(true),
    pause: () => setPlaying(false),
    blink: blink.trigger,
    holdEye: blink.hold,
    reset: () => {
      scene.frames = [];
      scene.drawMs = [];
    },
    /** capture helpers: put the whole animation back to a deterministic state at t=0 */
    captureReset: () => {
      scene.paused = true;
      scene.time = 0;
      if (scene.action) scene.actionTime = 0;
      blink.reset();
    },
    setTime: (t: number) => {
      scene.time = t;
      if (scene.action) scene.actionTime = t % scene.action.def.duration;
      blink.update(t, true);
      scene.draw();
    },
    set: (o: { breath?: number; hair?: number }) => {
      if (o.breath !== undefined) scene.breath = o.breath;
      if (o.hair !== undefined) scene.hair = o.hair;
    },
    setBlink: blink.configure,
    stats: () => {
      const f = scene.frames.filter((v) => v > 0);
      const d = scene.drawMs;
      return {
        samples: f.length,
        avgFrameMs: f.reduce((a, b) => a + b, 0) / Math.max(1, f.length),
        p95FrameMs: pct(f, 95),
        p99FrameMs: pct(f, 99),
        avgDrawMs: d.reduce((a, b) => a + b, 0) / Math.max(1, d.length),
        p95DrawMs: pct(d, 95),
        firstFrameMs: scene.firstFrameMs,
        dpr: window.devicePixelRatio,
        buffer: [canvas.width, canvas.height],
      };
    },
  };
}

void init();
