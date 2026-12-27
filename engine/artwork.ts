type Pair = [number, number];
export type Rect = [number, number, number, number];
type Pulse = [number, number, number, number, number];

/** A second shape of a picture: how far each point of a grid over its rect moves, as [dx, dy] row by row. */
export type Morph = { columns: number; rows: number; points: number[] };

export type LayerDef = {
  name: string;
  src: string;
  rect: Rect;
  z: number;
  sway: number;
  phase: number;
  faceAnchor: boolean;
  motion: { breath: number; hair: number };
  states?: Record<string, string>;
  /** Turning point for motion tracks, and the layer it is attached to. */
  pivot?: Pair;
  parent?: string;
  /** Bends of rig.puppet.joints that shape this layer, the outermost first. */
  joints?: string[];
  flow?: Flow;
  morph?: Morph;
  /** Backgrounds only: drawn in front of a placed character, like a table. */
  front?: boolean;
  /** Set by the library when the character stands in a background's stage. */
  place?: { x: number; y: number; scale: number };
  /** Set by the library on a background's layers. */
  backdrop?: boolean;
  method?: string;
  note?: string;
};

/** Cloth or hair: still at y[0], loosest at y[1]. */
export type Flow = {
  y: Pair;
  amplitude: number;
  period: number;
  phase: number;
  /** Wave phase per pixel across and down the layer. */
  ripple: Pair;
  /** Pixels the free end trails per degree the layer has just turned, over `delay` seconds. */
  lag: number;
  delay: number;
};

/** A soft bend: everything past `pivot` in the direction of `toward` turns with it. */
export type Joint = { pivot: Pair; toward: Pair; soft: number; limit: number };

export type BlinkRig = {
  start: number;
  durations: [number, number, number];
  doubleChance: number;
  doubleInterval: Pair;
  interval: Pair;
  longChance: number;
  longDelay: number;
};

export type Articulation = {
  head: {
    pivot: string;
    layers: string[];
    bridgeLayer: string;
    bridgeX: Rect;
    bridgeY: Pair;
    degrees: number[];
    preferred: number;
    left: Pulse;
    right: Pulse;
    neckBlend: Pair;
    neckAttachments: Rect[];
  };
  arm: {
    elbow: Pair;
    wrist: Pair;
    reachX: Pair;
    reachY: Pair;
    wristY: Pair;
    scales: number[];
    preferred: number;
    lift: Pulse;
    lower: Pulse;
    wristCue: Pulse;
    backgroundRepair?: { layer: string; src: string; roi: Rect; sha256: string; rgbaSha256: string };
  };
};

export type SecondaryRig = {
  period: number;
  finger: { layer: string; pivot: Pair; reachX: Pair; ribbonY: Rect; meshBox: Rect; cue: Pulse };
  hair: {
    preferred: string;
    presets: Record<string, { stiffness: number; damping: number; maxOffset: number }>;
    lever: number;
    settle: Pair;
    layers: Record<string, { tip: Pair; weight: number }>;
    protected: Rect[];
  };
};

export type Manifest = {
  schemaVersion: 1;
  characterId: string;
  capabilities: string[];
  stage: { w: number; h: number };
  layers: LayerDef[];
  eyeStates: Record<string, string>;
  crownY: number;
  pivots: Record<string, Pair>;
  reference: string;
  /** Looping action.json that plays as this motion, beside the manifest. */
  motion?: string;
  /** Joint positions on the approved art, drawn as lines over it. Each bone moves with its layer. */
  skeleton?: { joints: Record<string, Pair>; bones: { layer: string; path: string[] }[] };
  /** action.json paths inside this package. */
  actions?: string[];
  /** Opt-in timing for the looping combined idle. Rig geometry stays as approved. */
  naturalProfile?: {
    period: number;
    head: { left: Pulse; right: Pulse };
    arm: { lift: Pulse; lower: Pulse; wristCue: Pulse };
    finger: { cue: Pulse };
    hairSettle: Pair;
  };
  idleProfile?: {
    strength: number;
    breath: { chestWidth: number; chestLift: number; headLift: number };
    hairSpan: number;
    hairWeights: Record<string, number>;
  };
  rig: {
    articulation?: Articulation;
    secondary?: SecondaryRig;
    puppet?: { joints: Record<string, Joint> };
    breath: { originY: number; span: number; anchor: Pair; centerX: number;
      chestWidth: number; chestLift: number; headLift: number; period: number;
      faceBlend?: Pair };
    hair: { span: number; amplitude: number; phasePerPixel: number };
    blink: BlinkRig;
    gesture?: { layer: string; pieces: [string, string]; pivot: Pair; reachX: Pair;
      reachTop: Pair; reachBottom: Pair; amplitude: number; period: number };
    expressive?: { gazeLayer: string; fringeLayer: string; iris: [Rect, Rect];
      fringeY: Pair; gaze: Pulse; arm: Pulse; fringe: Pulse };
  };
  inspector: { w: number; h: number; scale: number; center: Pair; slots: Record<string, Pair> };
};

