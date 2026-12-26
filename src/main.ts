import './style.css';
import './studio.css';
import './motion-studio.css';
import { stateAt, type Action, type ActionState } from '../engine/action';
import { ArtworkError, type Artwork } from '../engine/artwork';
import { createBlink } from '../engine/blink';
import { sceneStage, type Loaded, type SceneDef } from '../engine/library';
import { loadPack } from '../engine/pack';
import { IdleScene } from '../engine/renderer';
import { secondaryMode } from '../engine/secondary';
import { loadSelected, openSelectedLibrary, selectIdle } from './package-selection';

type Place = SceneDef['place'];
type Composition = { character: string; background: string | null; place: Place };
type Show = Pick<Loaded, 'artwork' | 'action' | 'moves' | 'view' | 'place'> & Partial<Pick<Loaded, 'canvas'>>;

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const wrap = $('stage-wrap'), frame = $('frame'), fallback = $('fallback'), message = $('message');
const size = $<HTMLInputElement>('size'), strength = $<HTMLInputElement>('strength'), time = $<HTMLInputElement>('time');
const bones = $<HTMLInputElement>('bones'), split = $<HTMLInputElement>('split'), compare = $<HTMLInputElement>('compare');
const reference = $<HTMLImageElement>('reference'), file = $<HTMLInputElement>('file');
const params = new URLSearchParams(location.search);
const FRAME = 1 / 60;

let library: Awaited<ReturnType<typeof openSelectedLibrary>>;
let scenes: SceneDef[] = [];
let scene: IdleScene;
let blink: ReturnType<typeof createBlink>;
let shown: Show;
/** What is on the stage. Unset for an opened zip and for old links that show a character without a place. */
let now: Composition | undefined;
let home: Place | undefined;
let request = 0;
let tab: 'view' | 'make' = 'view';

/** The chosen action, or undefined for the idle loop. */
let chosen: Action | undefined;
let wanted = false;
/** 제작 repeats this part of the action. */
let segment: ActionState | 'all' = 'all', rest = 0;

// ---------- small helpers ----------
function say(text: string, error = false): void {
  message.textContent = text;
  message.classList.toggle('is-error', error);
}
function button(text: string, className: string, run: () => void): HTMLButtonElement {
  const element = document.createElement('button');
  element.type = 'button';
  element.className = className;
  element.textContent = text;
  element.addEventListener('click', run);
  return element;
}
const press = (element: Element, on: boolean) => element.setAttribute('aria-pressed', String(on));
const fill = (input: HTMLInputElement) =>
  input.style.setProperty('--fill', `${(Number(input.value) - Number(input.min)) / (Number(input.max) - Number(input.min)) * 100}%`);
async function copy(text: string, done: string): Promise<void> {
  try {
    await navigator.clipboard.writeText(text);
    say(done);
  } catch {
    say(text);
  }
}

// ---------- what is on the stage ----------
const samePlace = (a: Place, b: Place) => a.x === b.x && a.y === b.y && a.scale === b.scale;
const sceneOf = (c: Composition) =>
  scenes.find(s => s.character === c.character && s.background === c.background && samePlace(s.place, c.place));

/** The character's outline on its own canvas: [left, top, right, bottom]. */
function outline(): [number, number, number, number] {
  const rects = shown.artwork.manifest.layers.filter(layer => !layer.backdrop).map(layer => layer.rect);
  return [Math.min(...rects.map(r => r[0])), Math.min(...rects.map(r => r[1])),
    Math.max(...rects.map(r => r[0] + r[2])), Math.max(...rects.map(r => r[1] + r[3]))];
}

