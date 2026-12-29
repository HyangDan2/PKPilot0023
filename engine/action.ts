import { ArtworkError, assetPath, loadImages, number, record, requireValid, tuple, validateBends, validateFlow, validateJoints,
  type Artwork, type Flow, type Joint, type LayerDef, type Morph, type Manifest, type Resolve } from './artwork';

export type Ease = 'smooth' | 'linear' | 'step';
export type Key<T = number> = [number, T, Ease?];
export type EyeCue = 'auto' | 'open' | 'half' | 'closed';
type Point = [number, number];

export type ActionPart = {
  name: string; src: string; rect: [number, number, number, number]; z: number;
  pivot: Point; parent?: string; breath?: number; placeholder?: boolean; note?: string;
  /** What people call this part. */
  label?: string;
  joints?: string[]; flow?: Flow; state?: ActionState;
  /** Another shape for this picture. Its `morph` track goes from 0, as drawn, to 1. */
  morph?: Morph;
  /** Which still picture of T1 or T1R this belongs to, from 1. The cuts share the state's time equally. */
  cut?: number;
  /** The limb this picture shows. During T1 the engine carries the picture along the limb's poses. */
  limb?: string;
  /** Takes the place of this idle layer, or part of T1, for the whole state. Other pictures change half way between two poses. */
  replaces?: string;
};

/**
 * A bone and where it lies at the start of T1 (the idle loop), in each cut, and at the end (T2).
 * The drawn cuts are moved to the pose between them, so the limb travels instead of jumping from cut to cut.
 */
export type Limb = {
  poses: [Point, Point][];
  /** The point of the bone that always lies on its path: 0 is its root, 1 its tip. */
  anchor: number;
  /** How far a picture may take on the length of the pose: 0 keeps its size, 1 follows fully. */
  stretch: number;
  /** An idle layer whose motion the first pose follows, so the limb leaves from where it really is. */
  from?: string;
};

/** T1 leads from the idle loop into T2, the action itself. T1R (T1') leads back: T1 in reverse, unless it has parts of its own. */
export type ActionState = 'T1' | 'T2' | 'T1R';
export const actionStates: ActionState[] = ['T1', 'T2', 'T1R'];

/** action.json: docs/action-pack.md. One with states: docs/standard/next-action.md. */
export type ActionDef = {
  format: 'pkp-action/1';
  id: string;
  characterId: string;
  label: string;
  description?: string;
  /** Heading and place in the studio's list. Lower numbers come first; without one it goes last. */
  group?: string;
  order?: number;
  duration: number;
  loop?: boolean;
  parts?: ActionPart[];
  pivots?: Record<string, Point>;
  /**
   * Makes this a state machine beside the idle loop: T0 (idle) -> T1 -> T2 -> T1R -> T0, in seconds.
   * Each state draws its own parts and the kept layers. T1 and T1R are still pictures; the tracks move T2, from its own start.
   */
  states?: Record<ActionState, number>;
  /**
   * Layers of the idle loop that stay in every state, like the shadow, the body and the dress.
   * Their idle motion comes to rest during T1. Tracks can move them in T2, and parts can hang from them.
   */
  keep?: string[];
  limbs?: Record<string, Limb>;
  /** T1' goes from T2 straight to this cut of T1 and back from there. The later cuts are drawn on the way in only. */
  returnFrom?: number;
  /**
   * When each part and each named idle layer is drawn, as [from, to] in seconds from the start of the action.
   * With this the parts have no state or cut, and the tracks run over the whole action: for motions whose body moves in every state.
   */
  windows?: Record<string, [number, number][]>;
  /** The height that `stretch` tracks keep in place, such as the floor under the feet. */
  floor?: number;
  /** Extra bends for this action's own parts. */
  joints?: Record<string, Joint>;
  /** Bones of this action's own parts, for reviewing the motion before there is artwork. */
  skeleton?: Manifest['skeleton'];
  tracks: Record<string, Key<number | EyeCue>[]>;
};