type RecordValue = Record<string, unknown>;

export class ArtworkError extends Error {
  constructor(detail: string) {
    super(`Artwork package: ${detail}`);
  }
}

export function requireValid(condition: unknown, detail: string): asserts condition {
  if (!condition) throw new ArtworkError(detail);
}

export function record(value: unknown, label: string): RecordValue {
  requireValid(value && typeof value === 'object' && !Array.isArray(value), `${label} must be an object`);
  return value as RecordValue;
}

export function number(value: unknown, label: string, min = -Infinity, max = Infinity): number {
  requireValid(typeof value === 'number' && Number.isFinite(value) && value >= min && value <= max,
    `${label} must be a finite number in range`);
  return value;
}

export function tuple(value: unknown, length: number, label: string): number[] {
  requireValid(Array.isArray(value) && value.length === length, `${label} must contain ${length} numbers`);
  return value.map((item, i) => number(item, `${label}[${i}]`));
}

function range(value: unknown, label: string): void {
  const [start, end] = tuple(value, 2, label);
  requireValid(start < end, `${label} must increase`);
}

function fields(value: RecordValue, names: string[], label: string, min?: number): void {
  for (const name of names) number(value[name], `${label}.${name}`, min);
}

export function assetPath(value: unknown, label: string): asserts value is string {
  requireValid(typeof value === 'string' && /^(?:[\w.-]+\/)*[\w.-]+$/.test(value)
    && !value.split('/').some(part => part === '.' || part === '..'), `${label} must be a relative asset path`);
}

/** The rig with the natural profile's timeline applied. */
export function naturalRig(manifest: Manifest): Manifest['rig'] {
  const profile = manifest.naturalProfile;
  const { articulation, secondary } = manifest.rig;
  requireValid(profile && articulation && secondary, 'naturalProfile needs articulation and secondary motion');
  return { ...manifest.rig,
    articulation: {
      head: { ...articulation.head, ...profile.head },
      arm: { ...articulation.arm, ...profile.arm },
    },
    secondary: { ...secondary, period: profile.period,
      finger: { ...secondary.finger, ...profile.finger },
      hair: { ...secondary.hair, settle: profile.hairSettle } },
  };
}

/** Shared by characters and backgrounds. Returns the layer names. */
export function validateLayers(value: unknown, w: number, h: number): Set<string> {
  requireValid(Array.isArray(value) && value.length, 'layers are required');
  const names = new Set<string>();
  for (const item of value) {
    const layer = record(item, 'layer');
    const name = layer.name;
    requireValid(typeof name === 'string' && /^[\w-]+$/.test(name) && !Object.hasOwnProperty.call(Object.prototype, name) && !names.has(name), 'layer names must be unique');
    assetPath(layer.src, `${name}.src`);
    for (const key of ['method', 'note']) {
      requireValid(layer[key] === undefined || typeof layer[key] === 'string', `${name}.${key} must be text`);
    }
    const [x, y, width, height] = tuple(layer.rect, 4, `${name}.rect`);
    requireValid([x, y, width, height].every(Number.isInteger)
      && x >= 0 && y >= 0 && width > 0 && height > 0 && x + width <= w && y + height <= h,
    `${name}.rect outside stage or invalid dimensions`);
    fields(layer, ['z', 'sway', 'phase'], name);
    requireValid(typeof layer.faceAnchor === 'boolean', `${name}.faceAnchor must be boolean`);
    fields(record(layer.motion, `${name}.motion`), ['breath', 'hair'], `${name}.motion`, 0);
    if (layer.pivot !== undefined) tuple(layer.pivot, 2, `${name}.pivot`);
    // Parents come first, so a chain can never loop back on itself.
    requireValid(layer.parent === undefined || names.has(layer.parent as string),
      `${name}.parent must be a layer listed earlier`);
    if (layer.flow !== undefined) validateFlow(layer.flow, name);
    names.add(name);
  }
  return names;
}

