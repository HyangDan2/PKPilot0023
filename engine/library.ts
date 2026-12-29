import { ArtworkError, assetPath, buildArtwork, number, readJson, record, requireValid, tuple,
  validateLayers, validateManifest, type Artwork, type LayerDef, type Manifest, type Rect, type Resolve } from './artwork';
import { loadAction, type Action } from './action';

/**
 * The assets folder as a library. Everything is found through index.json, which the build writes
 * from the folders themselves, so new characters, motions and backgrounds need no engine change.
 */
/**
 * One folder of a character. A `motion` has a manifest.json and stands alone. An `action` has only a motion.json,
 * starts from the default motion and returns to it.
 */
export type PoseInfo = { id: string; kind: 'motion' | 'action'; label: string;
  /** Heading it is listed under, from its motion.json. */
  group?: string;
  /** Not named in character.json: shown in the studio, never exported to other sites. */
  studio?: boolean };
export type Placement = { x: number; y: number; scale: number; view?: Rect };
export type CharacterDef = {
  format: 'hd2-character/1'; id: string; label: string;
  /** motions and actions name what other sites get. The studio also finds every other folder by itself. */
  motions: string[]; defaultMotion: string;
  /** Folders with a motion.json whose states start from the default motion and return to it. */
  actions?: string[];
  /** Drawn with this background unless the caller picks another. */
  background?: string;
  /** Named crops of the stage without a background, [x, y, w, h]. */
  views?: Record<string, Rect>;
  /** Where the character stands in a background: "bar" or "bar:full". */
  placements?: Record<string, Placement>;
  /** Kept for old links and tests; pages leave it out of their lists. */
  legacy?: boolean;
};
/** One arrangement of a background and a character on the fixed stage. */
export type SceneDef = { format: 'hd2-scene/1'; id: string; label: string;
  background: string | null; character: string; place: { x: number; y: number; scale: number } };
/** Every scene is drawn on this stage, whatever the background or the character's own canvas. */
export const sceneStage = { w: 1086, h: 1448 } as const;
export type BackgroundDef = { format: 'hd2-background/1'; id: string; label: string;
  stage: { w: number; h: number }; layers: LayerDef[]; legacy?: boolean };
export type LibraryIndex = { format: 'hd2-assets/1';
  characters: { id: string; label: string; motions: string[]; defaultMotion: string; actions?: string[]; legacy?: boolean;
    /** Everything the character can do, found in its folders. */
    poses?: PoseInfo[] }[];
  backgrounds: { id: string; label: string; legacy?: boolean }[];
  scenes?: { id: string; label: string }[] };
export type LoadOptions = { character: string; motion?: string;
  /** A background id, null for none, or undefined for the character's own. */
  background?: string | null; placement?: string; view?: string; reference?: boolean;
  /** Stands the character here on the scene stage, instead of a placement of its own. */
  place?: SceneDef['place'];
  /** Which actions to load; the ones named in character.json unless given. */
  actions?: string[] };
export type Loaded = { character: CharacterDef; artwork: Artwork; action?: Action;
  /** Pass these to IdleScene.create as `moves`. */
  moves: Action[]; view?: Rect;
  /** Where the character stands. Changing its numbers moves her from the next frame on. */
  place?: SceneDef['place'];
  /** The character's own canvas, which its layers and reference picture are drawn on. */
  canvas: { w: number; h: number } };

const folderName = (value: unknown, label: string): string => {
  requireValid(typeof value === 'string' && /^[a-z0-9][a-z0-9-]*$/.test(value), `${label} must use a-z, 0-9 and -`);
  return value;
};
const text = (value: unknown, label: string) =>
  requireValid(typeof value === 'string' && value.trim(), `${label} is required`);

function rectangle(value: unknown, label: string): void {
  const [, , w, h] = tuple(value, 4, label);
  requireValid(w > 0 && h > 0, `${label} needs a size`);
}