export type Action = { def: ActionDef; layers: LayerDef[]; images: Artwork['images']; keyTimes: number[] };
export type Pose = { a: number; b: number; x: number; y: number; opacity: number; z: number;
  /** Height about `floor`, before everything else. */
  stretch: number; floor: number; morph: number };

const rest = { x: 0, y: 0, rotate: 0, scale: 1, stretch: 1, morph: 0, opacity: 1 } as const;
const partMotion = [...Object.keys(rest), 'z'], keptMotion = ['x', 'y', 'rotate', 'scale'], windowMotion = [...keptMotion, 'stretch', 'z'];
const maxParts = 96, maxSide = 4096;

/** Largest accepted value per rig channel. Beyond these the existing joints visibly tear. */
export function rigLimits(manifest: Manifest): Record<string, number> {
  const { articulation, gesture, expressive, secondary } = manifest.rig;
  const degrees = (radians: number) => Math.ceil(radians * 1800 / Math.PI) / 10;
  return {
    ...(articulation && gesture ? {
      headTilt: Math.max(...articulation.head.degrees),
      elbow: degrees(gesture.amplitude * Math.max(...articulation.arm.scales)),
      wrist: degrees(Math.abs(articulation.arm.wristCue[0])),
    } : {}),
    ...(secondary ? { finger: degrees(Math.abs(secondary.finger.cue[0])) } : {}),
    ...(expressive ? { gazeX: Math.abs(expressive.gaze[0]), gazeY: Math.abs(expressive.gaze[0]) } : {}),
  };
}

const cutCount = (parts: ActionPart[]) => Math.max(0, ...parts.filter(part => part.state === 'T1').map(part => part.cut ?? 0));
const clamp = (value: number, low = 0, high = 1) => Math.min(high, Math.max(low, value));

/** Where a bone lies at a moment of T1, 0 to 1. Its midpoint, angle and length pass smoothly through every pose. */
function limbAt(limb: Limb, s: number, first: [Point, Point]) {
  const last = limb.poses.length - 1, at = limb.poses.map((_, i) => i / last);
  let turn = 0;
  const values = limb.poses.map((pose, i) => {
    const [p, q] = i ? pose : first, angle = Math.atan2(q[1] - p[1], q[0] - p[0]);
    turn = i ? turn + Math.atan2(Math.sin(angle - turn), Math.cos(angle - turn)) : angle;
    return [p[0] + (q[0] - p[0]) * limb.anchor, p[1] + (q[1] - p[1]) * limb.anchor, turn, Math.hypot(q[0] - p[0], q[1] - p[1])];
  });
  let i = 0;
  while (i < last - 1 && s > at[i + 1]) i++;
  const span = at[i + 1] - at[i], u = clamp((s - at[i]) / span);
  // Cubic through the poses, at rest at both ends of T1.
  const slope = (k: number, v: number) => k === 0 || k === last ? 0 : (values[k + 1][v] - values[k - 1][v]) / (at[k + 1] - at[k - 1]);
  const [x, y, angle, length] = values[i].map((from, v) => {
    const to = values[i + 1][v];
    return from + (to - from) * u * u * (3 - 2 * u) + span * u * (1 - u) * (slope(i, v) * (1 - u) - slope(i + 1, v) * u);
  });
  return { x, y, angle, length };
}

/** The state at a time, and the seconds since it began. Null outside the action, which is T0. */
export function stateAt(def: ActionDef, time: number): { state: ActionState; time: number } | null {
  if (!def.states || time < 0) return null;
  for (const state of actionStates) {
    if (time < def.states[state]) return { state, time };
    time -= def.states[state];
  }
  return null;
}

