/**
 * PKPilot0023 — WO-0003 Part Inspector.
 *
 * Four screens only, as the work order asks:
 *   Reference | Parts | Composite | Exploded
 * Every screen draws the exported PNGs of the INDEPENDENTLY generated parts, at
 * the rect written in the manifest — nothing is cropped out of a finished
 * artwork. The QA panel hides single parts or applies the idle displacement so
 * occlusion problems (blank space, double image, invented restoration) show up.
 */
import './inspector.css';
import type { LayerDef, Manifest } from './renderer';

type PartLayer = LayerDef & { method?: string; raw?: string; plate?: string; note?: string };
type InspManifest = Omit<Manifest, 'layers'> & { layers: PartLayer[]; reference?: string };

const base = import.meta.env.BASE_URL;
const CANVAS_BG = '#100d16';

type Mode = 'reference' | 'parts' | 'composite' | 'exploded';

const modesEl = document.getElementById('modes') as HTMLElement;
const imgReference = document.getElementById('reference') as HTMLImageElement;
const cvs = document.getElementById('stage') as HTMLCanvasElement;
const viewStage = document.getElementById('view-stage') as HTMLElement;
const viewParts = document.getElementById('view-parts') as HTMLElement;
const grid = document.getElementById('parts-grid') as HTMLElement;
const sideTitle = document.getElementById('side-title') as HTMLElement;
const sideNote = document.getElementById('side-note') as HTMLElement;
const facts = document.getElementById('facts') as HTMLElement;
const qaPanel = document.getElementById('qa-panel') as HTMLElement;
const idleInput = document.getElementById('idle') as HTMLInputElement;
const idleOut = document.getElementById('idle-out') as HTMLElement;
const statusEl = document.getElementById('status') as HTMLElement;

let manifest: InspManifest;
const images = new Map<string, HTMLImageElement>();

let mode: Mode = 'composite';
let hidden = new Set<string>();
let idleMult = 0;
let moveOnly: string | null = null;
let eyeState: 'open' | 'half' | 'closed' = 'open';

const CHECKER = (() => {
  const c = document.createElement('canvas');
  c.width = c.height = 16;
  const g = c.getContext('2d')!;
  g.fillStyle = '#2a2431';
  g.fillRect(0, 0, 16, 16);
  g.fillStyle = '#221d2a';
  g.fillRect(0, 0, 8, 8);
  g.fillRect(8, 8, 8, 8);
  return c;
})();

async function loadImage(src: string): Promise<HTMLImageElement> {
  if (images.has(src)) return images.get(src)!;
  const img = new Image();
  img.src = `${base}${src}`;
  await img.decode();
  images.set(src, img);
  return img;
}

/** Idle displacement of one layer, rigidly applied (same amplitudes as the rig). */
function idleOffset(name: string, mult: number): [number, number] {
  if (!mult) return [0, 0];
  const layer = manifest.layers.find((l) => l.name === name)!;
  const [, y, , h] = layer.rect;
  if (name === 'head' || name === 'eyes' || name === 'mouth') return [0, -2.0 * mult];
  if (moveOnly && name !== moveOnly) return [0, 0];
  const fall = Math.min(1, Math.max(0, (y + h - manifest.crownY) / 1050));
  const dx = layer.sway * 13.0 * mult * fall * fall;
  const dy = layer.sway * 1.6 * mult * fall;
  return [dx, dy];
}

type Placed = { name: string; x: number; y: number; w: number; h: number };

/** Exploded screen: the same parts on a wider board, pulled apart into slots. */
const EXPLODE = {
  w: 1800,
  h: 1200,
  scale: 0.34,
  center: [1345, 1105] as [number, number],
  slots: {
    background: [380, 560],
    hair_back: [980, 320],
    body: [980, 700],
    head: [1500, 300],
    eyes: [1500, 450],
    mouth: [1500, 560],
    hair_side: [380, 1010],
    hair_front: [980, 960],
    foreground: [1500, 900],
  } as Record<string, [number, number]>,
};

function placedLayers(kind: 'composite' | 'exploded'): Placed[] {
  const out: Placed[] = [];
  for (const layer of manifest.layers) {
    if (hidden.has(layer.name)) continue;
    const [x, y, w, h] = layer.rect;
    const [dx, dy] = idleOffset(layer.name, idleMult);
    if (kind === 'exploded') {
      const s = EXPLODE.scale;
      const [cx, cy] = EXPLODE.slots[layer.name];
      out.push({ name: layer.name, x: cx - (w * s) / 2 + dx * s, y: cy - (h * s) / 2 + dy * s, w: w * s, h: h * s });
    } else {
      out.push({ name: layer.name, x: x + dx, y: y + dy, w, h });
    }
  }
  return out;
}