export function validateCharacter(data: unknown, id: string): CharacterDef {
  const c = record(data, `${id}/character.json`);
  requireValid(c.format === 'hd2-character/1', `${id}: unsupported character format ${String(c.format)}`);
  requireValid(c.id === id, `${id}: id must match its folder`);
  text(c.label, `${id}: label`);
  requireValid(c.legacy === undefined || typeof c.legacy === 'boolean', `${id}: legacy must be boolean`);
  requireValid(Array.isArray(c.motions) && c.motions.length, `${id}: motions are required`);
  c.motions.forEach(name => folderName(name, `${id}: motion`));
  requireValid(c.motions.includes(c.defaultMotion), `${id}: defaultMotion must be one of motions`);
  if (c.actions !== undefined) {
    requireValid(Array.isArray(c.actions) && c.actions.length <= 16, `${id}: actions must be a list of at most 16`);
    c.actions.forEach(name => requireValid(!(c.motions as unknown[]).includes(folderName(name, `${id}: action`)), `${id}: ${name} is both a motion and an action`));
  }
  if (c.background !== undefined) folderName(c.background, `${id}: background`);
  for (const [name, rect] of Object.entries(record(c.views ?? {}, `${id}: views`))) rectangle(rect, `${id}: view ${name}`);
  for (const [name, item] of Object.entries(record(c.placements ?? {}, `${id}: placements`))) {
    const place = record(item, `${id}: placement ${name}`);
    number(place.x, `${id}: placement ${name}.x`);
    number(place.y, `${id}: placement ${name}.y`);
    number(place.scale, `${id}: placement ${name}.scale`, 0.05, 8);
    if (place.view !== undefined) rectangle(place.view, `${id}: placement ${name}.view`);
  }
  return data as CharacterDef;
}

export function validateBackground(data: unknown, id: string): BackgroundDef {
  const b = record(data, `${id}/background.json`);
  requireValid(b.format === 'hd2-background/1', `${id}: unsupported background format ${String(b.format)}`);
  requireValid(b.id === id, `${id}: id must match its folder`);
  text(b.label, `${id}: label`);
  requireValid(b.legacy === undefined || typeof b.legacy === 'boolean', `${id}: legacy must be boolean`);
  const stage = record(b.stage, `${id}: stage`);
  validateLayers(b.layers, number(stage.w, `${id}: stage.w`, 1), number(stage.h, `${id}: stage.h`, 1));
  return data as BackgroundDef;
}

export function validatePlace(data: unknown, label: string): SceneDef['place'] {
  const place = record(data, label);
  return { x: number(place.x, `${label}.x`), y: number(place.y, `${label}.y`), scale: number(place.scale, `${label}.scale`, 0.05, 8) };
}

export function validateScene(data: unknown, id: string): SceneDef {
  const s = record(data, `scenes/${id}.json`);
  requireValid(s.format === 'hd2-scene/1', `${id}: unsupported scene format ${String(s.format)}`);
  requireValid(s.id === id, `${id}: id must match its file`);
  text(s.label, `${id}: label`);
  if (s.background !== null) folderName(s.background, `${id}: background`);
  folderName(s.character, `${id}: character`);
  validatePlace(s.place, `${id}: place`);
  return data as SceneDef;
}

/** Every image a motion or background draws, relative to its own folder. */
export function imagePaths(manifest: Pick<Manifest, 'layers'> & Partial<Manifest>): Map<string, [number, number] | undefined> {
  const paths = new Map<string, [number, number] | undefined>();
  const add = (path: string, [, , w, h]: Rect) => paths.set(path, [w, h]);
  for (const layer of manifest.layers) {
    for (const path of [layer.src, ...Object.values(layer.states ?? {})]) add(path, layer.rect);
  }
  const { gesture, articulation } = manifest.rig ?? {};
  const rectOf = (name: string) => manifest.layers.find(layer => layer.name === name)!.rect;
  if (gesture) for (const path of gesture.pieces) add(path, rectOf(gesture.layer));
  const repair = articulation?.arm.backgroundRepair;
  if (repair) add(repair.src, rectOf(repair.layer));
  if (manifest.reference && !paths.has(manifest.reference)) paths.set(manifest.reference, undefined);
  return paths;
}

const rebaseLayer = (layer: LayerDef, folder: string): LayerDef => ({ ...layer, src: folder + layer.src,
  ...(layer.states ? { states: rebaseAll(layer.states, folder) } : {}) });
const rebaseAll = (paths: Record<string, string>, folder: string) =>
  Object.fromEntries(Object.entries(paths).map(([key, path]) => [key, folder + path]));

function rebase(manifest: Manifest, folder: string): Manifest {
  const { gesture, articulation } = manifest.rig;
  const repair = articulation?.arm.backgroundRepair;
  return { ...manifest, reference: folder + manifest.reference,
    eyeStates: rebaseAll(manifest.eyeStates, folder),
    layers: manifest.layers.map(layer => rebaseLayer(layer, folder)),
    rig: { ...manifest.rig,
      ...(gesture ? { gesture: { ...gesture, pieces: gesture.pieces.map(path => folder + path) as [string, string] } } : {}),
      ...(articulation && repair ? { articulation: { ...articulation,
        arm: { ...articulation.arm, backgroundRepair: { ...repair, src: folder + repair.src } } } } : {}) } };
}

