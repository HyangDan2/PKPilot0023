import { ArtworkError, loadArtwork, requireValid, type Artwork, type Resolve } from './artwork';
import { loadAction, type Action } from './action';

const limits = { files: 256, zip: 64 << 20, unpacked: 160 << 20 };
const types: Record<string, string> = { png: 'image/png', json: 'application/json' };

/** Minimal ZIP reader: stored and deflated entries, sizes bounded before anything is unpacked. */
async function unzip(data: ArrayBuffer): Promise<Map<string, Blob>> {
  requireValid(data.byteLength <= limits.zip, 'zip is larger than 64 MB');
  const view = new DataView(data);
  let end = data.byteLength - 22;
  const stop = Math.max(0, end - 65535);
  while (end >= stop && view.getUint32(end, true) !== 0x06054b50) end--;
  requireValid(end >= stop && end >= 0, 'not a zip file');
  const count = view.getUint16(end + 10, true);
  requireValid(count <= limits.files, `zip has more than ${limits.files} files`);
  let at = view.getUint32(end + 16, true), total = 0;
  const files = new Map<string, Blob>();
  for (let i = 0; i < count; i++) {
    requireValid(at + 46 <= data.byteLength && view.getUint32(at, true) === 0x02014b50, 'zip directory is damaged');
    const [flags, method] = [view.getUint16(at + 8, true), view.getUint16(at + 10, true)];
    const [packed, size] = [view.getUint32(at + 20, true), view.getUint32(at + 24, true)];
    const nameLength = view.getUint16(at + 28, true);
    const local = view.getUint32(at + 42, true);
    const name = new TextDecoder().decode(new Uint8Array(data, at + 46, nameLength));
    at += 46 + nameLength + view.getUint16(at + 30, true) + view.getUint16(at + 32, true);
    const extension = name.slice(name.lastIndexOf('.') + 1).toLowerCase();
    if (name.endsWith('/') || /(^|\/)(__MACOSX\/|\.)/.test(name) || !types[extension]) continue;
    requireValid(!(flags & 1) && (method === 0 || method === 8), `${name}: encrypted or unsupported compression`);
    total += size;
    requireValid(total <= limits.unpacked, 'zip unpacks to more than 160 MB');
    requireValid(local + 30 <= data.byteLength, `${name}: damaged entry`);
    const start = local + 30 + view.getUint16(local + 26, true) + view.getUint16(local + 28, true);
    requireValid(start + packed <= data.byteLength, `${name}: damaged entry`);
    const bytes = new Uint8Array(data, start, packed);
    files.set(name, new Blob([method ? await inflate(bytes, size, name) : bytes], { type: types[extension] }));
  }
  return files;
}

async function inflate(bytes: Uint8Array, size: number, name: string): Promise<Uint8Array> {
  const out = new Uint8Array(size);
  let used = 0;
  try {
    const reader = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader();
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      // The directory's size is only a claim. Stop as soon as the data exceeds it.
      if (used + value.length > size) { void reader.cancel(); throw new Error('size mismatch'); }
      out.set(value, used);
      used += value.length;
    }
  } catch (error) {
    throw new ArtworkError(`${name}: cannot unpack (${String(error)})`);
  }
  requireValid(used === size, `${name}: size mismatch`);
  return out;
}

export type Pack = { artwork: Artwork; actions: Action[]; kind: 'package' | 'action' };

/**
 * parts/manifest.json in the zip: a complete character, every file must be in the zip.
 * action.json at the top instead: one action played on the built-in character.
 */
export async function loadPack(data: ArrayBuffer, builtin: () => Promise<Artwork>): Promise<Pack> {
  let files = await unzip(data);
  const marker = [...files.keys()].filter(name => /(^|\/)(parts\/manifest|action)\.json$/.test(name));
  const manifestAt = marker.find(name => name.endsWith('parts/manifest.json'));
  const entry = manifestAt ?? marker.sort((a, b) => a.length - b.length)[0];
  requireValid(entry, 'zip has neither parts/manifest.json nor action.json');
  // Compressing a folder puts everything under that folder's name.
  const prefix = entry.slice(0, entry.length - (manifestAt ? 'parts/manifest.json' : 'action.json').length);
  files = new Map([...files].filter(([name]) => name.startsWith(prefix)).map(([name, blob]) => [name.slice(prefix.length), blob]));

  const urls = new Map([...files].map(([name, blob]) => [name, URL.createObjectURL(blob)]));
  const resolve: Resolve = path => {
    const url = urls.get(path);
    requireValid(url, `${path} is not in the zip`);
    return url;
  };
  try {
    const artwork = manifestAt ? await loadArtwork(resolve, 'parts/manifest.json') : await builtin();
    const paths = manifestAt ? artwork.manifest.actions ?? [] : ['action.json'];
    const actions = [];
    for (const path of paths) actions.push(await loadAction(path, resolve, artwork.manifest));
    requireValid(new Set(actions.map(action => action.def.id)).size === actions.length, 'action ids must be unique');
    return { artwork, actions, kind: manifestAt ? 'package' : 'action' };
  } finally {
    // Images are decoded by now and keep their own pixels.
    for (const url of urls.values()) URL.revokeObjectURL(url);
  }
}
