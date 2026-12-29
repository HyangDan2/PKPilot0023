import './style.css';
import './studio.css';
import './motion-studio.css';
import { stateAt, type Action, type ActionState } from '../engine/action';
import { ArtworkError, type Artwork } from '../engine/artwork';
import { createBlink } from '../engine/blink';
import { sceneStage, type Loaded, type PoseInfo, type SceneDef } from '../engine/library';
import { loadPack } from '../engine/pack';
import { IdleScene } from '../engine/renderer';
import { secondaryMode } from '../engine/secondary';
import { loadSelected, openSelectedLibrary, selectIdle } from './package-selection';

type Place = SceneDef['place'];
/** `pose` is a folder of the character: a motion that stands alone, or an action of the default motion. */
type Composition = { character: string; background: string | null; place: Place; pose?: string };
type Show = Pick<Loaded, 'artwork' | 'action' | 'moves' | 'view' | 'place'> & Partial<Pick<Loaded, 'canvas'>>;

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const wrap = $('stage-wrap'), frame = $('frame'), fallback = $('fallback'), message = $('message');
const size = $<HTMLInputElement>('size'), strength = $<HTMLInputElement>('strength'), time = $<HTMLInputElement>('time');
/** 제작's overlays, by button id. */
const over = { bones: false, split: false, compare: false };
const reference = $<HTMLImageElement>('reference'), file = $<HTMLInputElement>('file');
const params = new URLSearchParams(location.search);
const FRAME = 1 / 60;
const LEAST = 0.35, MOST = 2.5, REST = 0.7;
/** Common part names, for the labels a person reads. Others keep their file name. */
const partLabels: Record<string, string> = {
  shadow: '그림자', leg_left: '왼다리', leg_right: '오른다리', torso: '몸통', skirt: '치마', arm_left: '왼팔', arm_right: '오른팔',
  arm_right_front: '오른팔 앞', sleeve_left: '왼소매', sleeve_right: '오른소매', headphone_band: '헤드폰 띠', headphone_cups: '헤드폰',
  head: '머리', hair_back: '뒷머리', eyes: '눈', eyes_open: '눈', mouth: '입', hair_side: '옆머리', hair_front: '앞머리',
};

let library: Awaited<ReturnType<typeof openSelectedLibrary>>;
let scenes: SceneDef[] = [];
let scene: IdleScene;
let blink: ReturnType<typeof createBlink>;
let shown: Show;
/** What is on the stage. Unset for an opened zip and for old links that show a character without a place. */
let now: Composition | undefined;
let home: Place | undefined;
/** Where she stood before stepping back for a pose that needs the whole body. */
let closeUp: { from: Place; to: Place } | undefined;
let request = 0;
let tab: 'view' | 'make' = 'view';

/** The chosen action, or undefined for the idle loop. */
let chosen: Action | undefined;
let wanted = false;
/** 제작 repeats this part of the action. */
let segment: ActionState | 'all' = 'all', rest = 0;
/** T0 comes before and after an action; this says which one is on screen. */
let ended = false;