export function validateFlow(value: unknown, name: string): void {
  const flow = record(value, `${name}.flow`);
  range(flow.y, `${name}.flow.y`);
  tuple(flow.ripple, 2, `${name}.flow.ripple`);
  number(flow.amplitude, `${name}.flow.amplitude`, 0, 60);
  number(flow.period, `${name}.flow.period`, 0.2, 60);
  number(flow.phase, `${name}.flow.phase`);
  number(flow.lag, `${name}.flow.lag`, 0, 60);
  number(flow.delay, `${name}.flow.delay`, 0, 2);
}

export function validateJoints(value: unknown, label: string): Record<string, Joint> {
  const joints = record(value, label);
  for (const [name, item] of Object.entries(joints)) {
    requireValid(/^\w+$/.test(name), `joint name ${name} is invalid`);
    const joint = record(item, `joint ${name}`);
    tuple(joint.pivot, 2, `joint ${name}.pivot`);
    const [x, y] = tuple(joint.toward, 2, `joint ${name}.toward`);
    requireValid(Math.hypot(x, y) > 0, `joint ${name}.toward needs a direction`);
    number(joint.soft, `joint ${name}.soft`, 1);
    number(joint.limit, `joint ${name}.limit`, 0, 90);
  }
  return joints as Record<string, Joint>;
}

/** Each layer or part bends at two known joints at most. */
export function validateBends(items: unknown[], joints: Record<string, Joint>): void {
  for (const item of items) {
    const { name, joints: used } = item as { name: string; joints?: unknown };
    requireValid(used === undefined || (Array.isArray(used) && used.length <= 2
      && used.every(joint => Object.hasOwnProperty.call(joints, joint))), `${name}.joints must name at most two joints`);
  }
}