/** Moves the character, always leaving some of her on the stage. */
function setPlace(next: Place): void {
  const { place } = shown;
  if (!place || !now) return;
  const [left, top, right, bottom] = outline(), keep = 150;
  const limit = (value: number, near: number, far: number, length: number) =>
    Math.round(Math.min(length - keep - near * next.scale, Math.max(keep - far * next.scale, value)));
  place.scale = next.scale;
  place.x = limit(next.x, left, right, sceneStage.w);
  place.y = limit(next.y, top, bottom, sceneStage.h);
  now.place = { x: place.x, y: place.y, scale: place.scale };
  syncPlace();
}

/** Grows and shrinks from the top of the head, so the face stays where it is. */
function setScale(scale: number): void {
  if (!shown.place) return;
  const [left, top, right] = outline(), middle = (left + right) / 2, { x, y, scale: old } = shown.place;
  setPlace({ scale, x: x + middle * (old - scale), y: y + top * (old - scale) });
}

function syncPlace(): void {
  const { place } = shown, movable = Boolean(place && now);
  $('place-tools').hidden = !movable;
  frame.classList.toggle('can-move', movable);
  if (place) {
    size.value = String(Math.round(place.scale * 100));
    $('size-out').textContent = `${Math.round(place.scale * 100)}%`;
    fill(size);
  }
  $('numbers').textContent = now ? `x ${now.place.x} · y ${now.place.y} · 크기 ${now.place.scale}` : '조합이 아닌 화면입니다';
  $<HTMLButtonElement>('json').hidden = !now;
  $('link').hidden = !now;
  const current = now && sceneOf(now);
  for (const element of $('scenes').children) press(element, (element as HTMLElement).dataset.id === current?.id);
  for (const element of $('characters').children) press(element, (element as HTMLElement).dataset.id === now?.character);
  for (const element of $('backgrounds').children) press(element, Boolean(now) && (element as HTMLElement).dataset.id === (now!.background ?? ''));
  placeReference();
}

function address(): URL {
  const url = new URL(location.pathname, location.origin);
  const source = params.get('package');
  if (source) url.searchParams.set('package', source);
  if (now) {
    const known = sceneOf(now);
    if (known) {
      if (known.id !== scenes[0].id) url.searchParams.set('scene', known.id);
    } else {
      url.searchParams.set('character', now.character);
      url.searchParams.set('background', now.background ?? 'none');
      url.searchParams.set('at', [now.place.x, now.place.y, now.place.scale].join(','));
    }
  }
  if (tab === 'make') url.searchParams.set('tab', 'make');
  return url;
}
/** The address always opens what is on screen. Old links keep theirs until something is changed. */
const remember = () => { if (now) history.replaceState(null, '', address()); };

// ---------- showing it ----------
function show(next: Show, options: Partial<Parameters<typeof IdleScene.create>[2]> = {}, level?: number): void {
  const old = $<HTMLCanvasElement>('stage'), first = !scene;
  // A canvas stays bound to its first WebGL context, so each scene after the first gets a fresh one.
  const canvas = first ? old : old.cloneNode() as HTMLCanvasElement;
  const made = IdleScene.create(canvas, next.artwork, { gesture: false, expressive: false, action: next.action, moves: next.moves, ...options });
  if (!first) {
    scene.dispose();
    old.replaceWith(canvas);
  }
  const speed = first ? 1 : scene.speed, kept = first ? level ?? 1 : scene.breath;
  scene = made;
  shown = next;
  scene.speed = speed;
  scene.breath = scene.hair = kept;
  scene.view = next.view;
  const { stage } = next.artwork.manifest;
  frame.classList.toggle('is-free', Boolean(next.view) || stage.w !== sceneStage.w || stage.h !== sceneStage.h);
  if (next.action) scene.actionTime = 0;
  blink = createBlink(scene, next.artwork.manifest.rig.blink);
  chosen = undefined;
  wanted = false;
  segment = 'all';
  reference.hidden = true;
  reference.removeAttribute('src');
  scene.onFrame = t => { advance(); blink.update(t); syncTime(); };
  fallback.hidden = true;
  listMoves();
  syncStrength();
  syncPlace();
  applyView();
  scene.start();
}