export async function openLibrary(root: URL) {
  requireValid(root.pathname.endsWith('/'), 'library root must end with /');
  const resolve: Resolve = path => new URL(path, root).href;
  const index = record(await readJson('index.json', resolve), 'index.json') as unknown as LibraryIndex;
  requireValid(index.format === 'hd2-assets/1' && Array.isArray(index.characters) && Array.isArray(index.backgrounds),
    'index.json is not an hd2-assets/1 list');

  async function load(options: LoadOptions): Promise<Loaded> {
    const id = folderName(options.character, 'character');
    requireValid(index.characters.some(item => item.id === id), `character ${id} is not in index.json`);
    const character = validateCharacter(await readJson(`characters/${id}/character.json`, resolve), id);
    const motion = options.motion ?? character.defaultMotion;
    const found = (kind: PoseInfo['kind'], name: string) =>
      index.characters.find(item => item.id === id)!.poses?.some(pose => pose.kind === kind && pose.id === name);
    requireValid(character.motions.includes(motion) || found('motion', motion), `${id} has no motion ${motion}`);
    const folder = `characters/${id}/${motion}/`;
    const source = validateManifest(await readJson(`${folder}manifest.json`, resolve));
    let manifest = rebase(source, folder);
    let stand: Placement | undefined;
    let view = options.view ? character.views?.[options.view] : undefined;
    requireValid(!options.view || view, `${id} has no view ${options.view}`);

    const backgroundId = options.background === undefined ? character.background : options.background;
    if (backgroundId) {
      folderName(backgroundId, 'background');
      requireValid(index.backgrounds.some(item => item.id === backgroundId), `background ${backgroundId} is not in index.json`);
      const backdrop = validateBackground(await readJson(`background/${backgroundId}/background.json`, resolve), backgroundId);
      const key = options.placement ? `${backgroundId}:${options.placement}` : backgroundId;
      const place: Placement | undefined = options.place ?? character.placements?.[key];
      requireValid(!options.place || (backdrop.stage.w === sceneStage.w && backdrop.stage.h === sceneStage.h),
        `${backgroundId}: a scene needs a ${sceneStage.w}x${sceneStage.h} stage`);
      requireValid(place || (!options.placement && backdrop.stage.w === manifest.stage.w
        && backdrop.stage.h === manifest.stage.h), `${id} has no placement for ${key}`);
      requireValid(!backdrop.layers.some(({ name }) => manifest.layers.some(layer => layer.name === name)),
        `${backgroundId} and ${id} share a layer name`);
      stand = place;
      view = place?.view ?? view;
      const slots = Object.fromEntries(backdrop.layers.map(({ name }) => [name, manifest.inspector.center]));
      manifest = { ...manifest, stage: backdrop.stage,
        inspector: { ...manifest.inspector, slots: { ...slots, ...manifest.inspector.slots } },
        // A placed character fits between the back and front layers, whatever z values it uses itself.
        layers: [...backdrop.layers.map(layer => rebaseLayer(place
          ? { ...layer, z: layer.z + (layer.front ? 1000 : -1000), backdrop: true } : { ...layer, backdrop: true }, `background/${backgroundId}/`)),
          ...manifest.layers.map(layer => place ? { ...layer, place } : layer)] };
    }
    if (options.place && !backgroundId) {
      stand = options.place;
      manifest = { ...manifest, stage: { ...sceneStage }, layers: manifest.layers.map(layer => ({ ...layer, place: stand })) };
    }
    const artwork = await buildArtwork(manifest, resolve, options.reference);
    let action: Action | undefined;
    if (source.motion) {
      assetPath(source.motion, 'motion');
      action = await loadAction(folder + source.motion, resolve, manifest);
    }
    // Actions are drawn for the default motion.
    const wanted = motion === character.defaultMotion ? options.actions ?? character.actions ?? [] : [];
    const moves = await Promise.all(wanted.map(async name => {
      requireValid(character.actions?.includes(name) || found('action', name), `${id} has no action ${name}`);
      const move = await loadAction(`characters/${id}/${name}/motion.json`, resolve, manifest);
      requireValid(move.def.id === name && move.def.states, `${id}/${name}: id must match its folder, and states are required`);
      return move;
    }));
    if (stand) for (const layer of [action, ...moves].flatMap(item => item?.layers ?? [])) layer.place = stand;
    return { character, artwork, action, moves, view, place: stand, canvas: source.stage };
  }
  async function scene(id: string): Promise<SceneDef> {
    folderName(id, 'scene');
    requireValid(index.scenes?.some(item => item.id === id), `scene ${id} is not in index.json`);
    return validateScene(await readJson(`scenes/${id}.json`, resolve), id);
  }
  return { index, load, scene, resolve };
}

export { ArtworkError };