export function validateAction(data: unknown, manifest: Manifest): ActionDef {
  const a = record(data, 'action.json');
  requireValid(a.format === 'pkp-action/1', `unsupported action format ${String(a.format)} (expected pkp-action/1)`);
  requireValid(typeof a.id === 'string' && /^[\w-]+$/.test(a.id), 'action id must use letters, digits, - or _');
  const at = `action ${a.id}`;
  requireValid(a.characterId === manifest.characterId,
    `${at}: characterId ${String(a.characterId)} does not match ${manifest.characterId}`);
  requireValid(typeof a.label === 'string' && a.label.trim(), `${at}: label is required`);
  requireValid(a.description === undefined || typeof a.description === 'string', `${at}: description must be text`);
  requireValid(a.group === undefined || (typeof a.group === 'string' && a.group.trim()), `${at}: group must be text`);
  if (a.order !== undefined) number(a.order, `${at}: order`, 0, 999);
  requireValid(a.loop === undefined || typeof a.loop === 'boolean', `${at}: loop must be boolean`);
  const duration = number(a.duration, `${at}: duration`, 0.2, 60);

  const base = new Set(manifest.layers.map(layer => layer.name));
  const windows = a.windows === undefined ? undefined : record(a.windows, `${at}: windows`);
  requireValid(!windows || (a.states && a.limbs === undefined && a.returnFrom === undefined), `${at}: windows need states, and no limbs or returnFrom`);
  if (a.floor !== undefined) number(a.floor, `${at}: floor`);
  const states = a.states === undefined ? undefined : record(a.states, `${at}: states`) as Record<ActionState, number>;
  if (states) {
    const total = actionStates.reduce((sum, state) => sum + number(states[state], `${at}: states.${state}`, 0.03, 60), 0);
    requireValid(Object.keys(states).length === 3 && Math.abs(total - duration) < 1e-6, `${at}: duration must be the sum of T1, T2 and T1R`);
    requireValid(!a.loop && a.pivots === undefined, `${at}: an action with states cannot loop or change pivots`);
    for (const state of actionStates) {
      const drawn = Array.isArray(a.parts) ? a.parts.filter(part => part?.state === state) : [];
      requireValid(windows || drawn.length || state === 'T1R', `${at}: ${state} has no parts to draw`);
      const cuts = drawn.map(part => part.cut).filter(cut => cut !== undefined), count = Math.max(0, ...cuts);
      requireValid(state === 'T2' ? !cuts.length : cuts.every(cut => Number.isInteger(cut) && cut > 0 && cut <= 12)
        && Array.from({ length: count }, (_, i) => i + 1).every(cut => cuts.includes(cut)),
      `${at}: ${state} cuts must run from 1 without a gap${state === 'T2' ? ', and T2 has none' : ''}`);
    }
  }
  requireValid(a.keep === undefined || (states && Array.isArray(a.keep) && a.keep.every(name => base.has(name))),
    `${at}: keep must list layers of the idle loop, for an action with states`);
  const kept = new Set((a.keep ?? []) as string[]);
  requireValid(a.joints === undefined || manifest.rig.puppet, `${at}: joints need rig.puppet`);
  const shared = manifest.rig.puppet?.joints ?? {}, own = a.joints === undefined ? {} : validateJoints(a.joints, `${at}: joints`);
  for (const name of Object.keys(own)) requireValid(!Object.hasOwnProperty.call(shared, name), `${at}: joint ${name} already exists`);
  const joints = { ...shared, ...own };
  const names = new Set([...base, 'rig', 'joint']);
  const parts = a.parts ?? [];
  requireValid(Array.isArray(parts) && parts.length <= maxParts, `${at}: parts must be a list of at most ${maxParts}`);
  for (const item of parts) {
    const part = record(item, `${at}: part`);
    const name = part.name;
    requireValid(typeof name === 'string' && /^[\w-]+$/.test(name)
      && !Object.hasOwnProperty.call(Object.prototype, name) && !names.has(name),
    `${at}: part name ${String(name)} is invalid or already used`);
    assetPath(part.src, `${at}: ${name}.src`);
    const [, , w, h] = tuple(part.rect, 4, `${at}: ${name}.rect`);
    requireValid(Number.isInteger(w) && Number.isInteger(h) && w > 0 && h > 0 && w <= maxSide && h <= maxSide,
      `${at}: ${name}.rect size must be whole pixels up to ${maxSide}`);
    number(part.z, `${at}: ${name}.z`);
    requireValid(part.label === undefined || (typeof part.label === 'string' && part.label.length > 0 && part.label.length <= 40), `${at}: ${name}.label must be a short text`);
    tuple(part.pivot, 2, `${at}: ${name}.pivot`);
    if (part.breath !== undefined) number(part.breath, `${at}: ${name}.breath`, 0, 1);
    requireValid((part.flow === undefined && part.joints === undefined) || manifest.rig.puppet, `${at}: ${name}: flow and joints need rig.puppet`);
    if (part.flow !== undefined) validateFlow(part.flow, `${at}: ${name}`);
    if (part.morph !== undefined) {
      const { columns, rows, points } = record(part.morph, `${at}: ${name}.morph`) as unknown as Morph;
      requireValid([columns, rows].every(count => Number.isInteger(count) && count >= 2 && count <= 64)
        && Array.isArray(points) && points.length === columns * rows * 2 && points.every(Number.isFinite),
      `${at}: ${name}.morph needs columns and rows of 2 to 64, and dx, dy for each point`);
    }
    // Parents come first, so a chain can never loop back on itself.
    requireValid(part.parent === undefined || (states ? parts.some(other => other !== part && other.name === part.parent && (windows || other.state === part.state) && names.has(other.name)) || kept.has(part.parent as string) : part.parent !== 'rig' && part.parent !== 'joint' && names.has(part.parent as string)),
      `${at}: ${name}.parent ${String(part.parent)} must be ${states ? 'a kept layer, or a part of the same state' : 'a layer or a part'} listed earlier`);
    requireValid(states || part.cut === undefined, `${at}: ${name}.cut needs states`);
    requireValid(states && !windows ? actionStates.includes(part.state as ActionState) : part.state === undefined && part.cut === undefined, `${at}: ${name}.state must be ${states && !windows ? actionStates.join(', ') : 'left out'}`);
    names.add(name);
  }
  if (windows) {
    for (const [name, list] of Object.entries(windows)) {
      requireValid(kept.has(name) || (names.has(name) && !base.has(name)), `${at}: windows.${name} is not a part or a kept layer`);
      requireValid(Array.isArray(list) && list.length, `${at}: windows.${name} needs [from, to]`);
      let end = 0;
      for (const item of list) {
        const [from, to] = tuple(item, 2, `${at}: windows.${name}`);
        requireValid(from >= end && to > from && to <= duration, `${at}: windows.${name} must be in order and inside the action`);
        end = to;
      }
    }
    for (const part of parts) requireValid(windows[part.name], `${at}: ${part.name} needs windows`);
  }
  const limbs = a.limbs === undefined ? {} : record(a.limbs, `${at}: limbs`);
  requireValid(states || a.limbs === undefined, `${at}: limbs need states`);
  const poseCount = cutCount(parts) + 2;
  for (const [name, item] of Object.entries(limbs)) {
    const limb = record(item, `${at}: limb ${name}`);
    number(limb.anchor, `${at}: limb ${name}.anchor`, 0, 1);
    number(limb.stretch, `${at}: limb ${name}.stretch`, 0, 1);
    requireValid(limb.from === undefined || (base.has(limb.from as string) && !kept.has(limb.from as string)), `${at}: limb ${name}.from must be a hidden idle layer`);
    requireValid(Array.isArray(limb.poses) && limb.poses.length === poseCount, `${at}: limb ${name} needs ${poseCount} poses: idle, each cut, T2`);
    for (const pose of limb.poses) {
      requireValid(Array.isArray(pose) && pose.length === 2, `${at}: limb ${name}: a pose is two points`);
      const [[x0, y0], [x1, y1]] = pose.map(point => tuple(point, 2, `${at}: limb ${name}`));
      requireValid(Math.hypot(x1 - x0, y1 - y0) >= 1, `${at}: limb ${name}: a pose needs a length`);
    }
  }
  requireValid(a.returnFrom === undefined || (states && Number.isInteger(a.returnFrom) && (a.returnFrom as number) >= 1
    && (a.returnFrom as number) <= cutCount(parts) && !parts.some(part => part.state === 'T1R')),
  `${at}: returnFrom must be a cut of T1, for a T1R without parts of its own`);
  for (const part of parts) {
    requireValid(part.limb === undefined || (Object.hasOwnProperty.call(limbs, part.limb) && part.state !== 'T1R'), `${at}: ${part.name}.limb is unknown`);
    requireValid(part.replaces === undefined || (states && part.cut === undefined && (part.state === 'T1' ? base.has(part.replaces) && !kept.has(part.replaces)
      : parts.some(other => other.name === part.replaces && other.state === 'T1' && other.cut === undefined))),
    `${at}: ${part.name}.replaces must be a hidden idle layer (in T1) or a part that lasts all of T1 (in T2), and it has no cut`);
  }
  validateBends(parts, joints);
  for (const [name, point] of Object.entries(a.pivots === undefined ? {} : record(a.pivots, `${at}: pivots`))) {
    requireValid(base.has(name), `${at}: pivots.${name} is not a character layer`);
    tuple(point, 2, `${at}: pivots.${name}`);
  }

  if (a.skeleton !== undefined) {
    const skeleton = record(a.skeleton, `${at}: skeleton`), points = record(skeleton.joints, `${at}: skeleton.joints`);
    for (const [name, point] of Object.entries(points)) tuple(point, 2, `${at}: skeleton joint ${name}`);
    requireValid(Array.isArray(skeleton.bones), `${at}: skeleton.bones must be a list`);
    for (const item of skeleton.bones) {
      const bone = record(item, `${at}: skeleton bone`);
      requireValid(parts.some(part => part.name === bone.layer) && Array.isArray(bone.path) && bone.path.length
        && bone.path.every(name => Object.hasOwnProperty.call(points, name)), `${at}: a skeleton bone needs one of its parts and known joints`);
    }
  }

  const limits = rigLimits(manifest);
  const tracks = Object.entries(record(a.tracks, `${at}: tracks`));
  const moving = new Set(parts.filter(part => windows || part.state === 'T2').map(part => part.name));
  requireValid(states || tracks.length, `${at}: tracks are required`);
  for (const [id, keys] of tracks) {
    const label = `${at}: track ${id}`;
    const [target, property, extra] = id.split('.');
    const rig = target === 'rig', eyes = id === 'rig.eyes', joint = target === 'joint';
    requireValid(extra === undefined && names.has(target), `${label} has no such target`);
    requireValid(!states || (joint ? Object.hasOwnProperty.call(own, property) : moving.has(target) || (kept.has(target) && (windows ? windowMotion : keptMotion).includes(property))),
      `${label}: only the parts and joints of T2 can move, and kept layers by ${(windows ? windowMotion : keptMotion).join(', ')}`);
    requireValid(property !== 'morph' || parts.some(part => part.name === target && part.morph), `${label} needs a part with a morph`);
    requireValid(property !== 'stretch' || a.floor !== undefined, `${label} needs floor`);
    requireValid(joint ? Object.hasOwnProperty.call(joints, property) : rig ? eyes || Object.hasOwnProperty.call(limits, property) : partMotion.includes(property),
      `${label} is not animatable (use ${joint ? Object.keys(joints).join(', ') : rig ? ['eyes', ...Object.keys(limits)].join(', ') : partMotion.join(', ')})`);
    requireValid(Array.isArray(keys) && keys.length, `${label} needs keys`);
    let previous = -1;
    for (const key of keys) {
      requireValid(Array.isArray(key) && (key.length === 2 || key.length === 3), `${label}: a key is [time, value, ease?]`);
      const time = number(key[0], `${label} time`, 0, states && !windows ? states.T2 : duration);
      requireValid(time > previous, `${label} times must increase`);
      previous = time;
      if (eyes) requireValid(['auto', 'open', 'half', 'closed'].includes(key[1]), `${label}: unknown eye state ${String(key[1])}`);
      else {
        const limit = joint ? joints[property].limit : rig ? limits[property] : Infinity;
        const [low, high] = property === 'opacity' ? [0, 1] : property === 'scale' || property === 'stretch' ? [0.05, 5] : [-limit, limit];
        number(key[1], `${label} at ${time}s (allowed ${low} to ${high})`, low, high);
      }
      requireValid(key[2] === undefined || ['smooth', 'linear', 'step'].includes(key[2]), `${label}: unknown ease ${String(key[2])}`);
    }
    // Idle takes over at both ends, so whatever idle also draws must be back in place there.
    if (states ? kept.has(target) : (rig || joint || (base.has(target) && property !== 'opacity' && property !== 'z'))) {
      const still = eyes ? 'auto' : rig || joint ? 0 : property === 'z' ? manifest.layers.find(layer => layer.name === target)!.z : rest[property as keyof typeof rest];
      requireValid(keys[0][1] === still && keys[keys.length - 1][1] === still,
        `${label} must start and end at ${still}, or idle will jump`);
    }
  }
  return data as ActionDef;
}