function fail(error: unknown): void {
  if (!(error instanceof ArtworkError)) console.error(error);
  const text = error instanceof ArtworkError ? error.message
    : String(error).includes('webgl2') ? '이 브라우저에서는 WebGL2를 사용할 수 없어 캐릭터를 표시하지 못합니다.' : String(error);
  if (scene) say(`열지 못했습니다. ${text}`, true);
  else {
    fallback.textContent = text;
    fallback.hidden = false;
  }
}

/** Loads something, unless a newer request has come in meanwhile. */
async function open(read: () => Promise<() => void>): Promise<void> {
  const mine = ++request;
  say('');
  try {
    const apply = await read();
    if (mine === request) apply();
  } catch (error) {
    if (mine === request) fail(error);
  }
}

const compose = (next: Composition, start = next.place) => open(async () => {
  const loaded = await library.load({ character: next.character, background: next.background, place: { ...next.place } });
  return () => {
    now = { ...next, place: { ...next.place } };
    home = { ...start };
    show(loaded);
    remember();
  };
});

/** Where a character starts: as in an example with her, else filling the stage. */
async function startPlace(character: string, background: string | null): Promise<Place> {
  const known = scenes.find(s => s.character === character && s.background === background) ?? scenes.find(s => s.character === character);
  if (known) return known.place;
  const { canvas } = await library.load({ character, background: null, actions: [] });
  const scale = Math.min(1.25, Math.max(0.35, Math.round(Math.min(sceneStage.w / canvas.w, sceneStage.h / canvas.h) * 100) / 100));
  return { scale, x: Math.round((sceneStage.w - canvas.w * scale) / 2), y: Math.round((sceneStage.h - canvas.h * scale) / 2) };
}

function buildLists(): void {
  $('scenes').replaceChildren(...scenes.map(def => {
    const row = button(def.label, '', () => void compose(def));
    row.dataset.id = def.id;
    return row;
  }));
  $('characters').replaceChildren(...library.index.characters.filter(item => !item.legacy).map(item => {
    const row = button(item.label, '', () => void startPlace(item.id, now?.background ?? null)
      .then(place => compose({ character: item.id, background: now?.background ?? null, place })).catch(fail));
    row.dataset.id = item.id;
    return row;
  }));
  const pick = async (background: string | null) => {
    const character = now?.character ?? scenes[0].character;
    await compose({ character, background, place: now?.place ?? await startPlace(character, background) }, home);
  };
  $('backgrounds').replaceChildren(...[...library.index.backgrounds.filter(item => !item.legacy), { id: '', label: '없음' }].map(item => {
    const chip = button(item.label, 'ms-chip', () => void pick(item.id || null).catch(fail));
    chip.dataset.id = item.id;
    return chip;
  }));
}

// ---------- playing ----------
function choose(action?: Action): void {
  chosen = action;
  wanted = Boolean(action);
  segment = 'all';
  rest = 0;
  // An action that is running returns to the loop first; a paused one is dropped.
  if (scene.paused) {
    scene.move = null;
    scene.paused = false;
  }
  syncMoves();
}

/** Once per frame, before drawing: starts, repeats and ends the chosen action. */
function advance(): void {
  if (scene.paused || !scene.action) return;
  if (tab === 'make' && chosen) {
    const [from, to] = range();
    if (scene.move && scene.move.action === chosen) {
      if (segment !== 'all' && (scene.move.time >= to || scene.move.time < from)) scene.move = { action: chosen, time: from };
      rest = scene.time + 0.7 * scene.speed;
    } else if (!scene.move && (segment !== 'all' || wanted || scene.time >= rest)) {
      scene.move = { action: chosen, time: from };
    }
    wanted = false;
  } else if (!scene.move && wanted && chosen) {
    wanted = !scene.play(chosen.def.id);
  } else if (!scene.move && chosen) {
    chosen = undefined;
    syncMoves();
  }
}