export function validateManifest(data: unknown): Manifest {
  const m = record(data, 'manifest');
  requireValid(m.schemaVersion === 1, `unsupported schemaVersion ${String(m.schemaVersion)}`);
  requireValid(typeof m.characterId === 'string' && Boolean(m.characterId.trim()), 'characterId is required');
  const stage = record(m.stage, 'stage');
  const w = number(stage.w, 'stage.w', 1), h = number(stage.h, 'stage.h', 1);
  requireValid(Number.isInteger(w) && Number.isInteger(h), 'stage dimensions must be integers');
  number(m.crownY, 'crownY', 0, h);
  for (const [name, point] of Object.entries(record(m.pivots, 'pivots'))) {
    const [x, y] = tuple(point, 2, `pivot ${name}`);
    requireValid(x >= 0 && y >= 0 && x <= w && y <= h, `pivot ${name} outside stage`);
  }
  assetPath(m.reference, 'reference');
  if (m.motion !== undefined) assetPath(m.motion, 'motion');
  if (m.actions !== undefined) {
    requireValid(Array.isArray(m.actions) && m.actions.length <= 16, 'actions must be a list of at most 16 paths');
    m.actions.forEach((path, i) => assetPath(path, `actions[${i}]`));
  }
  const names = validateLayers(m.layers, w, h);
  const eyeStates = record(m.eyeStates, 'eyeStates');
  for (const state of ['open', 'half', 'closed']) assetPath(eyeStates[state], `eyeStates.${state}`);
  let blinkLayer: string | undefined;
  for (const layer of m.layers as RecordValue[]) {
    if (layer.states === undefined) continue;
    const name = layer.name as string;
    const states = record(layer.states, `${name}.states`);
    requireValid(states.open === layer.src, `${name}.states.open must match src`);
    for (const [key, path] of Object.entries(states)) assetPath(path, `${name}.states.${key}`);
    if (['open', 'half', 'closed'].every(key => states[key] === eyeStates[key])) blinkLayer = name;
  }
  requireValid(blinkLayer, 'eyeStates must match a layer');
  if (m.skeleton !== undefined) {
    const skeleton = record(m.skeleton, 'skeleton');
    const joints = record(skeleton.joints, 'skeleton.joints');
    for (const [name, point] of Object.entries(joints)) tuple(point, 2, `skeleton joint ${name}`);
    requireValid(Array.isArray(skeleton.bones) && skeleton.bones.length <= 64, 'skeleton.bones must be a list');
    for (const item of skeleton.bones) {
      const bone = record(item, 'skeleton bone');
      requireValid(names.has(bone.layer as string), `skeleton bone layer ${String(bone.layer)} is missing`);
      requireValid(Array.isArray(bone.path) && bone.path.length > 1
        && bone.path.every(name => Object.hasOwnProperty.call(joints, name)), 'skeleton bone path names an unknown joint');
    }
  }
  const rig = record(m.rig, 'rig');
  const breath = record(rig.breath, 'rig.breath');
  fields(breath, ['originY', 'centerX', 'chestWidth', 'chestLift', 'headLift'], 'rig.breath');
  fields(breath, ['span', 'period'], 'rig.breath', Number.MIN_VALUE);
  range(breath.anchor, 'rig.breath.anchor');
  if (breath.faceBlend !== undefined) range(breath.faceBlend, 'rig.breath.faceBlend');
  const hair = record(rig.hair, 'rig.hair');
  fields(hair, ['amplitude', 'phasePerPixel'], 'rig.hair');
  number(hair.span, 'rig.hair.span', Number.MIN_VALUE);
  const blink = record(rig.blink, 'rig.blink');
  fields(blink, ['start', 'longDelay'], 'rig.blink', 0);
  for (const key of ['doubleChance', 'longChance']) number(blink[key], `rig.blink.${key}`, 0, 1);
  for (const [key, length] of [['durations', 3], ['interval', 2], ['doubleInterval', 2]] as const) {
    requireValid(tuple(blink[key], length, `rig.blink.${key}`).every(n => n > 0), `rig.blink.${key} must be positive`);
  }
  const supported = ['breath', 'blink', 'hair'];
  if (rig.puppet !== undefined) {
    supported.push('puppet');
    validateBends(m.layers as unknown[], validateJoints(record(rig.puppet, 'rig.puppet').joints, 'rig.puppet.joints'));
  } else {
    requireValid(!(m.layers as RecordValue[]).some(layer => layer.joints || layer.flow || layer.parent),
      'joints, flow and parent need rig.puppet');
  }
  if (rig.gesture !== undefined) {
    supported.push('gesture');
    const g = record(rig.gesture, 'rig.gesture');
    requireValid(typeof g.layer === 'string' && names.has(g.layer), 'rig.gesture.layer is missing');
    requireValid(Array.isArray(g.pieces) && g.pieces.length === 2, 'rig.gesture needs two pieces');
    g.pieces.forEach((path, i) => assetPath(path, `rig.gesture.pieces[${i}]`));
    tuple(g.pivot, 2, 'rig.gesture.pivot');
    for (const key of ['reachX', 'reachTop', 'reachBottom']) range(g[key], `rig.gesture.${key}`);
    number(g.period, 'rig.gesture.period', Number.MIN_VALUE);
    number(g.amplitude, 'rig.gesture.amplitude');
  }
  if (rig.expressive !== undefined) {
    supported.push('expressive');
    const e = record(rig.expressive, 'rig.expressive');
    requireValid(rig.gesture && e.gazeLayer === blinkLayer
      && typeof e.fringeLayer === 'string' && names.has(e.fringeLayer), 'rig.expressive layer references are invalid');
    requireValid(Array.isArray(e.iris) && e.iris.length === 2, 'rig.expressive needs two iris regions');
    for (const item of e.iris) {
      const [x, y, rx, ry] = tuple(item, 4, 'iris region');
      requireValid(rx > 0 && ry > 0 && x >= 0 && y >= 0 && x <= w && y <= h, 'iris region is invalid');
    }
    for (const key of ['gaze', 'arm', 'fringe']) {
      const [, start, rise, hold, fall] = tuple(e[key], 5, `rig.expressive.${key}`);
      requireValid(start >= 0 && rise > 0 && hold >= 0 && fall > 0, `rig.expressive.${key} timing is invalid`);
    }
    range(e.fringeY, 'rig.expressive.fringeY');
  }
  if (m.idleProfile !== undefined) {
    const profile = record(m.idleProfile, 'idleProfile');
    number(profile.strength, 'idleProfile.strength', 0, 1);
    fields(record(profile.breath, 'idleProfile.breath'),
      ['chestWidth', 'chestLift', 'headLift'], 'idleProfile.breath', 0);
    number(profile.hairSpan, 'idleProfile.hairSpan', Number.MIN_VALUE);
    for (const [name, weight] of Object.entries(record(profile.hairWeights, 'idleProfile.hairWeights'))) {
      requireValid(names.has(name), `idleProfile layer ${name} is missing`);
      number(weight, `idleProfile.hairWeights.${name}`, 0, 1);
    }
  }
  if (rig.articulation !== undefined) {
    supported.push('headTrial', 'armTrial');
    const articulation = record(rig.articulation, 'rig.articulation');
    const head = record(articulation.head, 'articulation.head');
    const arm = record(articulation.arm, 'articulation.arm');
    requireValid(typeof head.pivot === 'string'
      && Object.prototype.hasOwnProperty.call(m.pivots, head.pivot), 'head pivot is missing');
    requireValid(Array.isArray(head.layers) && head.layers.length
      && head.layers.every(name => typeof name === 'string' && names.has(name)), 'head layer references are invalid');
    requireValid(typeof head.bridgeLayer === 'string' && names.has(head.bridgeLayer)
      && !head.layers.includes(head.bridgeLayer), 'head bridge layer is invalid');
    const bridge = tuple(head.bridgeX, 4, 'head.bridgeX');
    requireValid(bridge.every((v, i) => !i || v > bridge[i - 1]), 'head.bridgeX must increase');
    range(head.bridgeY, 'head.bridgeY');
    range(head.neckBlend, 'head.neckBlend');
    requireValid(Array.isArray(head.neckAttachments), 'head.neckAttachments must be an array');
    for (const item of head.neckAttachments) {
      const [x, y, rx, ry] = tuple(item, 4, 'neck attachment');
      requireValid(rx > 0 && ry > 0 && x >= 0 && y >= 0 && x <= w && y <= h, 'neck attachment is invalid');
    }
    requireValid(rig.gesture, 'arm articulation needs a gesture layer');
    for (const key of ['elbow', 'wrist']) tuple(arm[key], 2, `arm.${key}`);
    for (const key of ['reachX', 'reachY', 'wristY']) range(arm[key], `arm.${key}`);
    if (arm.backgroundRepair !== undefined) {
      const repair = record(arm.backgroundRepair, 'arm.backgroundRepair');
      const repairLayer = (m.layers as unknown[]).map(item => record(item, 'layer')).find(item => item.name === repair.layer);
      requireValid(repairLayer, 'arm background repair layer is missing');
      const repairMotion = record(repairLayer.motion, 'repair layer motion');
      requireValid(repairMotion.breath === 0 && repairMotion.hair === 0, 'arm background repair requires a static layer');
      assetPath(repair.src, 'arm.backgroundRepair.src');
      const [x0, y0, x1, y1] = tuple(repair.roi, 4, 'arm.backgroundRepair.roi');
      requireValid(x0 >= 0 && x1 <= w && x0 < x1 && y0 >= 0 && y1 <= h && y0 < y1, 'arm repair ROI is invalid');
      for (const key of ['sha256', 'rgbaSha256']) {
        const hash = repair[key];
        requireValid(typeof hash === 'string' && /^[a-f0-9]{64}$/.test(hash), `arm repair ${key} is invalid`);
      }
    }
    for (const [config, key, max] of [[head, 'degrees', 12], [arm, 'scales', 3]] as const) {
      const values = config[key];
      requireValid(Array.isArray(values) && values.length && values.includes(config.preferred),
        `${key} candidates or preferred range is invalid`);
      values.forEach(v => number(v, key, Number.MIN_VALUE, max));
    }
    for (const [config, keys] of [[head, ['left', 'right']], [arm, ['lift', 'lower', 'wristCue']]] as const) {
      for (const key of keys) {
        const [, start, rise, hold, fall] = tuple(config[key], 5, key);
        requireValid(start >= 0 && rise > 0 && hold >= 0 && fall > 0, `${key} timing is invalid`);
      }
    }
  }
  if (rig.secondary !== undefined) {
    supported.push('fingerTrial', 'hairFollow');
    requireValid(rig.articulation, 'secondary motion requires articulation');
    const secondary = record(rig.secondary, 'rig.secondary');
    const period = number(secondary.period, 'secondary.period', 3, 30);
    const finger = record(secondary.finger, 'secondary.finger');
    const gesture = record(rig.gesture, 'rig.gesture');
    requireValid(finger.layer === gesture.layer, 'finger layer must match the arm layer');
    const fingerLayer = (m.layers as unknown[]).map(item => record(item, 'layer')).find(item => item.name === finger.layer)!;
    const [lx, ly, lw, lh] = tuple(fingerLayer.rect, 4, 'finger layer rectangle');
    const [x0, y0, x1, y1] = tuple(finger.meshBox, 4, 'finger mesh bounds');
    requireValid(x0 >= lx && y0 >= ly && x1 <= lx + lw && y1 <= ly + lh
      && x1 > x0 && y1 > y0 && x1 - x0 <= 128 && y1 - y0 <= 128, 'finger mesh bounds are invalid');
    const [fx, fy] = tuple(finger.pivot, 2, 'finger pivot');
    requireValid(fx >= x0 && fx <= x1 && fy >= y0 && fy <= y1, 'finger pivot outside mesh bounds');
    range(finger.reachX, 'finger.reachX');
    const ribbon = tuple(finger.ribbonY, 4, 'finger.ribbonY');
    requireValid(ribbon.every((v,i) => !i || v > ribbon[i - 1]), 'finger ribbon must increase');
    const [angle, start, rise, hold, fall] = tuple(finger.cue, 5, 'finger cue');
    requireValid(Math.abs(angle) <= 0.2 && start >= 0 && rise > 0 && fall > 0 && hold >= 0
      && start + rise + hold + fall <= period, 'finger cue exceeds the joint or loop limits');
    const hair = record(secondary.hair, 'secondary.hair');
    const presets = record(hair.presets, 'secondary.hair.presets');
    requireValid(typeof hair.preferred === 'string' && Object.prototype.hasOwnProperty.call(presets, hair.preferred),
      'preferred hair spring is missing');
    for (const [name,item] of Object.entries(presets)) {
      const spring = record(item, name);
      number(spring.stiffness, 'spring.stiffness', 1, 300);
      number(spring.damping, 'spring.damping', 1, 40);
      number(spring.maxOffset, 'spring.maxOffset', 0, 24);
    }
    number(hair.lever, 'secondary.hair.lever', 1, 1000);
    range(hair.settle, 'secondary.hair.settle');
    requireValid((hair.settle as Pair)[0] > 0 && (hair.settle as Pair)[1] <= period, 'hair settle exceeds loop');
    const articulation = record(rig.articulation, 'articulation');
    const head = record(articulation.head, 'head');
    const arm = record(articulation.arm, 'arm');
    for (const [owner, keys] of [[head, ['left', 'right']], [arm, ['lift', 'lower', 'wristCue']]] as const) {
      for (const key of keys) {
        const [, start, rise, hold, fall] = tuple(owner[key], 5, key);
        requireValid(start + rise + hold + fall <= period, `${key} does not settle before the secondary loop ends`);
      }
    }
    const followers = record(hair.layers, 'secondary.hair.layers');
    requireValid(Object.keys(followers).length > 0, 'hair follow layers are missing');
    for (const [name,item] of Object.entries(followers)) {
      requireValid((head.layers as string[]).includes(name), 'hair follow layer must be attached to head');
      const layer = record(item, name);
      range(layer.tip, `${name}.tip`);
      number(layer.weight, `${name}.weight`, 0, 1);
    }
    requireValid(Array.isArray(hair.protected) && hair.protected.length <= 16, 'hair protection is invalid');
    for (const region of hair.protected) {
      const [x, y, rx, ry] = tuple(region, 4, 'hair protection region');
      requireValid(x >= 0 && x <= w && y >= 0 && y <= h && rx > 0 && ry > 0, 'hair protection region is invalid');
    }
  }
  requireValid(Array.isArray(m.capabilities) && m.capabilities.length === supported.length
    && supported.every(key => (m.capabilities as unknown[]).includes(key)), 'capabilities do not match the supplied rig');

  const inspector = record(m.inspector, 'inspector');
  fields(inspector, ['w', 'h', 'scale'], 'inspector', Number.MIN_VALUE);
  tuple(inspector.center, 2, 'inspector.center');
  const slots = record(inspector.slots, 'inspector.slots');
  for (const name of names) tuple(slots[name], 2, `inspector.slots.${name}`);
  if (m.naturalProfile !== undefined) {
    record(m.naturalProfile, 'naturalProfile');
    // The merged timeline has to pass the same joint and loop limits as the base rig.
    validateManifest({ ...m, naturalProfile: undefined, rig: naturalRig(data as Manifest) });
  }
  return data as Manifest;
}

