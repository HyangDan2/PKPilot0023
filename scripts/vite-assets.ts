import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import type { Plugin } from 'vite';
import { validateAction, type ActionDef } from '../engine/action';
import { validateManifest } from '../engine/artwork';
import { imagePaths, sceneStage, validateBackground, validateCharacter, validateScene, type LibraryIndex, type PoseInfo } from '../engine/library';

const read = (path: string) => JSON.parse(readFileSync(path, 'utf8'));
const folders = (path: string) => existsSync(path)
  ? readdirSync(path, { withFileTypes: true }).filter(item => item.isDirectory()).map(item => item.name).sort() : [];

/** Every image must exist and be exactly as large as the manifest says. */
function checkImages(root: string, folder: string, manifest: Parameters<typeof imagePaths>[0]): string[] {
  return [...imagePaths(manifest)].map(([path, size]) => {
    const at = join(root, folder, path);
    if (!existsSync(at)) throw new Error(`${folder}/${path} is missing`);
    const png = readFileSync(at);
    if (png.toString('latin1', 1, 4) !== 'PNG') throw new Error(`${folder}/${path} is not a PNG`);
    const [w, h] = [png.readUInt32BE(16), png.readUInt32BE(20)];
    if (size && (size[0] !== w || size[1] !== h)) {
      throw new Error(`${folder}/${path} is ${w}x${h}, but its rect says ${size.join('x')}`);
    }
    return `${folder}/${path}`;
  });
}

/** Reads the asset folders, checks them, and returns index.json with the files a build needs. */
export function scanAssets(root: string): { index: LibraryIndex; files: string[] } {
  const files: string[] = [];
  const backgrounds = folders(join(root, 'background')).map(id => {
    const folder = `background/${id}`;
    const def = validateBackground(read(join(root, folder, 'background.json')), id);
    files.push(`${folder}/background.json`, ...checkImages(root, folder, def));
    return { id, label: def.label, ...(def.legacy ? { legacy: true } : {}) };
  });
  const characters = folders(join(root, 'characters')).map(id => {
    const def = validateCharacter(read(join(root, 'characters', id, 'character.json')), id);
    files.push(`characters/${id}/character.json`);
    const known = (name: string) => backgrounds.some(item => item.id === name);
    for (const name of [def.background, ...Object.keys(def.placements ?? {}).map(key => key.split(':')[0])]) {
      if (name && !known(name)) throw new Error(`${id}: background ${name} does not exist`);
    }
    // What character.json names comes first, in its order. Every other folder with a motion follows by itself.
    const named = [...def.motions, ...def.actions ?? []];
    const has = (name: string, file: string) => existsSync(join(root, 'characters', id, name, file));
    const others = def.legacy ? [] : folders(join(root, 'characters', id))
      .filter(name => !named.includes(name) && (has(name, 'manifest.json') || has(name, 'motion.json')));
    const base = validateManifest(read(join(root, 'characters', id, def.defaultMotion, 'manifest.json')));
    const poses = [...named, ...others].map((name): PoseInfo & { order: number } => {
      const folder = `characters/${id}/${name}`;
      if (!/^[a-z0-9][a-z0-9-]*$/.test(name)) throw new Error(`${folder}: folder names use a-z, 0-9 and -`);
      const kind = def.actions?.includes(name) || !has(name, 'manifest.json') && !def.motions.includes(name) ? 'action' : 'motion';
      let action: ActionDef | undefined;
      if (kind === 'motion') {
        const manifest = validateManifest(read(join(root, folder, 'manifest.json')));
        if (manifest.characterId !== base.characterId) throw new Error(`${folder}: characterId must be ${base.characterId}`);
        files.push(`${folder}/manifest.json`, ...checkImages(root, folder, manifest));
        if (manifest.motion) {
          action = validateAction(read(join(root, folder, manifest.motion)), manifest);
          files.push(`${folder}/${manifest.motion}`, ...checkImages(root, folder, { layers: (action.parts ?? []) as never }));
        }
      } else {
        action = validateAction(read(join(root, folder, 'motion.json')), base);
        if (action.id !== name || !action.states) throw new Error(`${folder}: id must match its folder, and states are required`);
        files.push(`${folder}/motion.json`, ...checkImages(root, folder, { layers: (action.parts ?? []) as never }));
      }
      return { id: name, kind, label: action?.label ?? name, ...(action?.group ? { group: action.group } : {}),
        ...(named.includes(name) ? {} : { studio: true }), order: named.includes(name) ? -1 : action?.order ?? 1000 };
    });
    // Sorting is stable, so folders with the same order stay in the order of their names.
    const listed = poses.sort((a, b) => a.order - b.order).map(({ order, ...pose }) => pose);
    return { id, label: def.label, motions: def.motions, defaultMotion: def.defaultMotion, ...(def.actions ? { actions: def.actions } : {}), poses: listed, ...(def.legacy ? { legacy: true } : {}) };
  });
  const sceneFolder = join(root, 'scenes');
  const scenes = (existsSync(sceneFolder) ? readdirSync(sceneFolder) : []).filter(name => name.endsWith('.json')).sort().map(name => {
    const id = name.slice(0, -5), def = validateScene(read(join(sceneFolder, name)), id);
    if (!characters.some(item => item.id === def.character)) throw new Error(`scene ${id}: character ${def.character} does not exist`);
    if (def.background !== null) {
      if (!backgrounds.some(item => item.id === def.background)) throw new Error(`scene ${id}: background ${def.background} does not exist`);
      const { stage } = read(join(root, 'background', def.background, 'background.json'));
      if (stage.w !== sceneStage.w || stage.h !== sceneStage.h) throw new Error(`scene ${id}: background ${def.background} is not ${sceneStage.w}x${sceneStage.h}`);
    }
    files.push(`scenes/${name}`);
    return { id, label: def.label };
  });
  return { index: { format: 'hd2-assets/1', characters, backgrounds, scenes }, files };
}

/** Serves and builds /assets from the asset folders. Only files a manifest names are published. */
export function assetLibrary(folder = 'assets'): Plugin {
  const root = resolve(folder);
  let out = '';
  return {
    name: 'hd2-assets',
    configResolved(config) { out = resolve(config.root, config.build.outDir); },
    configureServer(server) {
      server.middlewares.use((request, response, next) => {
        if (!request.url?.split('?')[0].endsWith('/assets/index.json')) return next();
        try {
          response.setHeader('Content-Type', 'application/json');
          response.end(JSON.stringify(scanAssets(root).index));
        } catch (error) { next(error); }
      });
    },
    buildStart() { if (this.meta.watchMode === false) scanAssets(root); },
    writeBundle() {
      const { index, files } = scanAssets(root);
      for (const file of files) {
        mkdirSync(dirname(join(out, 'assets', file)), { recursive: true });
        cpSync(join(root, file), join(out, 'assets', file));
      }
      writeFileSync(join(out, 'assets/index.json'), `${JSON.stringify(index, null, 2)}\n`);
    },
  };
}