/** Start and end of the repeated part, in the action's seconds. */
function range(): [number, number] {
  const { duration, states } = chosen!.def;
  if (segment === 'all' || !states) return [0, duration];
  const from = segment === 'T1' ? 0 : segment === 'T2' ? states.T1 : states.T1 + states.T2;
  return [from, from + states[segment]];
}

function listMoves(): void {
  const items: [string, Action | undefined][] = [['Idle', undefined], ...shown.moves.map((move): [string, Action] => [move.def.label, move])];
  $('moves').replaceChildren(...items.map(([label, action]) => {
    const chip = button(label, 'ms-chip', () => choose(action));
    chip.dataset.id = action?.def.id ?? '';
    return chip;
  }));
  $('moves').hidden = !shown.moves.length;
  syncMoves();
}

function syncMoves(): void {
  for (const chip of $('moves').children) press(chip, (chip as HTMLElement).dataset.id === (chosen?.def.id ?? ''));
  const clip = chosen ?? shown.action;
  $('timeline').hidden = !clip;
  if (!clip) return;
  time.max = String(clip.def.duration);
  const states = chosen?.def.states, segments = $('segments');
  segments.hidden = !states;
  if (!states) return;
  segments.style.gridTemplateColumns = `auto ${Object.values(states).map(seconds => `minmax(3.4em, ${seconds}fr)`).join(' ')}`;
  const names = { all: '전체', T1: 'T1', T2: 'T2', T1R: 'T1′' };
  segments.replaceChildren(...(Object.keys(names) as (keyof typeof names)[]).map(name => {
    const chip = button(names[name], 'ms-chip', () => {
      segment = name;
      if (chosen) scene.move = { action: chosen, time: range()[0] };
      scene.paused = false;
      for (const other of segments.children) press(other, other === chip);
    });
    press(chip, name === segment);
    return chip;
  }));
}

function seek(at: number): void {
  const clip = chosen ?? shown.action;
  if (!clip) return;
  scene.paused = true;
  wanted = false;
  const value = Math.min(clip.def.duration - 1e-4, Math.max(0, at));
  if (chosen) scene.move = { action: chosen, time: value };
  else scene.actionTime = value;
}
const position = () => chosen ? scene.move?.time ?? 0 : scene.actionTime ?? 0;

function syncTime(): void {
  const playing = !scene.paused, play = $('play');
  if (play.classList.contains('is-playing') !== playing) {
    play.classList.toggle('is-playing', playing);
    play.setAttribute('aria-label', playing ? '일시정지' : '재생');
  }
  if (tab !== 'make') return;
  const at = position(), state = chosen && scene.move ? stateAt(chosen.def, at) : null;
  time.value = String(at);
  fill(time);
  $('time-out').textContent = `${chosen ? `${(state?.state ?? 'T0').replace('R', '′')} · ` : ''}${Math.floor((state?.time ?? at) * 60 + 1e-3)}프레임 · ${at.toFixed(2)}초`;
  listParts();
}

function setPlaying(playing: boolean): void { scene.paused = !playing; }

// ---------- 제작 ----------
const partNames = () => [...new Set([...scene.drawn, ...scene.hidden])];
let listed = '';
function listParts(): void {
  const names = partNames().reverse(), key = names.join();
  if (key === listed || $('parts').contains(document.activeElement) && !scene.paused) return;
  listed = key;
  $('parts').replaceChildren(...names.map(name => {
    const label = document.createElement('label'), box = document.createElement('input');
    box.type = 'checkbox';
    box.checked = !scene.hidden.has(name);
    box.addEventListener('change', () => {
      if (box.checked) scene.hidden.delete(name);
      else scene.hidden.add(name);
      $('show-all').hidden = !scene.hidden.size;
    });
    label.append(box, name);
    return label;
  }));
  $('show-all').hidden = !scene.hidden.size;
}

