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

const blinkStates: readonly EyeState[] = ['half', 'closed', 'half', 'open'];
const blinkDurations = [0.060, 0.075, 0.055];
const initialSeed = 0x2f6e2b1;

let steps: Step[] = [];
let nextBlink = 2.2;
let seed = initialSeed;
let blinkStrength = 1;
let blinkPeriod = 1;
let lastBlinkTime = 0;
let holdingEye = false;

function rnd(): number {
  seed = (seed * 1664525 + 1013904223) >>> 0;
  return seed / 4294967296;
}

function scheduleBlink(start: number): void {
  const double = rnd() < 0.24;
  const append = (at: number) => {
    for (const [index, state] of blinkStates.entries()) {
      steps.push({ at, state });
      at += (blinkDurations[index] ?? 0) * blinkStrength;
    }
    return at;
  };
  let end = append(start);
  if (double) end = append(end + 0.15 + rnd() * 0.06);
  nextBlink = end + (2.1 + rnd() * 4.4 + (rnd() < 0.18 ? 3.4 : 0)) * blinkPeriod;
}

function resetBlink(t = 0): void {
  steps = [];
  holdingEye = false;
  scene.eyeState = 'open';
  nextBlink = t + 2.2 * blinkPeriod;
  lastBlinkTime = t;
  seed = initialSeed;
}

function updateBlink(t: number, seek = false): void {
  if (scene.paused && !seek) return;
  if (holdingEye && t < nextBlink) return;
  if (holdingEye) holdingEye = false;
  if (seek && t < lastBlinkTime) resetBlink();
  lastBlinkTime = t;
  if (blinkStrength === 0) return;

  // Timeline seeks may consume elapsed states. Live playback draws every transition.
  do {
    if (!steps.length && t >= nextBlink) scheduleBlink(seek ? nextBlink : t);
    const step = steps[0];
    if (!step || t < step.at) return;
    steps.shift();
    scene.eyeState = step.state;
    if (!seek) {
      // A late frame shifts the rest of the sequence and preserves its dwell times.
      const delay = t - step.at;
      for (const pending of steps) pending.at += delay;
      nextBlink += delay;
    }
  } while (seek);
}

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
      resetBlink(scene.time);
      nextBlink = scene.time;
    },
    holdEye: (s: EyeState) => {
      holdingEye = true;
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
      resetBlink();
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
    setBlink: ({ strength, period }: { strength?: number; period?: number }) => {
      if (strength !== undefined && Number.isFinite(strength)) {
        blinkStrength = strength <= 0 ? 0 : Math.min(2, Math.max(0.5, strength));
      }
      if (period !== undefined && Number.isFinite(period)) {
        blinkPeriod = Math.min(3, Math.max(0.5, period));
      }
      resetBlink(scene.time);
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
