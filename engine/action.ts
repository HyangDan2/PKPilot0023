import { ArtworkError, assetPath, loadImages, number, record, requireValid, tuple, validateBends, validateFlow, validateJoints,
  type Artwork, type Flow, type Joint, type LayerDef, type Manifest, type Resolve } from './artwork';

export type Ease = 'smooth' | 'linear' | 'step';
export type Key<T = number> = [number, T, Ease?];
export type EyeCue = 'auto' | 'open' | 'half' | 'closed';
type Point = [number, number];

export type ActionPart = {
  name: string; src: string; rect: [number, number, number, number]; z: number;
  pivot: Point; parent?: string; breath?: number; placeholder?: boolean; note?: string;
  joints?: string[]; flow?: Flow;
};

/** action.json: docs/action-pack.md. A move over the idle loop: docs/standard/next-action.md. */
export type ActionDef = {
  format: 'pkp-action/1';
  id: string;
  characterId: string;
  label: string;
  description?: string;
  duration: number;
  loop?: boolean;
  parts?: ActionPart[];
  pivots?: Record<string, Point>;
  /**
   * Seconds a move takes to blend in over the running idle loop, and back out. Both make this a move.
   * Only motion of the character's own layers blends; its parts, opacity and z follow the tracks exactly.
   */
  enter?: number;
  exit?: number;
  /** Extra bends for this action's own parts. */
  joints?: Record<string, Joint>;
  /** Bones of this action's own parts, for reviewing the motion before there is artwork. */
  skeleton?: Manifest['skeleton'];
  tracks: Record<string, Key<number | EyeCue>[]>;
};

export type Action = { def: ActionDef; layers: LayerDef[]; images: Artwork['images']; keyTimes: number[] };
export type Pose = { a: number; b: number; x: number; y: number; opacity: number; z: number };

const rest = { x: 0, y: 0, rotate: 0, scale: 1, opacity: 1 } as const;
const partMotion = [...Object.keys(rest), 'z'];
const maxParts = 24, maxSide = 2048;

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

/** A one-shot that plays over the idle loop. */
export const isMove = (def: ActionDef) => def.enter !== undefined;

export function validateAction(data: unknown, manifest: Manifest): ActionDef {
  const a = record(data, 'action.json');
  requireValid(a.format === 'pkp-action/1', `unsupported action format ${String(a.format)} (expected pkp-action/1)`);
  requireValid(typeof a.id === 'string' && /^[\w-]+$/.test(a.id), 'action id must use letters, digits, - or _');
  const at = `action ${a.id}`;
  requireValid(a.characterId === manifest.characterId,
    `${at}: characterId ${String(a.characterId)} does not match ${manifest.characterId}`);
  requireValid(typeof a.label === 'string' && a.label.trim(), `${at}: label is required`);
  requireValid(a.description === undefined || typeof a.description === 'string', `${at}: description must be text`);
  requireValid(a.loop === undefined || typeof a.loop === 'boolean', `${at}: loop must be boolean`);
  const duration = number(a.duration, `${at}: duration`, 0.2, 60);

  const base = new Set(manifest.layers.map(layer => layer.name));
  const move = a.enter !== undefined || a.exit !== undefined;
  if (move) {
    const enter = number(a.enter, `${at}: enter`, 0.1, duration), exit = number(a.exit, `${at}: exit`, 0.1, duration);
    requireValid(enter + exit <= duration, `${at}: enter and exit are longer than the action`);
    requireValid(!a.loop, `${at}: a move over the idle loop cannot loop`);
    requireValid(a.pivots === undefined, `${at}: a move cannot change the pivots of the idle loop`);
  }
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
    tuple(part.pivot, 2, `${at}: ${name}.pivot`);
    if (part.breath !== undefined) number(part.breath, `${at}: ${name}.breath`, 0, 1);
    requireValid((part.flow === undefined && part.joints === undefined) || manifest.rig.puppet, `${at}: ${name}: flow and joints need rig.puppet`);
    if (part.flow !== undefined) validateFlow(part.flow, `${at}: ${name}`);
    // Parents come first, so a chain can never loop back on itself.
    requireValid(part.parent === undefined || (part.parent !== 'rig' && part.parent !== 'joint' && names.has(part.parent as string)),
      `${at}: ${name}.parent ${String(part.parent)} must be a layer or a part listed earlier`);
    names.add(name);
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
  requireValid(tracks.length, `${at}: tracks are required`);
  for (const [id, keys] of tracks) {
    const label = `${at}: track ${id}`;
    const [target, property, extra] = id.split('.');
    const rig = target === 'rig', eyes = id === 'rig.eyes', joint = target === 'joint';
    requireValid(extra === undefined && names.has(target), `${label} has no such target`);
    requireValid(joint ? Object.hasOwnProperty.call(joints, property) : rig ? eyes || Object.hasOwnProperty.call(limits, property) : partMotion.includes(property),
      `${label} is not animatable (use ${joint ? Object.keys(joints).join(', ') : rig ? ['eyes', ...Object.keys(limits)].join(', ') : partMotion.join(', ')})`);
    requireValid(Array.isArray(keys) && keys.length, `${label} needs keys`);
    let previous = -1;
    for (const key of keys) {
      requireValid(Array.isArray(key) && (key.length === 2 || key.length === 3), `${label}: a key is [time, value, ease?]`);
      const time = number(key[0], `${label} time`, 0, duration);
      requireValid(time > previous, `${label} times must increase`);
      previous = time;
      if (eyes) requireValid(['auto', 'open', 'half', 'closed'].includes(key[1]), `${label}: unknown eye state ${String(key[1])}`);
      else {
        const limit = joint ? joints[property].limit : rig ? limits[property] : Infinity;
        const [low, high] = property === 'opacity' ? [0, 1] : property === 'scale' ? [0.05, 5] : [-limit, limit];
        number(key[1], `${label} at ${time}s (allowed ${low} to ${high})`, low, high);
      }
      requireValid(key[2] === undefined || ['smooth', 'linear', 'step'].includes(key[2]), `${label}: unknown ease ${String(key[2])}`);
    }
    if (move && !rig && !joint && (property === 'opacity' || property === 'z')) {
      // These switch at once instead of blending, so both ends must look like the idle loop.
      const still = property === 'opacity' ? Number(base.has(target)) : manifest.layers.find(layer => layer.name === target)?.z;
      requireValid(still === undefined || (keys[0][1] === still && keys[keys.length - 1][1] === still),
        `${label} must start and end at ${still}, or idle will jump`);
    }
    // Idle takes over at both ends, so whatever idle also draws must be back in place there.
    if (!move && (rig || joint || (base.has(target) && property !== 'opacity' && property !== 'z'))) {
      const still = eyes ? 'auto' : rig || joint ? 0 : rest[property as keyof typeof rest];
      requireValid(keys[0][1] === still && keys[keys.length - 1][1] === still,
        `${label} must start and end at ${still}, or idle will jump`);
    }
  }
  if (move) {
    for (const part of parts) requireValid(record(a.tracks, 'tracks')[`${part.name}.opacity`], `${at}: ${part.name}.opacity is required, starting and ending at 0`);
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
      motion: { breath: part.breath ?? 0, hair: 0 }, joints: part.joints, flow: part.flow };
  });
  const keyTimes = [...new Set([0, def.duration, ...Object.values(def.tracks).flat().map(key => key[0])])]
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