function placeReference(): void {
  const { place, canvas } = shown;
  $('compare').closest('label')!.hidden = !place || !canvas;
  reference.hidden = !compare.checked || tab !== 'make' || !place || !canvas;
  if (reference.hidden || !place || !canvas) return;
  if (!reference.getAttribute('src')) reference.src = library.resolve(shown.artwork.manifest.reference);
  const zoom = frame.clientWidth / sceneStage.w;
  Object.assign(reference.style, { left: `${place.x * zoom}px`, top: `${place.y * zoom}px`, width: `${canvas.w * place.scale * zoom}px` });
}

function applyView(): void {
  if (!scene) return;
  const make = tab === 'make', names = scene.parts, { width, height } = frame.getBoundingClientRect(), cells = $('cells');
  const cell = (columns: number) => Math.min(width / columns, height / Math.ceil(names.length / columns));
  const columns = names.map((_, i) => i + 1).reduce((best, n) => cell(n) >= cell(best) ? n : best, 1);
  scene.skeleton = make && bones.checked;
  scene.partColumns = make && split.checked ? columns : null;
  cells.hidden = !scene.partColumns;
  cells.style.gridTemplateColumns = `repeat(${columns}, 1fr)`;
  cells.replaceChildren(...names.map(name => Object.assign(document.createElement('span'), { textContent: name })));
  if (!make) {
    scene.hidden.clear();
    listed = '';
    scene.speed = 1;
  }
  for (const chip of $('speeds').children) press(chip, Number((chip as HTMLElement).dataset.speed) === scene.speed);
  placeReference();
  scene.resize();
}

function setTab(next: typeof tab): void {
  tab = next;
  document.body.dataset.tab = next;
  for (const element of document.querySelectorAll<HTMLElement>('.ms-tabs button')) press(element, element.dataset.tab === next);
  if (!scene) return;
  applyView();
  remember();
}

// ---------- controls ----------
function syncStrength(): void {
  strength.value = String(Math.round(scene.breath * 100));
  $('strength-out').textContent = `${strength.value}%`;
  fill(strength);
}
function sceneJson(): SceneDef {
  if (!now) throw new ArtworkError('nothing composed');
  const known = sceneOf(now);
  return { format: 'hd2-scene/1', id: known?.id ?? 'new-scene', label: known?.label ?? '새 조합',
    background: now.background, character: now.character, place: { ...now.place } };
}

for (const element of document.querySelectorAll<HTMLElement>('.ms-tabs button')) {
  element.addEventListener('click', () => setTab(element.dataset.tab as typeof tab));
}
size.addEventListener('input', () => setScale(Number(size.value) / 100));
size.addEventListener('change', remember);
$('reset').addEventListener('click', () => { if (home) setPlace(home); remember(); });
strength.addEventListener('input', () => { scene.breath = scene.hair = Number(strength.value) / 100; syncStrength(); });
$('link').addEventListener('click', () => void copy(address().href, '링크를 복사했습니다.'));
$('json').addEventListener('click', () => void copy(`${JSON.stringify(sceneJson(), null, 2)}\n`, '조합 JSON을 복사했습니다.'));
for (const box of [bones, split, compare]) box.addEventListener('change', applyView);
$('show-all').addEventListener('click', () => { scene.hidden.clear(); listed = ''; listParts(); });
$('play').addEventListener('click', () => { if (scene) setPlaying(scene.paused); });
time.addEventListener('input', () => seek(Number(time.value)));
$('back').addEventListener('click', () => seek(position() - FRAME));
$('forward').addEventListener('click', () => seek(position() + FRAME));
$('speeds').append(...[1, 0.25, 0.1].map(speed => {
  const chip = button(`${speed}배속`, 'ms-chip', () => { scene.speed = speed; applyView(); });
  chip.dataset.speed = String(speed);
  return chip;
}));
$('more').addEventListener('click', () => {
  $('more').setAttribute('aria-expanded', String(document.body.classList.toggle('is-open')));
});
wrap.addEventListener('pointerdown', () => {
  document.body.classList.remove('is-open');
  $('more').setAttribute('aria-expanded', 'false');
});

