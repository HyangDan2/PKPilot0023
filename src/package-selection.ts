import { ArtworkError, loadArtwork } from './engine/artwork';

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
  return loadArtwork(root, 'parts/manifest.json');
}
