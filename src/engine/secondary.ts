import type { SecondaryRig } from './artwork';

export const secondaryModes = ['finger', 'hair', 'head-hair', 'arm-finger', 'combined'] as const;
type PreviewMode = typeof secondaryModes[number];

export function secondaryMode(value: string | null): PreviewMode | undefined {
  return secondaryModes.find(mode => mode === value);
}

export function secondaryFlags(mode: PreviewMode) {
  return {
    finger: mode === 'finger' || mode === 'arm-finger' || mode === 'combined',
    hair: mode === 'hair' || mode === 'head-hair' || mode === 'combined',
    head: mode === 'head-hair' || mode === 'combined',
    arm: mode === 'arm-finger' || mode === 'combined',
  };
}

const STEP = 1 / 240;

export function makeHairSpring(rig: SecondaryRig, preset: string, drive: (time: number) => number) {
  const { hair, period } = rig;
  const { stiffness, damping, maxOffset } = hair.presets[preset];
  const values = [0];
  let position = 0;
  let velocity = 0;
  // Fixed integration grid follows scene time. Drawing at a different rate, pausing,
  // and seeking all sample the same curve, and each loop restarts at the rest pose.
  for (let i = 1; i <= Math.ceil(period / STEP); i++) {
    const time = i * STEP;
    const goal = drive(time);
    velocity += (stiffness * (goal - position) - damping * velocity) * STEP;
    position += velocity * STEP;
    const remaining = Math.max(0, Math.min(1, (hair.settle[1] - time) / (hair.settle[1] - hair.settle[0])));
    const envelope = remaining * remaining * (3 - 2 * remaining);
    values.push(Math.max(-maxOffset, Math.min(maxOffset, (position - goal) * hair.lever)) * envelope);
  }
  return (time: number) => {
    const frame = time / STEP;
    const i = Math.floor(frame);
    const before = values[i] ?? 0;
    return before + ((values[i + 1] ?? 0) - before) * (frame - i);
  };
}