file.addEventListener('change', () => {
  const picked = file.files?.[0];
  file.value = '';
  if (picked) void open(async () => {
    const pack = await loadPack(await picked.arrayBuffer(), () => loadSelected({ character: 'hyangdani-bar', background: undefined }).then(loaded => loaded.artwork));
    const { artwork } = selectIdle(pack.artwork as Artwork, new URLSearchParams());
    return () => {
      now = undefined;
      show({ artwork, action: pack.actions[0], moves: [] });
      say(`${picked.name}을 열었습니다.`);
    };
  });
});

// Drag moves the character. A tap plays her first action.
let drag: { x: number; y: number; from?: Place; moved: boolean } | undefined;
frame.addEventListener('pointerdown', event => {
  if (!scene || event.button) return;
  drag = { x: event.clientX, y: event.clientY, from: shown.place && now && { ...now.place }, moved: false };
  frame.setPointerCapture(event.pointerId);
});
frame.addEventListener('pointermove', event => {
  if (!drag) return;
  const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
  if (!drag.moved && Math.hypot(dx, dy) < 6) return;
  drag.moved = true;
  if (!drag.from) return;
  frame.classList.add('is-moving');
  const zoom = frame.clientWidth / sceneStage.w;
  setPlace({ ...drag.from, x: drag.from.x + dx / zoom, y: drag.from.y + dy / zoom });
});
const drop = (event: PointerEvent) => {
  const last = drag;
  drag = undefined;
  frame.classList.remove('is-moving');
  if (last?.moved) remember();
  else if (last && event.type === 'pointerup' && tab === 'view' && shown.moves[0] && !chosen) choose(shown.moves[0]);
};
frame.addEventListener('pointerup', drop);
frame.addEventListener('pointercancel', drop);
frame.addEventListener('keydown', event => {
  const step = event.shiftKey ? 1 : 10;
  const by = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[event.key];
  if (!by || !now) return;
  event.preventDefault();
  setPlace({ ...now.place, x: now.place.x + by[0], y: now.place.y + by[1] });
  remember();
});
window.addEventListener('keydown', event => {
  if (event.code !== 'Space' || !scene || (event.target as Element).closest('button, input, a, label')) return;
  event.preventDefault();
  setPlaying(scene.paused);
});

// ---------- start ----------
/** Addresses from before the scenes: a character, a view or one of the old experiments. */
const oldLink = !params.has('at') && ['character', 'motion', 'background', 'placement', 'view', 'idle', 'gesture', 'expressive', 'articulation', 'gateb', 'range', 'spring']
  .some(name => params.has(name));

async function showOldLink(): Promise<void> {
  const loaded = await loadSelected();
  const { artwork, strength: level } = selectIdle(loaded.artwork, params);
  const trial = params.get('articulation');
  const { stage } = artwork.manifest;
  if (loaded.place && stage.w === sceneStage.w && stage.h === sceneStage.h) {
    const { x, y, scale } = loaded.place;
    now = { character: loaded.character.id, background: params.get('background') ?? 'bar', place: { x, y, scale } };
    home = { x, y, scale };
  }
  show({ ...loaded, artwork }, {
    gesture: params.get('gesture') === '1',
    expressive: params.get('expressive') === '1',
    trial: trial === 'head' || trial === 'arm' || trial === 'both' ? trial : undefined,
    range: params.has('range') ? Number(params.get('range')) : undefined,
    // The natural idle is the whole combined loop; ?gateb still isolates one motion.
    secondary: secondaryMode(params.get('gateb') ?? (params.get('idle') === 'natural' ? 'combined' : null)),
    spring: params.get('spring') ?? undefined,
  }, level);
}