// ---------- small helpers ----------
let quiet = 0;
function say(text: string, error = false): void {
  clearTimeout(quiet);
  if (text && !error) quiet = window.setTimeout(() => say(''), 4000);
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
  const limit = (value: number, near: number, far: number, length: number, hidden = 0) =>
    Math.round(Math.min(length - hidden - keep - near * next.scale, Math.max(hidden + keep - far * next.scale, value)));
  // A narrow screen cuts both sides of the stage off.
  const hidden = Math.max(0, (frame.clientWidth - wrap.clientWidth) / 2 / frame.clientWidth * sceneStage.w);
  place.scale = Math.round(next.scale * 1000) / 1000;
  place.x = limit(next.x, left, right, sceneStage.w, hidden);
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
  $('who').textContent = library?.index.characters.find(item => item.id === now?.character)?.label ?? '캐릭터';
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
  if (now?.pose) url.searchParams.set('pose', now.pose);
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
  ended = false;
  reference.hidden = true;
  reference.removeAttribute('src');
  scene.onFrame = t => { advance(); blink.update(t); syncTime(); };
  fallback.hidden = true;
  listPoses();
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

const infoOf = (character?: string) => library?.index.characters.find(item => item.id === character);
/** Everything a character can do, as the build found it in her folders. */
const posesOf = (character?: string): PoseInfo[] => infoOf(character)?.poses ?? [];

/** Loads only what the pose needs, so any number of poses can wait in the list. */
const compose = (next: Composition, start = next.place) => open(async () => {
  const known = infoOf(next.character), pose = posesOf(next.character).find(item => item.id === next.pose);
  if (next.pose && !pose) throw new ArtworkError(`${next.character} has no pose ${next.pose}`);
  const action = pose?.kind === 'action' ? pose.id : undefined, listed = known?.actions ?? [];
  const loaded = await library.load({ character: next.character, background: next.background, place: { ...next.place },
    motion: action ? undefined : pose?.id, actions: action && !listed.includes(action) ? [...listed, action] : undefined });
  return () => {
    now = { character: next.character, background: next.background, place: { ...next.place }, ...(pose && pose.id !== known?.defaultMotion ? { pose: pose.id } : {}) };
    home = { ...start };
    show(loaded);
    if (action) choose(shown.moves.find(move => move.def.id === action));
    else stepBack(Boolean(now.pose));
    remember();
  };
});

/** The pose on the stage: an action, the motion of its own, or the default motion. */
const current = () => now?.pose ?? infoOf(now?.character)?.defaultMotion ?? '';
let last = '';
function pick(id: string): void {
  last = id;
  const pose = posesOf(now?.character).find(item => item.id === id);
  const action = shown.moves.find(move => move.def.id === id), base = infoOf(now?.character)?.defaultMotion;
  const atBase = !now?.pose || posesOf(now.character).find(item => item.id === now!.pose)?.kind === 'action';
  if (now && pose && !(atBase && (action || id === base))) return void compose({ ...now, pose: id }, home);
  if (now) {
    if (action) now.pose = id;
    else delete now.pose;
  }
  choose(action);
  remember();
}
/** The next pose in the list, or the one before. */
function turn(by: number): void {
  const ids = posesOf(now?.character).map(pose => pose.id);
  // An action has returned to the loop by now, but the arrows go on from it.
  const from = ids.indexOf(ids.includes(last) && current() === infoOf(now?.character)?.defaultMotion ? last : current());
  if (ids.length) pick(ids[(from + by + ids.length) % ids.length]);
}

/** A pose of the whole body steps back until all of it shows above the controls. The next close pose comes forward again. */
function stepBack(whole: boolean): void {
  if (!shown.place || !shown.canvas) return;
  const { w, h } = shown.canvas, scale = 1000 / h;
  if (whole && shown.place.scale > scale + 0.001) {
    const from = { ...shown.place };
    setPlace({ scale, x: (sceneStage.w - w * scale) / 2, y: 170 });
    closeUp = { from, to: { ...shown.place } };
  } else if (!whole && closeUp) {
    if (samePlace(closeUp.to, shown.place)) setPlace(closeUp.from);
    closeUp = undefined;
  }
}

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
    const row = button(def.label, '', () => { closeMenus(); void compose({ character: def.character, background: def.background, place: def.place }); });
    row.dataset.id = def.id;
    return row;
  }));
  $('characters').replaceChildren(...library.index.characters.filter(item => !item.legacy).map(item => {
    const row = button(item.label, '', () => {
      closeMenus();
      void startPlace(item.id, now?.background ?? null)
        .then(place => compose({ character: item.id, background: now?.background ?? null, place })).catch(fail);
    });
    row.dataset.id = item.id;
    return row;
  }));
  const pickBackground = async (background: string | null) => {
    const character = now?.character ?? scenes[0].character;
    await compose({ character, background, place: now?.place ?? await startPlace(character, background), pose: now?.pose }, home);
  };
  $('backgrounds').replaceChildren(...[...library.index.backgrounds.filter(item => !item.legacy), { id: '', label: '없음' }].map(item => {
    const chip = button(item.label, 'ms-chip', () => void pickBackground(item.id || null).catch(fail));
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
  ended = false;
  // An action that is running returns to the loop first. A paused one is dropped, and 제작 never waits.
  if (scene.paused || tab === 'make') {
    scene.move = null;
    scene.paused = false;
  }
  // An action with windows moves the whole body.
  stepBack(Boolean(action?.def.windows));
  syncMoves();
}

/** Once per frame, before drawing: starts, repeats and ends the chosen action. */
function advance(): void {
  if (scene.paused || !scene.action) return;
  if (tab === 'make' && chosen) {
    const [from, to] = range();
    if (scene.move && scene.move.action === chosen) {
      if (segment !== 'all' && (scene.move.time >= to || scene.move.time < from)) scene.move = { action: chosen, time: from };
      rest = scene.time + REST * scene.speed;
      ended = true;
    } else if (!scene.move && (segment !== 'all' || wanted || scene.time >= rest)) {
      scene.move = { action: chosen, time: from };
    }
    wanted = false;
  } else if (!scene.move && wanted && chosen) {
    wanted = !scene.play(chosen.def.id);
  } else if (!scene.move && chosen) {
    chosen = undefined;
    // In 보기 the action has played once and she is back in the loop.
    if (now) delete now.pose;
    remember();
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

/** The list of poses, under the headings their files give. */
function listPoses(): void {
  // An old link or an opened zip has only what came with it.
  const poses = now ? posesOf(now.character) : [{ id: '', kind: 'motion' as const, label: shown.action?.def.label ?? 'Idle' },
    ...shown.moves.map((move): PoseInfo => ({ id: move.def.id, kind: 'action', label: move.def.label }))];
  const groups = new Map<string, PoseInfo[]>();
  for (const pose of poses) groups.set(pose.group ?? '', [...groups.get(pose.group ?? '') ?? [], pose]);
  $('poses').replaceChildren(...[...groups].map(([name, items]) => {
    const group = document.createElement('div'), chips = document.createElement('div');
    group.append(Object.assign(document.createElement('h2'), { textContent: name || '기본' }), chips);
    chips.className = 'ms-chips';
    chips.append(...items.map(pose => {
      const chip = button(pose.label, 'ms-chip', () => pick(pose.id));
      chip.dataset.id = pose.id;
      return chip;
    }));
    return group;
  }));
  $('moves').hidden = poses.length < 2;
  for (const id of ['previous', 'next']) $(id).hidden = !now;
  syncMoves();
}

/** The strip: T0, the action's states as long as they last, and T0 again. */
let strip: { name: string; seconds: number; share: number }[] = [];
function syncMoves(): void {
  const chips = [...$('poses').querySelectorAll<HTMLElement>('.ms-chip')], id = chosen?.def.id ?? (now ? current() : '');
  for (const chip of chips) press(chip, chip.dataset.id === id);
  $('pose-name').textContent = chips.find(chip => chip.dataset.id === id)?.textContent ?? '';
  $('pose-count').textContent = `${chips.findIndex(chip => chip.dataset.id === id) + 1}/${chips.length}`;
  const clip = chosen ?? shown.action, states = chosen?.def.states;
  $('strip').hidden = !clip;
  for (const id of ['back', 'forward']) $<HTMLButtonElement>(id).disabled = !clip;
  $<HTMLButtonElement>('loop').disabled = !states;
  press($('loop'), segment !== 'all');
  if (!clip) return;
  time.max = String(clip.def.duration);
  if (states) {
    const parts = Object.entries(states), least = 0.13, wide = parts.filter(([, s]) => s / clip.def.duration > least);
    const free = 1 - 2 * 0.1 - (parts.length - wide.length) * least, total = wide.reduce((sum, [, s]) => sum + s, 0);
    strip = [{ name: 'T0', seconds: 0, share: 0.1 },
      ...parts.map(([name, seconds]) => ({ name, seconds, share: seconds / clip.def.duration > least ? free * seconds / total : least })),
      { name: 'T0', seconds: 0, share: 0.1 }];
  } else strip = [{ name: clip.def.label, seconds: clip.def.duration, share: 1 }];
  const segments = $('segments');
  segments.style.gridTemplateColumns = strip.map(part => `minmax(0, ${part.share}fr)`).join(' ');
  segments.replaceChildren(...strip.map(part =>
    Object.assign(document.createElement('span'), { textContent: part.name.replace('R', '′') })));
}

/** Which piece of the strip is playing, and how far through it. */
function onStrip(): [number, number] {
  if (!chosen?.def.states) return [0, position() / Number(time.max)];
  if (!scene.move) {
    if (scene.paused || !ended) return ended ? [strip.length - 1, 0.5] : [0, 0.5];
    // The pause between two rounds is the T0 after one and the T0 before the next.
    const gone = Math.min(1, Math.max(0, 1 - (rest - scene.time) / (REST * scene.speed))) * 2;
    return gone < 1 ? [strip.length - 1, gone] : [0, gone - 1];
  }
  const at = stateAt(chosen.def, scene.move.time);
  if (!at) return [strip.length - 1, 0];
  const index = strip.findIndex(part => part.name === at.state);
  return [index, at.time / strip[index].seconds];
}

/** Stops at a place on the strip, 0 to 1. */
function seekStrip(at: number): void {
  let index = 0, before = 0;
  while (index < strip.length - 1 && at >= strip[index].share) {
    at -= strip[index].share;
    before += strip[index++].seconds;
  }
  const { name, seconds, share } = strip[index];
  if (name === 'T0' && chosen) park(index > 0);
  else seek(before + Math.min(1, Math.max(0, at / share)) * seconds);
}

/** Stops in T0, before or after the action. */
function park(after: boolean): void {
  scene.paused = true;
  scene.move = null;
  wanted = false;
  ended = after;
  loop('all');
}

function loop(next: typeof segment): void {
  segment = next;
  press($('loop'), next !== 'all');
}

function step(by: number): void {
  const at = position() + by;
  if (chosen?.def.states && at <= 0) park(false);
  else if (chosen?.def.states && at >= chosen.def.duration) park(true);
  else seek(at);
}

function seek(at: number): void {
  const clip = chosen ?? shown.action;
  if (!clip) return;
  scene.paused = true;
  wanted = false;
  const value = Math.min(clip.def.duration - 1e-4, Math.max(0, at));
  if (chosen) {
    scene.move = { action: chosen, time: value };
    if (segment !== 'all') loop(stateAt(chosen.def, value)?.state ?? 'all');
  } else scene.actionTime = value;
}
const position = () => chosen ? scene.move?.time ?? (ended ? chosen.def.duration : 0) : scene.actionTime ?? 0;

function syncTime(): void {
  const playing = !scene.paused, play = $('play');
  if (play.classList.contains('is-playing') !== playing) {
    play.classList.toggle('is-playing', playing);
    play.setAttribute('aria-label', playing ? '일시정지' : '재생');
  }
  if (tab !== 'make') return;
  const at = position(), state = chosen && scene.move ? stateAt(chosen.def, at) : null;
  const [index, part] = strip.length ? onStrip() : [0, 0];
  time.value = String(at);
  time.setAttribute('aria-valuetext', `${strip[index]?.name.replace('R', '′') ?? ''} ${at.toFixed(2)}초`);
  for (const [i, element] of [...$('segments').children].entries()) element.classList.toggle('is-now', i === index);
  $('head').style.left = `${(strip.slice(0, index).reduce((sum, item) => sum + item.share, 0) + part * (strip[index]?.share ?? 0)) * 100}%`;
  $('time-out').textContent = `${Math.floor((state?.time ?? at) * 60 + 1e-3)}프레임 ${at.toFixed(2)}초`;
  listParts();
  if (over.split && scene.parts.join() !== celled) showCells(true);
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
  // A pose without a picture of its own to compare with names one of its layers.
  const { reference: path, layers } = shown.artwork.manifest, own = !layers.some(layer => layer.src === path);
  $('compare').hidden = !place || !canvas || !own;
  reference.hidden = !own || !over.compare || over.split || tab !== 'make' || !place || !canvas;
  if (reference.hidden || !place || !canvas) return;
  if (!reference.getAttribute('src')) reference.src = library.resolve(path);
  const zoom = frame.clientWidth / sceneStage.w;
  Object.assign(reference.style, { left: `${place.x * zoom}px`, top: `${place.y * zoom}px`, width: `${canvas.w * place.scale * zoom}px` });
}

function applyView(): void {
  if (!scene) return;
  const make = tab === 'make';
  // The part grid uses the free part of the screen, so it is measured after the class is set.
  frame.classList.toggle('is-split', make && over.split);
  scene.skeleton = make && over.bones;
  showCells(make && over.split);
  if (!make) {
    scene.hidden.clear();
    listed = '';
    scene.speed = 1;
  }
  for (const [id, on] of Object.entries(over)) press($(id), on);
  $('speed').textContent = `${scene.speed}×`;
  $('speed').setAttribute('aria-label', `재생 속도 ${scene.speed}배`);
  placeReference();
  scene.resize();
}

/** One cell for each part on the screen. An action changes its parts on the way, and the cells with them. */
let celled = '';
function showCells(on: boolean): void {
  const names = on ? scene.parts : [], cells = $('cells');
  celled = names.join();
  cells.hidden = !on;
  if (!on) {
    scene.partColumns = null;
    return;
  }
  const { clientWidth: width, clientHeight: height } = frame;
  const cell = (columns: number) => Math.min(width / columns, height / Math.ceil(names.length / columns));
  const columns = names.map((_, i) => i + 1).reduce((best, n) => cell(n) >= cell(best) ? n : best, 1);
  scene.partColumns = columns;
  // The canvas splits its size evenly, so the cells must too: long names may not widen them.
  cells.style.gridTemplate = `repeat(${Math.ceil(names.length / columns)}, minmax(0, 1fr)) / repeat(${columns}, minmax(0, 1fr))`;
  const own = new Map(scene.move?.action.def.parts?.map(part => [part.name, part.label]));
  cells.replaceChildren(...names.map(name =>
    Object.assign(document.createElement('span'), { textContent: own.get(name) ?? partLabels[name] ?? name, title: name })));
}

// ---------- menus and the sheet ----------
const menus = [...document.querySelectorAll<HTMLDetailsElement>('.ms-menu')];
const closeMenus = () => { for (const menu of menus) menu.open = false; };
function openPanel(name: string): void {
  $('panel').hidden = !name;
  document.body.dataset.panel = name;
  press($('layers'), name === 'parts');
  press($('pose'), name === 'poses');
}

function setTab(next: typeof tab): void {
  tab = next;
  document.body.dataset.tab = next;
  for (const element of document.querySelectorAll<HTMLElement>('.ms-tabs button')) press(element, element.dataset.tab === next);
  if (next === 'view' && document.body.dataset.panel === 'parts') openPanel('');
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
  element.addEventListener('click', () => { closeMenus(); setTab(element.dataset.tab as typeof tab); });
}
size.addEventListener('input', () => setScale(Number(size.value) / 100));
size.addEventListener('change', remember);
$('reset').addEventListener('click', () => { if (home) setPlace(home); remember(); });
strength.addEventListener('input', () => { scene.breath = scene.hair = Number(strength.value) / 100; syncStrength(); });
$('link').addEventListener('click', () => { closeMenus(); void copy(address().href, '링크를 복사했습니다.'); });
$('json').addEventListener('click', () => void copy(`${JSON.stringify(sceneJson(), null, 2)}\n`, '조합 JSON을 복사했습니다.'));
for (const id of Object.keys(over) as (keyof typeof over)[]) {
  $(id).addEventListener('click', () => { over[id] = !over[id]; applyView(); });
}
$('show-all').addEventListener('click', () => { scene.hidden.clear(); listed = ''; listParts(); });
$('play').addEventListener('click', () => { if (scene) setPlaying(scene.paused); });
time.addEventListener('input', () => seek(Number(time.value)));
const scrub = (event: PointerEvent) => {
  const { left, width } = $('segments').getBoundingClientRect();
  seekStrip(Math.min(1, Math.max(0, (event.clientX - left) / width)));
};
$('strip').addEventListener('pointerdown', event => {
  if (event.button) return;
  $('strip').setPointerCapture(event.pointerId);
  scrub(event);
});
$('strip').addEventListener('pointermove', event => { if ($('strip').hasPointerCapture(event.pointerId)) scrub(event); });
$('back').addEventListener('click', () => step(-FRAME));
$('forward').addEventListener('click', () => step(FRAME));
$('loop').addEventListener('click', () => {
  if (!chosen) return;
  const state = scene.move ? stateAt(chosen.def, scene.move.time)?.state ?? 'T1' : ended ? 'T1R' : 'T1';
  loop(segment === 'all' ? state : 'all');
  say(segment === 'all' ? '전체를 반복합니다.' : `${segment.replace('R', '′')} 구간만 반복합니다.`);
});
$('speed').addEventListener('click', () => {
  const speeds = [1, 0.25, 0.1];
  scene.speed = speeds[(speeds.indexOf(scene.speed) + 1) % speeds.length];
  applyView();
});
for (const element of document.querySelectorAll<HTMLElement>('button[data-panel]')) {
  element.addEventListener('click', () => {
    closeMenus();
    openPanel(document.body.dataset.panel === element.dataset.panel ? '' : element.dataset.panel!);
  });
}
$('previous').addEventListener('click', () => turn(-1));
$('next').addEventListener('click', () => turn(1));
$('close').addEventListener('click', () => openPanel(''));
/** A touch outside an open menu only closes it. */
let closing = false;
document.addEventListener('pointerdown', event => {
  const open = menus.filter(menu => menu.open && !menu.contains(event.target as Node));
  closing = open.length > 0;
  for (const menu of open) menu.open = false;
}, true);
document.addEventListener('keydown', event => {
  if (event.key !== 'Escape') return;
  if (menus.some(menu => menu.open)) closeMenus();
  else openPanel('');
});

file.addEventListener('change', () => {
  const picked = file.files?.[0];
  file.value = '';
  closeMenus();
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

// One finger moves the character, two change her size, and a tap plays her first action.
const fingers = new Map<number, { x: number; y: number }>();
let touch: { x: number; y: number; apart: number; from?: Place; moved: boolean } | undefined;
/** The middle of the fingers and how far apart they are. */
function grip(): { x: number; y: number; apart: number } {
  const [a, b = a] = [...fingers.values()];
  return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, apart: Math.hypot(a.x - b.x, a.y - b.y) };
}
/** Measures again from here whenever a finger comes or goes, so she never jumps. */
function regrip(moved: boolean): void {
  touch = fingers.size ? { ...grip(), from: shown.place && now && { ...now.place }, moved } : undefined;
}
/** Resizes around a point on the page, which may itself have moved from (x0, y0). */
function pinch(from: Place, scale: number, x0: number, y0: number, x = x0, y = y0): void {
  const { left, top, width } = frame.getBoundingClientRect(), zoom = width / sceneStage.w;
  const next = Math.min(MOST, Math.max(LEAST, scale)), ratio = next / from.scale;
  setPlace({ scale: next, x: (x - left) / zoom - ((x0 - left) / zoom - from.x) * ratio, y: (y - top) / zoom - ((y0 - top) / zoom - from.y) * ratio });
}
frame.addEventListener('pointerdown', event => {
  if (!scene || event.button || closing || fingers.size > 1 || over.split && tab === 'make') return;
  fingers.set(event.pointerId, { x: event.clientX, y: event.clientY });
  frame.setPointerCapture(event.pointerId);
  regrip(fingers.size > 1);
});
frame.addEventListener('pointermove', event => {
  if (!touch || !fingers.has(event.pointerId)) return;
  fingers.set(event.pointerId, { x: event.clientX, y: event.clientY });
  const { x, y, apart } = grip();
  if (!touch.moved && Math.hypot(x - touch.x, y - touch.y) < 6) return;
  touch.moved = true;
  if (!touch.from) return;
  frame.classList.add('is-moving');
  pinch(touch.from, touch.from.scale * (touch.apart > 0 ? apart / touch.apart : 1), touch.x, touch.y, x, y);
});
const drop = (event: PointerEvent) => {
  if (!fingers.delete(event.pointerId)) return;
  const moved = Boolean(touch?.moved);
  regrip(moved);
  if (fingers.size) return;
  frame.classList.remove('is-moving');
  if (moved) remember();
  else if (event.type === 'pointerup' && tab === 'view' && shown.moves[0] && !chosen) pick(shown.moves[0].def.id);
};
frame.addEventListener('pointerup', drop);
frame.addEventListener('pointercancel', drop);
let settled = 0;
frame.addEventListener('wheel', event => {
  event.preventDefault();
  if (!scene || !now || over.split && tab === 'make') return;
  pinch(now.place, now.place.scale * Math.exp(-event.deltaY * 0.002), event.clientX, event.clientY);
  clearTimeout(settled);
  settled = window.setTimeout(remember, 300);
}, { passive: false });
// Safari zooms the page with two fingers even where touch-action forbids it.
document.addEventListener('gesturestart', event => event.preventDefault());
frame.addEventListener('keydown', event => {
  const step = event.shiftKey ? 1 : 10;
  const by = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[event.key];
  if (!by || !now) return;
  event.preventDefault();
  setPlace({ ...now.place, x: now.place.x + by[0], y: now.place.y + by[1] });
  remember();
});
window.addEventListener('keydown', event => {
  if (event.code !== 'Space' || !scene || (event.target as Element).closest('button, input, a, label, summary')) return;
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
  const at = params.get('at')?.split(',').map(Number), pose = params.get('pose') ?? undefined;
  if (at) {
    if (at.length !== 3 || !at.every(Number.isFinite)) throw new ArtworkError('at must be x,y,scale');
    const character = params.get('character') ?? scenes[0].character, background = params.get('background');
    const place = { x: at[0], y: at[1], scale: at[2] };
    return compose({ character, background: background === 'none' ? null : background ?? scenes[0].background, place, pose }, await startPlace(character, background));
  }
  const id = params.get('scene'), found = id ? scenes.find(item => item.id === id) : scenes[0];
  if (!found) throw new ArtworkError(id ? `scene ${id} is not in index.json` : 'this library has no scenes');
  return compose({ character: found.character, background: found.background, place: found.place, pose });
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
  new ResizeObserver(() => document.body.style.setProperty('--dock', `${$('dock').offsetHeight}px`)).observe($('dock'));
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
    /** The poses of the character on the stage, and one of them by its folder name. */
    get poses() { return posesOf(now?.character); },
    get pose() { return current(); },
    pick,
    place: (next: Place) => { setPlace(next); remember(); },
    tab: setTab,
    /** Stops at a second of an action, or of the idle loop when no id is given. */
    seek: (at: number, id?: string) => {
      if (id === shown.action?.def.id) id = undefined;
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
