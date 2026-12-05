/**
 * Part Inspector — the four verification modes the PO asked for:
 *   Original | Composite | Parts | Idle
 * Composite/Parts are drawn on Canvas2D straight from the manifest, so what is
 * shown is exactly the exported assets (no engine effects).
 */
import './inspector.css';
import { IdleScene, type Manifest } from './renderer';

const base = import.meta.env.BASE_URL;

const modesEl = document.getElementById('modes') as HTMLElement;
const imgOriginal = document.getElementById('original') as HTMLImageElement;
const cvsComposite = document.getElementById('composite') as HTMLCanvasElement;
const cvsIdle = document.getElementById('idle') as HTMLCanvasElement;
const viewStage = document.getElementById('view-stage') as HTMLElement;
const viewParts = document.getElementById('view-parts') as HTMLElement;
const grid = document.getElementById('parts-grid') as HTMLElement;
const sideTitle = document.getElementById('side-title') as HTMLElement;
const sideNote = document.getElementById('side-note') as HTMLElement;
const facts = document.getElementById('facts') as HTMLElement;
const panels = {
  idle: document.getElementById('idle-panel') as HTMLElement,
  parts: document.getElementById('parts-panel') as HTMLElement,
  original: document.getElementById('original-panel') as HTMLElement,
};
const statusEl = document.getElementById('status') as HTMLElement;
const onlyLight = document.getElementById('only-light') as HTMLInputElement;

let manifest: Manifest;
let scene: IdleScene | null = null;
let mode: 'original' | 'composite' | 'parts' | 'idle' = 'composite';
const images = new Map<string, HTMLImageElement>();

async function loadManifest(): Promise<Manifest> {
  return (await (await fetch(`${base}parts/manifest.json`)).json()) as Manifest;
}

async function loadPart(src: string): Promise<HTMLImageElement> {
  if (images.has(src)) return images.get(src)!;
  const img = new Image();
  img.src = `${base}${src}`;
  await img.decode();
  images.set(src, img);
  return img;
}

function drawComposite(state: 'open' | 'half' | 'closed' = 'open'): void {
  const stage = manifest.stage;
  cvsComposite.width = stage.w;
  cvsComposite.height = stage.h;
  const ctx = cvsComposite.getContext('2d')!;
  ctx.clearRect(0, 0, stage.w, stage.h);
  for (const layer of manifest.layers) {
    const src = layer.name === 'eyes' ? layer.states?.[state] ?? layer.src : layer.src;
    const img = images.get(src);
    if (!img) continue;
    const [x, y] = layer.rect;
    ctx.drawImage(img, x, y);
  }
}

async function renderComposite(): Promise<void> {
  for (const layer of manifest.layers) {
    if (layer.name === 'eyes' && layer.states) {
      for (const s of Object.values(layer.states)) await loadPart(s);
    } else {
      await loadPart(layer.src);
    }
  }
  drawComposite('open');
}

function buildPartsGrid(): void {
  if (grid.childElementCount > 0) return;
  const order = ['background', 'hair_back', 'body', 'head', 'eyes', 'hair_side', 'hair_front', 'foreground'];
  for (const name of order) {
    const layer = manifest.layers.find((l) => l.name === name)!;
    const src = name === 'eyes' ? layer.states?.open ?? layer.src : layer.src;
    const img = images.get(src)!;
    const card = document.createElement('figure');
    card.className = 'part-card';
    const holder = document.createElement('div');
    holder.className = 'part-holder';
    holder.style.setProperty('--aspect', String(img.naturalWidth / img.naturalHeight));
    const copy = img.cloneNode() as HTMLImageElement;
    copy.src = img.src;
    copy.alt = name;
    holder.appendChild(copy);
    const cap = document.createElement('figcaption');
    cap.innerHTML = `<b>${name}.png</b><span>${img.naturalWidth}×${img.naturalHeight}px · z${layer.z}${layer.states ? ' · open/half/closed' : ''}</span>`;
    card.appendChild(holder);
    card.appendChild(cap);
    card.addEventListener('click', () => {
      holder.classList.toggle('solo');
    });
    grid.appendChild(card);
  }
}

