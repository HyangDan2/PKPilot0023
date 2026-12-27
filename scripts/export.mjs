#!/usr/bin/env node
// Copies the engine and one character into another site, after a build has checked them.
// usage: npm run export -- --character hyangdani --to ../AGPilot0009
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';

const option = (name) => {
  const at = process.argv.indexOf(`--${name}`);
  if (at < 0 || !process.argv[at + 1]) throw new Error(`--${name} is required`);
  return process.argv[at + 1];
};
const id = option('character'), target = resolve(option('to'));
const ENGINE = ['action', 'artwork', 'blink', 'library', 'refine-mesh', 'renderer', 'secondary'];
const RECORD = 'src/hyangdan/SOURCE.json';
const git = (...args) => execFileSync('git', args, { encoding: 'utf8' }).trim();
const sha = (data) => createHash('sha256').update(data).digest('hex');

if (!existsSync(join(target, 'src/hyangdan'))) throw new Error(`${target} has no src/hyangdan`);
if (git('status', '--porcelain')) throw new Error('commit your changes first: the export records the commit it came from');

const index = JSON.parse(readFileSync('dist/assets/index.json', 'utf8'));
const characters = index.characters.filter((item) => item.id === id);
const drafts = characters[0]?.drafts ?? [];
if (!characters.length) throw new Error(`character ${id} is not in the build`);

const withoutDrafts = (value) => Buffer.from(`${JSON.stringify({ ...value, drafts: undefined }, null, 2)}\n`);
const files = new Map(ENGINE.map((name) => [`src/hyangdan/engine/${name}.ts`, readFileSync(`engine/${name}.ts`)]));
const from = `dist/assets/characters/${id}`;
for (const entry of readdirSync(from, { recursive: true, withFileTypes: true })) {
  // The reference picture is only for the inspector.
  if (!entry.isFile() || entry.name === 'reference.png') continue;
  const path = join(entry.parentPath, entry.name), inside = path.slice(from.length + 1);
  // Drafts are only for the studio.
  if (drafts.some((name) => inside.startsWith(`${name}/`))) continue;
  files.set(`public/hyangdan/characters/${id}/${inside}`, inside === 'character.json' ? withoutDrafts(JSON.parse(readFileSync(path, 'utf8'))) : readFileSync(path));
}
files.set('public/hyangdan/index.json', Buffer.from(`${JSON.stringify({ ...index, characters: characters.map((item) => ({ ...item, drafts: undefined })), backgrounds: [], scenes: undefined }, null, 2)}\n`));

// Only files a previous export wrote are removed.
const record = join(target, RECORD);
const previous = existsSync(record) ? Object.keys(JSON.parse(readFileSync(record, 'utf8')).files) : [];
for (const path of previous) {
  if (!/^(src|public)\/hyangdan\/(?!.*\.\.)/.test(path)) throw new Error(`unexpected path in ${RECORD}: ${path}`);
  if (!files.has(path)) rmSync(join(target, path), { force: true });
}
for (const [path, data] of files) {
  mkdirSync(dirname(join(target, path)), { recursive: true });
  writeFileSync(join(target, path), data);
}
writeFileSync(record, `${JSON.stringify({ repository: 'HyangDan2/PKPilot0023', commit: git('rev-parse', 'HEAD'), character: id,
  files: Object.fromEntries([...files].sort(([a], [b]) => (a < b ? -1 : 1)).map(([path, data]) => [path, sha(data)])) }, null, 2)}\n`);
console.log(`${files.size} files exported to ${target}`);