export async function loadAction(path: string, resolve: Resolve, manifest: Manifest): Promise<Action> {
  assetPath(path, 'action path');
  let data: unknown;
  try {
    const response = await fetch(resolve(path));
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    data = await response.json();
  } catch (error) {
    if (error instanceof ArtworkError) throw error;
    throw new ArtworkError(`cannot read ${path} (${String(error)})`);
  }
  const def = validateAction(data, manifest);
  const folder = path.slice(0, path.lastIndexOf('/') + 1);
  const required = new Map<string, readonly [number, number]>();
  const layers = (def.parts ?? []).map((part): LayerDef => {
    const src = folder + part.src;
    const size = [part.rect[2], part.rect[3]] as const;
    const known = required.get(src);
    requireValid(!known || (known[0] === size[0] && known[1] === size[1]), `conflicting dimensions for ${src}`);
    required.set(src, size);
    return { name: part.name, src, rect: part.rect, z: part.z, sway: 0, phase: 0, faceAnchor: false,
      motion: { breath: part.breath ?? 0, hair: 0 }, joints: part.joints, flow: part.flow, morph: part.morph };
  });
  const { T1 = 0, T2 = 0 } = def.states ?? {};
  const keyTimes = [...new Set([0, T1, T1 + T2, def.duration, ...Object.values(def.tracks).flat().map(key => (def.windows ? 0 : T1) + key[0])])]
    .sort((x, y) => x - y);
  return { def, layers, images: await loadImages(required, resolve), keyTimes };
}