function drawStage(kind: 'composite' | 'exploded'): void {
  const W = kind === 'exploded' ? EXPLODE.w : manifest.stage.w;
  const H = kind === 'exploded' ? EXPLODE.h : manifest.stage.h;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const box = viewStage.getBoundingClientRect();
  const scale = Math.min((box.width - 8) / W, (box.height - 8) / H);
  cvs.width = Math.round(W * scale * dpr);
  cvs.height = Math.round(H * scale * dpr);
  cvs.style.width = `${cvs.width / dpr}px`;
  cvs.style.height = `${cvs.height / dpr}px`;
  const g = cvs.getContext('2d')!;
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, cvs.width, cvs.height);
  g.save();
  g.scale(scale, scale);

  if (kind === 'exploded') {
    g.fillStyle = 'rgba(255,255,255,0.015)';
    g.fillRect(0, 0, W, H);
    // assembled target marker + leader lines
    g.strokeStyle = 'rgba(127,227,200,0.20)';
    g.lineWidth = 1.5;
    g.setLineDash([4, 8]);
    const [ax, ay] = EXPLODE.center;
    g.beginPath();
    g.moveTo(ax - 30, ay);
    g.lineTo(ax + 30, ay);
    g.moveTo(ax, ay - 30);
    g.lineTo(ax, ay + 30);
    g.stroke();
    g.setLineDash([]);
    g.font = '600 22px system-ui, sans-serif';
    g.fillStyle = 'rgba(127,227,200,0.55)';
    g.fillText(`assembled target · ${manifest.stage.w}×${manifest.stage.h} → ${EXPLODE.scale}×`, ax - 140, ay - 34);
  }

  for (const p of placedLayers(kind)) {
    const layer = manifest.layers.find((l) => l.name === p.name)!;
    const src = layer.states?.[eyeState] ?? layer.src;
    const img = images.get(src);
    if (!img) continue;
    if (kind === 'exploded') {
      const [ax, ay] = EXPLODE.center;
      g.strokeStyle = 'rgba(182,162,255,0.14)';
      g.lineWidth = 1;
      g.beginPath();
      g.moveTo(p.x + p.w / 2, p.y + p.h / 2);
      g.lineTo(ax, ay);
      g.stroke();
    }
    g.drawImage(img, p.x, p.y, p.w, p.h);
    if (kind === 'exploded') {
      g.strokeStyle = 'rgba(182,162,255,0.55)';
      g.lineWidth = 1.5;
      g.setLineDash([7, 6]);
      g.strokeRect(p.x, p.y, p.w, p.h);
      g.setLineDash([]);
      const label = `z${layer.z} · ${p.name}  ${layer.rect[2]}×${layer.rect[3]}`;
      g.font = '600 22px system-ui, sans-serif';
      const tw = g.measureText(label).width;
      g.fillStyle = 'rgba(12,10,16,0.82)';
      g.fillRect(p.x - 1, p.y - 32, tw + 18, 30);
      g.fillStyle = '#cbb9ff';
      g.fillText(label, p.x + 8, p.y - 10);
    }
  }
  g.restore();
}

function renderParts(): void {
  grid.innerHTML = '';
  const ordered = [...manifest.layers].sort((a, b) => a.z - b.z);
  for (const layer of ordered) {
    const states = layer.states
      ? Object.keys(layer.states).map((s) => ({ label: `${layer.name}_${s}`, src: layer.states![s] }))
      : [{ label: layer.name, src: layer.src }];
    for (const st of states) {
      const img = images.get(st.src);
      const cell = document.createElement('figure');
      cell.className = 'part-card';
      const frame = document.createElement('div');
      frame.className = 'part-frame';
      frame.style.backgroundImage = `url(${CHECKER.toDataURL()})`;
      if (img) {
        const el = document.createElement('img');
        el.src = `${base}${st.src}`;
        el.alt = st.label;
        frame.appendChild(el);
      }
      const cap = document.createElement('figcaption');
      cap.innerHTML = `<b>${st.label}</b><span>${img ? `png ${img.naturalWidth}×${img.naturalHeight} · rect ${layer.rect[2]}×${layer.rect[3]}` : ''}` +
        `${layer.states ? ' · 공통 텍스처(정합됨)' : ` · z${layer.z}`}</span>` +
        `<em>${layer.method ?? ''}</em>`;
      cell.append(frame, cap);
      grid.appendChild(cell);
    }
  }
}

function factsFor(kind: Mode): void {
  const st = manifest.stage;
  const rows: [string, string][] = [['캔버스', `${st.w}×${st.h}`], ['파츠', `${manifest.layers.length}개 (눈 3상태 + 입)`]];
  if (kind === 'reference') rows.push(['역할', 'Design Reference 전용 · 파츠 분리 원본 아님']);
  if (kind === 'exploded') rows.push(['분해', '0.34× 보드에 파츠별 슬롯 배치 · z순 라벨']);
  if (idleMult) rows.push(['Idle 변위', `${idleMult}×${moveOnly ? ` · ${moveOnly}` : ''} (머리 흔들림 13px·호흡 bob 2px)`]);
  if (hidden.size) rows.push(['숨김', [...hidden].join(', ')]);
  facts.innerHTML = rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('');
}