export type Artwork = {
  manifest: Manifest;
  images: ReadonlyMap<string, HTMLImageElement>;
};

/** Turns a path inside a package into something fetch and <img> can read. */
export type Resolve = (path: string) => string;

export async function loadImages(required: ReadonlyMap<string, readonly [number, number] | undefined>,
  resolve: Resolve): Promise<ReadonlyMap<string, HTMLImageElement>> {
  return new Map(await Promise.all([...required].map(async ([path, size]) => {
    const image = new Image();
    image.decoding = 'async';
    const url = resolve(path);
    if (new URL(url).origin !== location.origin) image.crossOrigin = 'anonymous';
    image.src = url;
    try {
      await image.decode();
    } catch {
      throw new ArtworkError(`missing or invalid image ${path}`);
    }
    requireValid(!size || (image.naturalWidth === size[0] && image.naturalHeight === size[1]),
      `unexpected dimensions for ${path}: ${image.naturalWidth}x${image.naturalHeight}, expected ${size?.join('x')}`);
    return [path, image] as const;
  })));
}

export async function readJson(path: string, resolve: Resolve): Promise<unknown> {
  assetPath(path, 'path');
  try {
    const response = await fetch(resolve(path));
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return await response.json();
  } catch (error) {
    if (error instanceof ArtworkError) throw error;
    throw new ArtworkError(`cannot read ${path} (${String(error)})`);
  }
}