async function showComposition(): Promise<void> {
  const at = params.get('at')?.split(',').map(Number);
  if (at) {
    if (at.length !== 3 || !at.every(Number.isFinite)) throw new ArtworkError('at must be x,y,scale');
    const character = params.get('character') ?? scenes[0].character, background = params.get('background');
    const place = { x: at[0], y: at[1], scale: at[2] };
    return compose({ character, background: background === 'none' ? null : background ?? scenes[0].background, place }, await startPlace(character, background));
  }
  const id = params.get('scene'), found = id ? scenes.find(item => item.id === id) : scenes[0];
  if (!found) throw new ArtworkError(id ? `scene ${id} is not in index.json` : 'this library has no scenes');
  return compose(found);
}

async function init(): Promise<void> {
  setTab(params.get('tab') === 'make' ? 'make' : 'view');
  try {
    library = await openSelectedLibrary();
    scenes = await Promise.all((library.index.scenes ?? []).map(item => library.scene(item.id)));
    if (scenes.length) buildLists();
    await (oldLink || !scenes.length ? showOldLink() : showComposition());
  } catch (error) {
    fail(error);
  }
  if (!scene) return;
  const fit = () => { scene.resize(); applyView(); };
  new ResizeObserver(fit).observe(frame);
  window.addEventListener('orientationchange', fit);

  // ----------------- test and agent hooks: docs/standard/studio.md -----------------
  const pct = (arr: number[], p: number): number => {
    if (arr.length === 0) return 0;
    const s = [...arr].sort((a, b) => a - b);
    return s[Math.min(s.length - 1, Math.floor((p / 100) * s.length))];
  };
  (window as unknown as Record<string, unknown>).__pkpilot = {
    ready: true,
    get scene() { return scene; },
    /** The scene file for what is on the stage. */
    get composition() { return sceneJson(); },
    compose: (next: Composition) => compose(next),
    place: (next: Place) => { setPlace(next); remember(); },
    tab: setTab,
    /** Stops at a second of an action, or of the idle loop when no id is given. */
    seek: (at: number, id?: string) => {
      const action = id === undefined ? undefined : shown.moves.find(move => move.def.id === id);
      if (id !== undefined && !action) throw new ArtworkError(`unknown action ${id}`);
      chosen = action;
      if (!action) scene.move = null;
      syncMoves();
      seek(at);
    },
    play: () => setPlaying(true),
    pause: () => setPlaying(false),
    blink: (...a: []) => blink.trigger(...a),
    holdEye: (...a: Parameters<typeof blink.hold>) => blink.hold(...a),
    reset: () => {
      scene.frames = [];
      scene.drawMs = [];
    },
    /** capture helpers: put the whole animation back to a deterministic state at t=0 */
    captureReset: () => {
      scene.paused = true;
      scene.time = 0;
      if (scene.action) scene.actionTime = 0;
      blink.reset();
    },
    setTime: (t: number) => {
      scene.time = t;
      if (scene.action) scene.actionTime = t % scene.action.def.duration;
      blink.update(t, true);
      scene.draw();
    },
    set: (o: { breath?: number; hair?: number }) => {
      if (o.breath !== undefined) scene.breath = o.breath;
      if (o.hair !== undefined) scene.hair = o.hair;
    },
    setBlink: (...a: Parameters<typeof blink.configure>) => blink.configure(...a),
    stats: () => {
      const f = scene.frames.filter((v) => v > 0);
      const d = scene.drawMs;
      return {
        samples: f.length,
        avgFrameMs: f.reduce((a, b) => a + b, 0) / Math.max(1, f.length),
        p95FrameMs: pct(f, 95),
        p99FrameMs: pct(f, 99),
        avgDrawMs: d.reduce((a, b) => a + b, 0) / Math.max(1, d.length),
        p95DrawMs: pct(d, 95),
        firstFrameMs: scene.firstFrameMs,
        dpr: window.devicePixelRatio,
        buffer: [scene.canvas.width, scene.canvas.height],
      };
    },
  };
}

void init();
