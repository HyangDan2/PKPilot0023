import './style.css';
import { IdleScene } from './renderer';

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

/* ------------------------------------------------------------------ *
 * eye blink: irregular period, occasional double blink, image swap
 * ------------------------------------------------------------------ */
type EyeState = 'open' | 'half' | 'closed';
type Step = { at: number; state: EyeState };

let steps: Step[] = [];
let nextBlink = 2.2;

/* deterministic pseudo-random: the blink pattern is identical in every session and at
   every capture offset, so a frame-exact recording can be captured in pieces */
let seed = 0x2f6e2b1;
function rnd(): number {
  seed = (seed * 1664525 + 1013904223) >>> 0;
  return seed / 4294967296;
}

function scheduleBlink(base: number): void {
  const double = rnd() < 0.24;
  const baseSeq = [
    [0.06, 'half'],
    [0.075, 'closed'],
    [0.055, 'half'],
    [0.0, 'open'],
  ] as const;
  const out: Step[] = [];
  let at = base;
  for (const [d, s] of baseSeq) {
    at += d;
    out.push({ at, state: s as EyeState });
  }
  if (double) {
    at += 0.15 + rnd() * 0.06;
    for (const [d, s] of baseSeq) {
      at += d * 0.92;
      out.push({ at, state: s as EyeState });
    }
  }
  steps = out;
  nextBlink = at + 2.1 + rnd() * 4.4 + (rnd() < 0.18 ? 3.4 : 0);
}

function updateBlink(t: number, force = false): void {
  if (scene.paused && !force) return;
  let guard = 0;
  while (t >= nextBlink && guard++ < 40) scheduleBlink(nextBlink);
  while (steps.length > 0 && t >= steps[0].at) {
    scene.eyeState = steps.shift()!.state;
  }
}

/* ------------------------------------------------------------------ */
function setPlaying(playing: boolean): void {
  scene.paused = !playing;
  toggle.setAttribute('aria-pressed', String(playing));
  toggleLabel.textContent = playing ? '일시정지' : '재생';
  if (!playing) {
    steps = [];
    scene.eyeState = 'open';
    nextBlink = scene.time + 1.2;
  }
}

function syncRange(el: HTMLInputElement, out: HTMLOutputElement, value: number): void {
  el.value = String(Math.round(value * 100));
  out.textContent = String(Math.round(value * 100));
  el.style.setProperty('--fill', `${Math.round(value * 100)}%`);
}

async function init(): Promise<void> {
  try {
    scene = await IdleScene.create(canvas);
  } catch (err) {
    fallback.hidden = false;
    wrap.classList.add('no-webgl');
    console.error(err);
    return;
  }

  scene.breath = Number(breath.value) / 100;
  scene.hair = Number(hair.value) / 100;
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

  scene.onFrame = (t) => updateBlink(t);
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
    blink: () => {
      steps = [];
      nextBlink = scene.time;
    },
    holdEye: (s: EyeState) => {
      steps = [];
      nextBlink = scene.time + 3600;
      scene.eyeState = s;
    },
    reset: () => {
      scene.frames = [];
      scene.drawMs = [];
    },
    /** capture helpers: put the whole animation back to a deterministic state at t=0 */
    captureReset: () => {
      scene.paused = true;
      scene.time = 0;
      scene.eyeState = 'open';
      steps = [];
      nextBlink = 2.2;
      seed = 0x2f6e2b1;
    },
    setTime: (t: number) => {
      scene.time = t;
      updateBlink(t, true);
      scene.draw();
    },
    set: (o: { breath?: number; hair?: number }) => {
      if (o.breath !== undefined) scene.breath = o.breath;
      if (o.hair !== undefined) scene.hair = o.hair;
    },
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