const smooth = (t: number) => { const x = Math.min(1, Math.max(0, t)); return x * x * (3 - 2 * x); };

/**
 * Evaluates the tracks at one time, with a move laid over them. Everything it returns is a pure
 * function of the times. Before its start and after its end a move changes nothing.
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
    if (!isMove(def)) throw new ArtworkError(`action ${def.id} needs enter and exit to play over the idle loop`);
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
  const value = (id: string, time: number, fallback: number) =>
    tracks[id] ? sample(tracks[id] as Key[], time) : fallback;
  return (time: number, move?: { action: Action; time: number } | null) => {
    const over = move?.action.def, at = over ? Math.min(over.duration, Math.max(0, move!.time)) : 0;
    const weight = over ? smooth(at / over.enter!) * smooth((over.duration - at) / over.exit!) : 0;
    const ownParts = new Set(over?.parts?.map(part => part.name));
    /** `exact` channels switch to the move's value; the others blend with the idle loop. */
    const mixed = (id: string, fallback: number, exact = false) => {
      const base = value(id, time, fallback), keys = over?.tracks[id];
      if (!keys) return base;
      const target = sample(keys as Key[], at);
      return exact ? target : base + (target - base) * weight;
    };
    const poses = new Map<string, Pose>();
    for (const { name, z } of over ? [...layers, ...move!.action.layers] : layers) {
      const own = ownParts.has(name);
      const get = (property: keyof typeof rest) => mixed(`${name}.${property}`, rest[property], own || property === 'opacity');
      const angle = get('rotate') * Math.PI / 180, scale = get('scale');
      const [px, py] = pivotOf.get(name)!;
      // [a -b x; b a y]: turn and scale about the pivot, then move.
      let a = Math.cos(angle) * scale, b = Math.sin(angle) * scale;
      let x = px + get('x') - (a * px - b * py), y = py + get('y') - (b * px + a * py);
      const parent = poses.get(parentOf.get(name) ?? '');
      if (parent) {
        [a, b, x, y] = [parent.a * a - parent.b * b, parent.b * a + parent.a * b,
          parent.a * x - parent.b * y + parent.x, parent.b * x + parent.a * y + parent.y];
      }
      poses.set(name, { a, b, x, y, opacity: get('opacity'), z: mixed(`${name}.z`, z, true) });
    }
    const look = (def?: ActionDef, when = 0) => def?.tracks['rig.eyes'] ? sample(def.tracks['rig.eyes'] as Key<EyeCue>[], when) : 'auto';
    const cued = move && move.time < over!.duration ? look(over, at) : 'auto';
    const eyes = cued === 'auto' ? look(action.def, time) : cued;
    const rig = (name: string) => mixed(`rig.${name}`, 0);
    return { poses, eyes,
      joints: Object.fromEntries(joints.map(name => [name, mixed(`joint.${name}`, 0, extra.has(name)) * Math.PI / 180])),
      headTilt: rig('headTilt') * Math.PI / 180, elbow: rig('elbow') * Math.PI / 180,
      wrist: rig('wrist') * Math.PI / 180, finger: rig('finger') * Math.PI / 180, gazeX: rig('gazeX'), gazeY: rig('gazeY') };
  };
}
