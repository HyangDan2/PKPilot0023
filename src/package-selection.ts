import { ArtworkError, loadArtwork, naturalRig } from './engine/artwork';

export function loadSelectedArtwork() {
  const selected = new URLSearchParams(location.search).get('package');
  const base = new URL(import.meta.env.BASE_URL, document.baseURI);
  let root: URL;
  try {
    root = new URL(selected ?? './', base);
  } catch {
    throw new ArtworkError('invalid package root URL');
  }
  if (!['http:', 'https:'].includes(root.protocol) || root.search || root.hash || root.username || root.password) {
    throw new ArtworkError('invalid package root URL');
  }
  if (!root.pathname.endsWith('/')) root.pathname += '/';
  return loadArtwork(path => new URL(path, root).href, 'parts/manifest.json');
}

/** Select the accepted legacy idle for the two existing experiments and rollback link. */
export function selectIdle(artwork: Awaited<ReturnType<typeof loadSelectedArtwork>>, params: URLSearchParams) {
  const { manifest } = artwork;
  const profile = params.get('idle') === 'b01' || params.get('gesture') === '1'
    || params.get('expressive') === '1' ? undefined : manifest.idleProfile;
  if (!profile) return { artwork, strength: 0.5 };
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