export async function loadArtwork(resolve: Resolve, manifestPath: string): Promise<Artwork> {
  return buildArtwork(validateManifest(await readJson(manifestPath, resolve)), resolve);
}

/** Loads the images of an already checked manifest. The reference is only for the inspector. */
export async function buildArtwork(manifest: Manifest, resolve: Resolve, reference = false): Promise<Artwork> {
  const required = new Map<string, readonly [number, number] | undefined>();
  const add = (path: string, rect: Rect) => {
    const [, , w, h] = rect;
    const previous = required.get(path);
    requireValid(!previous || (previous[0] === w && previous[1] === h), `conflicting dimensions for ${path}`);
    required.set(path, [w, h]);
  };
  for (const layer of manifest.layers) {
    add(layer.src, layer.rect);
    for (const path of Object.values(layer.states ?? {})) add(path, layer.rect);
  }
  const { gesture } = manifest.rig;
  if (gesture) {
    const layer = manifest.layers.find(l => l.name === gesture.layer)!;
    for (const path of gesture.pieces) add(path, layer.rect);
  }
  const repair = manifest.rig.articulation?.arm.backgroundRepair;
  if (repair) add(repair.src, manifest.layers.find(l => l.name === repair.layer)!.rect);
  if (reference && !required.has(manifest.reference)) required.set(manifest.reference, undefined);

  return { manifest, images: await loadImages(required, resolve) };
}