export function sample<T extends number | string>(keys: Key<T>[], time: number): T {
  let index = 0;
  while (index + 1 < keys.length && keys[index + 1][0] <= time) index++;
  const from = keys[index], to = keys[index + 1];
  if (!to || time <= from[0] || typeof from[1] === 'string' || to[2] === 'step') return from[1];
  const t = (time - from[0]) / (to[0] - from[0]);
  const start = from[1] as number;
  return start + ((to[1] as number) - start) * (to[2] === 'linear' ? t : t * t * (3 - 2 * t)) as T;
}

/**
 * Evaluates the tracks at one time. Everything it returns is a pure function of the times.
 * While `over` is in one of its states, only that state's parts and the kept layers are visible.
 */
export function makePoser(action: Action, manifest: Manifest, moves: Action[] = []) {
  const { tracks, pivots } = action.def;
  const layers = [...manifest.layers, ...action.layers];
  const pivotOf = new Map<string, Point>(layers.map(({ name, pivot, rect: [x, y, w, h] }) =>
    [name, pivots?.[name] ?? pivot ?? [x + w / 2, y + h / 2]]));
  const parentOf = new Map<string, string>();
  for (const { name, parent } of manifest.layers) if (parent) parentOf.set(name, parent);
  const baseJoints = Object.keys(manifest.rig.puppet?.joints ?? {});
  const taken = new Set(layers.map(layer => layer.name)), extra = new Set(Object.keys(action.def.joints ?? {}));
  for (const { def } of moves) {
    if (!def.states) throw new ArtworkError(`action ${def.id} needs states to play beside the idle loop`);
    for (const { name } of def.parts ?? []) {
      if (taken.has(name)) throw new ArtworkError(`action ${def.id}: part ${name} is already used`);
      taken.add(name);
    }
    for (const name of Object.keys(def.joints ?? {})) {
      if (extra.has(name)) throw new ArtworkError(`action ${def.id}: joint ${name} is already used`);
      extra.add(name);
    }
  }
  const joints = [...baseJoints, ...extra];
  for (const part of [action, ...moves].flatMap(({ def }) => def.parts ?? [])) {
    pivotOf.set(part.name, part.pivot);
    if (part.parent) parentOf.set(part.name, part.parent);
  }
  const loopValue = (id: string, time: number, fallback: number) =>
    tracks[id] ? sample(tracks[id] as Key[], time) : fallback;
  return (time: number, over?: { action: Action; time: number } | null) => {
    const def = over?.action.def, now = def ? stateAt(def, over!.time) : null;
    const back = now?.state === 'T1R' && !def!.parts!.some(part => part.state === 'T1R');
    const drawn = back ? 'T1' : now?.state;
    const cuts = now ? Math.max(0, ...def!.parts!.filter(part => part.state === drawn).map(part => part.cut ?? 0)) : 0;
    const step = now && cuts ? Math.min(cuts - 1, Math.floor(now.time / def!.states![now.state] * cuts + 1e-6)) : 0;
    const cut = back ? cuts - step : step + 1;
    // How far through T1, also on the way back. Null in T2, and in a T1R with pictures of its own.
    const s = drawn !== 'T1' || def!.windows ? null : clamp(back ? 1 - now!.time / def!.states!.T1R : now!.time / def!.states!.T1);
    const all = def ? cutCount(def.parts!) : 0, count = back ? def!.returnFrom ?? all : all;
    // Cut c is itself at c / (count + 1), and is drawn half way from the pose before to the pose after. The ends belong to idle and T2.
    const edge = (c: number) => def?.limbs ? (c - 0.5) / (count + 1) : (c - 1) / Math.max(1, count);
    const replaced = new Set(def?.parts?.map(part => part.replaces));
    const open = (name: string) => def!.windows![name].some(([from, to]) => over!.time >= from && over!.time < to);
    const shownNow = (part: ActionPart): boolean => {
      if (def!.windows) return Boolean(now) && open(part.name);
      if (s === null) return part.state === drawn && (part.cut === undefined || part.cut === cut);
      if (part.state === 'T2') return s >= (part.replaces ? 1 : edge(count + 1));
      if (part.state !== 'T1') return false;
      const c = part.cut;
      if (c !== undefined && c > count) return false;
      return s >= (part.replaces ? 0 : edge(c ?? 1)) && s < (replaced.has(part.name) ? 1 : edge((c ?? count) + 1));
    };
    const visible = new Map(def?.parts?.map(part => [part.name, shownNow(part)]));
    const partOf = new Map(def?.parts?.map(part => [part.name, part]));
    const own0 = new Map<string, Pick<Pose, 'a' | 'b' | 'x' | 'y'>>();
    const local = def?.windows ? Math.min(def.duration, over!.time) : def ? Math.min(def.states!.T2, Math.max(0, over!.time - def.states!.T1)) : 0;
    const own = (id: string, fallback: number) => def?.tracks[id] ? sample(def.tracks[id] as Key[], local) : fallback;
    // The loop's motion fades out over T1, so T2 starts from rest, where the loop also starts again.
    const gone = def ? Math.min(1, Math.max(0, over!.time / def.states!.T1)) : 0, idle = 1 - gone * gone * (3 - 2 * gone);
    const value = (id: string, at: number, fallback: number) => fallback + (loopValue(id, at, fallback) - fallback) * idle;
    const poses = new Map<string, Pose>();
    for (const { name, z, backdrop } of over ? [...layers, ...over.action.layers] : layers) {
      const part = visible.has(name), read = part ? own
        : (id: string, fallback: number) => value(id, time, fallback) + (now ? own(id, fallback) - fallback : 0);
      const shown = part ? visible.get(name)! : !now || backdrop || (def!.keep?.includes(name) && (!def!.windows?.[name] || open(name)))
        || (s !== null && !replaced.has(name) && s < edge(1));
      const get = (property: keyof typeof rest) => read(`${name}.${property}`, rest[property]);
      const angle = get('rotate') * Math.PI / 180, scale = get('scale');
      const [px, py] = pivotOf.get(name)!;
      // [a -b x; b a y]: turn and scale about the pivot, then move.
      let a = Math.cos(angle) * scale, b = Math.sin(angle) * scale;
      let x = px + get('x') - (a * px - b * py), y = py + get('y') - (b * px + a * py);
      const drawnPart = partOf.get(name), path = s !== null && drawnPart?.limb ? def!.limbs![drawnPart.limb] : undefined;
      const limb = path && { ...path, poses: [...path.poses.slice(0, count + 1), path.poses[all + 1]] };
      if (limb) {
        const start = own0.get(limb.from ?? '');
        const first = limb.poses[0].map(([u, v]) => start ? [start.a * u - start.b * v + start.x, start.b * u + start.a * v + start.y] : [u, v]) as [Point, Point];
        const to = limbAt(limb, s!, first);
        const [p, q] = path!.poses[drawnPart!.state === 'T2' ? all + 1 : drawnPart!.cut ?? 0];
        const turned = to.angle - Math.atan2(q[1] - p[1], q[0] - p[0]);
        const size = (to.length / Math.hypot(q[0] - p[0], q[1] - p[1])) ** limb.stretch;
        a = Math.cos(turned) * size;
        b = Math.sin(turned) * size;
        const ax = p[0] + (q[0] - p[0]) * limb.anchor, ay = p[1] + (q[1] - p[1]) * limb.anchor;
        x = to.x - (a * ax - b * ay);
        y = to.y - (b * ax + a * ay);
      }
      own0.set(name, { a, b, x, y });
      const parent = poses.get(parentOf.get(name) ?? '');
      if (parent) {
        [a, b, x, y] = [parent.a * a - parent.b * b, parent.b * a + parent.a * b,
          parent.a * x - parent.b * y + parent.x, parent.b * x + parent.a * y + parent.y];
      }
      poses.set(name, { a, b, x, y, opacity: shown ? get('opacity') : 0, z: read(`${name}.z`, z), stretch: get('stretch'), floor: def?.floor ?? 0, morph: get('morph') });
    }
    const eyes = tracks['rig.eyes'] ? sample(tracks['rig.eyes'] as Key<EyeCue>[], time) : 'auto';
    const rig = (name: string) => value(`rig.${name}`, time, 0);
    return { poses, eyes,
      joints: Object.fromEntries(joints.map(name => [name, (def?.joints?.[name] ? own : (id: string, fallback: number) => value(id, time, fallback))(`joint.${name}`, 0) * Math.PI / 180])),
      headTilt: rig('headTilt') * Math.PI / 180, elbow: rig('elbow') * Math.PI / 180,
      wrist: rig('wrist') * Math.PI / 180, finger: rig('finger') * Math.PI / 180, gazeX: rig('gazeX'), gazeY: rig('gazeY') };
  };
}