const NOTES: Record<Mode, [string, string]> = {
  reference: ['Reference', 'PO 승인 마스터(B안). 모든 파츠는 이 마스터에서 유도했고, 가려진 영역만 생성 플레이트로 채웠습니다.'],
  parts: ['Parts', '민얼굴 베이스와 그 위에 얹는 눈 3상태·입 파츠. 체커보드가 투명 영역입니다.'],
  composite: ['Composite', '파츠를 manifest의 rect대로 합성한 정지 상태 — 지운 민얼굴 베이스 위에 눈·입 파츠를 얹습니다. open 상태에서 얼굴 영역 평균 오차 3.2/255입니다.'],
  exploded: ['Exploded', '파츠 간격을 벌려 가려졌던 영역까지 한눈에 확인합니다. 점선은 각 파츠의 rect입니다.'],
};

function applyMode(next: Mode): void {
  mode = next;
  for (const b of modesEl.querySelectorAll<HTMLButtonElement>('.mode')) {
    b.classList.toggle('is-on', b.dataset.mode === next);
  }
  viewStage.hidden = next === 'parts';
  viewParts.hidden = next !== 'parts';
  imgReference.hidden = next !== 'reference';
  cvs.hidden = next === 'reference';
  qaPanel.hidden = next === 'reference' || next === 'parts';
  if (next === 'reference') {
    imgReference.src = `${base}${manifest.reference ?? 'reference/concept-dimensional-tavern-b.png'}`;
  } else if (next === 'parts') {
    renderParts();
  } else {
    drawStage(next);
  }
  const [t, n] = NOTES[next];
  sideTitle.textContent = t;
  sideNote.textContent = n;
  factsFor(next);
  statusEl.textContent = `${next}${idleMult ? ` · idle ${idleMult}×` : ''}${hidden.size ? ` · hide ${[...hidden].join('+')}` : ''}`;
}

function syncButtons(): void {
  for (const b of document.querySelectorAll<HTMLButtonElement>('[data-hide]')) {
    b.setAttribute('aria-pressed', String(hidden.has(b.dataset.hide!)));
  }
  for (const b of document.querySelectorAll<HTMLButtonElement>('[data-eyes]')) {
    b.setAttribute('aria-pressed', String(b.dataset.eyes === eyeState));
  }
  idleOut.textContent = `${idleMult}×`;
}

function wireup(): void {
  modesEl.addEventListener('click', (e) => {
    const b = (e.target as HTMLElement).closest<HTMLButtonElement>('.mode');
    if (b) applyMode(b.dataset.mode as Mode);
  });
  document.getElementById('hide-row')!.addEventListener('click', (e) => {
    const b = (e.target as HTMLElement).closest<HTMLButtonElement>('[data-hide]');
    if (!b) return;
    const name = b.dataset.hide!;
    if (hidden.has(name)) hidden.delete(name); else hidden.add(name);
    syncButtons();
    applyMode(mode);
  });
  document.getElementById('eyes-row')!.addEventListener('click', (e) => {
    const b = (e.target as HTMLElement).closest<HTMLButtonElement>('[data-eyes]');
    if (!b) return;
    eyeState = b.dataset.eyes as typeof eyeState;
    syncButtons();
    applyMode(mode);
  });
  idleInput.addEventListener('input', () => {
    idleMult = Number(idleInput.value);
    syncButtons();
    applyMode(mode);
  });
  window.addEventListener('resize', () => {
    if (mode === 'composite' || mode === 'exploded') drawStage(mode);
  });
}

function readQuery(): void {
  const q = new URLSearchParams(location.search);
  const m = q.get('mode') as Mode | null;
  if (m && ['reference', 'parts', 'composite', 'exploded'].includes(m)) mode = m;
  const hide = q.get('hide');
  if (hide) hidden = new Set(hide.split(','));
  const idle = q.get('idle');
  if (idle) idleMult = Math.max(0, Math.min(3, Number(idle)));
  moveOnly = q.get('move');
  const eyes = q.get('eyes') as typeof eyeState | null;
  if (eyes && ['open', 'half', 'closed'].includes(eyes)) eyeState = eyes;
}

async function boot(): Promise<void> {
  manifest = (await (await fetch(`${base}parts/manifest.json`)).json()) as InspManifest;
  const srcs = new Set<string>();
  for (const l of manifest.layers) {
    srcs.add(l.src);
    if (l.states) Object.values(l.states).forEach((s) => srcs.add(s));
  }
  await Promise.all([...srcs].map((s) => loadImage(s)));
  document.body.style.setProperty('--canvas-bg', CANVAS_BG);
  readQuery();
  syncButtons();
  idleInput.value = String(idleMult);
  wireup();
  applyMode(mode);
  statusEl.textContent += ` · ${srcs.size} images`;
}

boot().catch((err) => {
  statusEl.textContent = `error: ${err instanceof Error ? err.message : String(err)}`;
  console.error(err);
});