function setMode(next: typeof mode): void {
  mode = next;
  for (const b of Array.from(modesEl.querySelectorAll('button'))) {
    b.classList.toggle('is-on', (b as HTMLElement).dataset.mode === next);
  }
  const showStage = next !== 'parts';
  viewStage.hidden = !showStage;
  viewParts.hidden = next !== 'parts';
  imgOriginal.hidden = next !== 'original';
  cvsComposite.hidden = next !== 'composite';
  cvsIdle.hidden = next !== 'idle';
  panels.idle.hidden = next !== 'idle';
  panels.parts.hidden = next !== 'parts';
  panels.original.hidden = next !== 'original';

  if (next === 'original') {
    sideTitle.textContent = 'Original';
    sideNote.textContent = '기준 원화(1639×2048). 모든 파츠는 이 한 장에서 분리했고, 가려진 영역은 파츠 안에서 복원했습니다.';
  } else if (next === 'composite') {
    sideTitle.textContent = 'Composite';
    sideNote.textContent = '파츠 합성 결과입니다. 정지 상태에서 기준 원화와 같은 결과가 나오는지, 경계 결함과 이중 렌더링이 없는지 확인합니다.';
    drawComposite('open');
  } else if (next === 'parts') {
    sideTitle.textContent = 'Parts';
    sideNote.textContent = '파츠를 체커보드 위에 표시합니다. 알파 채널과 경계를 확인하세요. 카드를 누르면 단독(밝은 배경)으로 봅니다.';
  } else {
    sideTitle.textContent = 'Idle';
    sideNote.textContent = '파츠를 WebGL 메시로 변형해 호흡·머리카락 흔들림·깜빡임을 재생합니다.';
    startIdle();
  }
  statusEl.textContent = `${next} · ${new Date().toLocaleTimeString('ko-KR')}`;
}

function renderFacts(): void {
  const rows: [string, string][] = [
    ['기준 원화', `${manifest.stage.w}×${manifest.stage.h}`],
    ['파츠', `${manifest.layers.length}개`],
    ['분리', manifest.layers.map((l) => l.name).join(', ')],
  ];
  facts.innerHTML = rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('');
}

async function startIdle(): Promise<void> {
  if (scene) {
    scene.resize();
    return;
  }
  try {
    scene = await IdleScene.create(cvsIdle);
  } catch (err) {
    statusEl.textContent = 'WebGL2를 사용할 수 없어 Idle 뷰를 열 수 없습니다.';
    console.error(err);
    return;
  }
  const breath = document.getElementById('breath') as HTMLInputElement;
  const hair = document.getElementById('hair') as HTMLInputElement;
  const breathOut = document.getElementById('breath-out') as HTMLOutputElement;
  const hairOut = document.getElementById('hair-out') as HTMLOutputElement;
  const toggle = document.getElementById('toggle') as HTMLButtonElement;
  const blink = document.getElementById('blink') as HTMLButtonElement;

  scene.breath = Number(breath.value) / 100;
  scene.hair = Number(hair.value) / 100;
  breathOut.textContent = String(Math.round(scene.breath * 100));
  hairOut.textContent = String(Math.round(scene.hair * 100));

  breath.addEventListener('input', () => {
    scene!.breath = Number(breath.value) / 100;
    breathOut.textContent = String(Math.round(scene!.breath * 100));
  });
  hair.addEventListener('input', () => {
    scene!.hair = Number(hair.value) / 100;
    hairOut.textContent = String(Math.round(scene!.hair * 100));
  });
  toggle.addEventListener('click', () => {
    if (!scene) return;
    scene.paused = !scene.paused;
    toggle.textContent = scene.paused ? '재생' : '일시정지';
    toggle.setAttribute('aria-pressed', String(!scene.paused));
  });
  blink.addEventListener('click', async () => {
    if (!scene) return;
    const seq: Array<[number, string]> = [[0, 'half'], [70, 'closed'], [150, 'half'], [230, 'open']];
    for (const [t, st] of seq) {
      await new Promise((r) => setTimeout(r, t));
      scene.eyeState = st;
    }
  });

  const fit = () => scene?.resize();
  fit();
  new ResizeObserver(fit).observe(cvsIdle);
  scene.start();
}

function wireControls(): void {
  modesEl.addEventListener('click', (e) => {
    const btn = (e.target as HTMLElement).closest('button');
    if (!btn) return;
    const m = (btn as HTMLElement).dataset.mode as typeof mode;
    if (m) setMode(m);
  });
  onlyLight.addEventListener('change', () => {
    viewParts.classList.toggle('is-light', onlyLight.checked);
  });
  window.addEventListener('resize', () => {
    if (mode === 'composite') drawComposite('open');
    scene?.resize();
  });
}

async function main(): Promise<void> {
  manifest = await loadManifest();
  imgOriginal.src = `${base}master/original.png`;
  imgOriginal.alt = '기준 원화';
  await renderComposite();
  buildPartsGrid();
  renderFacts();
  wireControls();
  setMode('composite');
}

main().catch((err) => {
  console.error(err);
  statusEl.textContent = `불러오지 못했습니다: ${String(err)}`;
});
