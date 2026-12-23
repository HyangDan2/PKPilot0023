import type { BlinkRig } from './artwork';
import type { IdleScene } from './renderer';

/* ------------------------------------------------------------------ *
 * eye blink: irregular period, occasional double blink, image swap
 * ------------------------------------------------------------------ */
type EyeState = 'open' | 'half' | 'closed';
type Step = { at: number; state: EyeState };

const blinkStates: readonly EyeState[] = ['half', 'closed', 'half', 'open'];

const initialSeed = 0x2f6e2b1;

export function createBlink(scene: IdleScene, config: BlinkRig) {
  let steps: Step[] = [];
  let nextBlink = config.start;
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
    const double = rnd() < config.doubleChance;
    const append = (at: number) => {
      for (const [index, state] of blinkStates.entries()) {
        steps.push({ at, state });
        at += (config.durations[index] ?? 0) * blinkStrength;
      }
      return at;
    };
    let end = append(start);
    if (double) end = append(end + config.doubleInterval[0] + rnd() * config.doubleInterval[1]);
    nextBlink = end + (config.interval[0] + rnd() * config.interval[1] + (rnd() < config.longChance ? config.longDelay : 0)) * blinkPeriod;
  }

  function resetBlink(t = 0): void {
    steps = [];
    holdingEye = false;
    scene.eyeState = 'open';
    nextBlink = t + config.start * blinkPeriod;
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

  return {
    reset: resetBlink,
    update: updateBlink,
    trigger() { resetBlink(scene.time); nextBlink = scene.time; },
    hold(state: EyeState) {
      holdingEye = true;
      steps = [];
      nextBlink = scene.time + 3600;
      scene.eyeState = state;
    },
    configure({ strength, period }: { strength?: number; period?: number }) {
      if (strength !== undefined && Number.isFinite(strength)) {
        blinkStrength = strength <= 0 ? 0 : Math.min(2, Math.max(0.5, strength));
      }
      if (period !== undefined && Number.isFinite(period)) {
        blinkPeriod = Math.min(3, Math.max(0.5, period));
      }
      resetBlink(scene.time);
    },
  };
}
