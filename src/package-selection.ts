import { ArtworkError, naturalRig, type Artwork } from '../engine/artwork';
import { openLibrary, type LoadOptions } from '../engine/library';

/** The library beside the page, or another one given as ?package=<url>. */
function libraryRoot(params: URLSearchParams): URL {
  const base = new URL(import.meta.env.BASE_URL, document.baseURI);
  let root: URL;
  try {
    root = new URL(params.get('package') ?? 'assets/', base);
  } catch {
    throw new ArtworkError('invalid package root URL');
  }
  if (!['http:', 'https:'].includes(root.protocol) || root.search || root.hash || root.username || root.password) {
    throw new ArtworkError('invalid package root URL');
  }
  if (!root.pathname.endsWith('/')) root.pathname += '/';
  return root;
}

export const openSelectedLibrary = () => openLibrary(libraryRoot(new URLSearchParams(location.search)));

/** Switches of the first, upper-body Hyangdan. Links that use them keep opening her. */
const barSwitches = ['idle', 'gesture', 'expressive', 'articulation', 'gateb'];

/** ?character= &motion= &background=<id|none> &placement= &view= */
export async function loadSelected(options: Partial<LoadOptions> = {}) {
  const params = new URLSearchParams(location.search);
  const character = params.get('character')
    ?? (barSwitches.some(name => params.has(name)) ? 'hyangdani-bar' : 'hyangdani');
  const background = params.get('background')
    ?? (character === 'hyangdani' && !params.has('view') ? 'bar' : null);
  return (await openSelectedLibrary()).load({
    character,
    motion: params.get('motion') ?? undefined,
    background: background === 'none' ? null : background ?? undefined,
    placement: params.get('placement') ?? undefined,
    view: params.get('view') ?? undefined,
    ...options,
  });
}

/** Select the accepted legacy idle for the two existing experiments and rollback link. */
export function selectIdle(artwork: Artwork, params: URLSearchParams) {
  const { manifest } = artwork;
  const profile = params.get('idle') === 'b01' || params.get('gesture') === '1'
    || params.get('expressive') === '1' ? undefined : manifest.idleProfile;
  if (!profile) return { artwork, strength: manifest.rig.puppet ? 1 : 0.5 };
  const rig = params.get('idle') === 'natural' ? naturalRig(manifest) : manifest.rig;
  return {
    strength: profile.strength,
    artwork: { ...artwork, manifest: { ...manifest,
      rig: { ...rig, breath: { ...rig.breath, ...profile.breath },
        hair: { ...rig.hair, span: profile.hairSpan } },
      layers: manifest.layers.map(layer => ({ ...layer, motion: { ...layer.motion,
        hair: profile.hairWeights[layer.name] ?? layer.motion.hair } })),
    } },
  };
}
