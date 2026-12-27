import './style.css';
import './studio.css';
import { rigLimits, type Action } from '../engine/action';
import { ArtworkError, type Artwork } from '../engine/artwork';
import { createBlink } from '../engine/blink';
import { loadPack } from '../engine/pack';
import { IdleScene } from '../engine/renderer';
import { loadSelected, openSelectedLibrary, selectIdle } from './package-selection';

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const wrap = $('stage-wrap'), panel = $('panel'), handle = $('handle'), more = $('more'), message = $('message');
const file = $<HTMLInputElement>('file'), time = $<HTMLInputElement>('time'), play = $('play');
const select = $<HTMLSelectElement>('actions');
const bones = $<HTMLInputElement>('bones'), split = $<HTMLInputElement>('split'), cells = $('cells');
const partNames: Record<string, string> = { hair_back: '뒷머리', hair_side: '옆머리', hair_front: '앞머리',
  head: '얼굴', eyes: '눈', mouth: '입', body: '몸' };
const samples = [['Idle', 'samples/idle.zip'], ['인사', 'samples/greet.zip']];
/** Characters in the asset library whose motion is an action, as character/motion. */
let library: string[][] = [];

let scene: IdleScene | undefined;
let blink: ReturnType<typeof createBlink>;
let artwork: Artwork;
let actions: Action[] = [];
/** The action with states being shown, if any. */
let move: Action | undefined;
let builtin: Promise<Artwork> | undefined;
let request = 0;

const loadBuiltin = () => builtin ??= loadSelected({ character: 'hyangdani-bar' }).then(loaded => loaded.artwork).catch(error => { builtin = undefined; throw error; });

function say(text: string, error = false): void {
  message.textContent = text;
  message.classList.toggle('is-error', error);
}

/** The parts in the cells now. An action changes them on the way. */
let celled = '';
function applyView(): void {
  if (!scene) return;
  const names = scene.parts, { width, height } = wrap.getBoundingClientRect();
  // The column count that leaves the largest near-square cells.
  const size = (columns: number) => Math.min(width / columns, height / Math.ceil(names.length / columns));
  const columns = names.map((_, i) => i + 1).reduce((best, n) => size(n) >= size(best) ? n : best, 1);
  celled = names.join();
  scene.skeleton = bones.checked;
  scene.partColumns = split.checked ? columns : null;
  bones.disabled = split.checked;
  cells.hidden = !split.checked;
  cells.style.gridTemplateColumns = `repeat(${columns}, 1fr)`;
  cells.replaceChildren(...names.map(name => {
    const cell = document.createElement('span');
    const sways = artwork.manifest.layers.some(layer => layer.name === name && layer.motion.hair > 0);
    cell.textContent = (move?.def.parts?.find(part => part.name === name)?.label ?? partNames[name] ?? name) + (sways ? ` · 흔들림 ${IdleScene.hairGain}배` : '');
    return cell;
  }));
}
bones.addEventListener('change', applyView);
split.addEventListener('change', applyView);

function show(action?: Action, over?: Action): void {
  const selected = selectIdle(artwork, new URLSearchParams());
  // A canvas stays bound to its first WebGL context, so each scene gets a fresh one.
  const old = $<HTMLCanvasElement>('stage');
  const canvas = old.cloneNode() as HTMLCanvasElement;
  const next = IdleScene.create(canvas, selected.artwork, { gesture: false, expressive: false, action, moves: over ? [over] : [] });
  scene?.dispose();
  old.replaceWith(canvas);
  scene = next;
  move = over;
  scene.breath = scene.hair = selected.strength;
  blink = createBlink(scene, artwork.manifest.rig.blink);
  scene.onFrame = t => {
    blink.update(t);
    sync();
    if (split.checked && scene!.parts.join() !== celled) applyView();
  };
  applyView();
  scene.resize();
  // A loop is meant to be running; a one-shot waits for the play button.
  if (action?.def.loop) scene.actionTime = 0;
  if (over) scene.play(over.def.id);
  scene.start();

  $('player').hidden = !action;
  const clip = over ?? action;
  if (!clip) return;
  const { duration } = clip.def;
  time.max = String(duration);
  $('ticks').replaceChildren(...clip.keyTimes.map(at => {
    const tick = document.createElement('i');
    tick.style.left = `${at / duration * 100}%`;
    return tick;
  }));
}

function sync(): void {
  if (!scene?.action) return;
  const { duration } = (move ?? scene.action).def;
  const at = Math.min(duration, move ? scene.move?.time ?? duration : scene.actionTime ?? 0);
  const playing = (move ? scene.move : scene.actionTime) !== null && !scene.paused;
  time.value = String(at);
  time.style.setProperty('--fill', `${at / duration * 100}%`);
  $('time-out').textContent = `${move ? `${scene.state.replace('R', '′')} · ` : ''}${at.toFixed(1)} / ${duration}초`;
  play.classList.toggle('is-playing', playing);
  play.setAttribute('aria-label', playing ? '일시정지' : '재생');
}

function seek(at: number): void {
  if (!scene) return;
  scene.paused = true;
  if (move) scene.move = { action: move, time: at };
  else scene.actionTime = at;
  sync();
}

play.addEventListener('click', () => {
  if (!scene) return;
  if (move && !scene.move) {
    scene.play(move.def.id);
    scene.paused = false;
  } else if (scene.actionTime === null) {
    scene.actionTime = 0;
    scene.paused = false;
  } else scene.paused = !scene.paused;
  sync();
});
time.addEventListener('input', () => seek(Number(time.value)));
select.addEventListener('change', () => {
  const index = Number(select.value);
  if (Number.isInteger(index)) attempt(() => show(actions[index]));
  else if (select.value.endsWith('.zip')) void openSample(select.value);
  else void openCharacter(select.value);
});

/** The two samples are always there; an opened zip adds its own actions above them. */
function listActions(name: string, sample?: string): void {
  const group = (label: string, options: HTMLOptionElement[]) => {
    const element = document.createElement('optgroup');
    element.label = label;
    element.append(...options);
    return element;
  };
  select.replaceChildren(
    ...sample || !actions.length ? [] : [group(name, actions.map((action, i) => new Option(action.def.label, String(i))))],
    ...library.length ? [group('캐릭터', library.map(([label, id]) => new Option(label, id)))] : [],
    group('샘플', samples.map(([label, path]) => new Option(label, path))));
  select.value = sample ?? (actions.length ? '0' : '');
}

function attempt(run: () => void): void {
  try {
    run();
  } catch (error) {
    fail(error);
  }
}

function fail(error: unknown): void {
  if (!(error instanceof ArtworkError)) console.error(error);
  const detail = error instanceof ArtworkError ? error.message : String(error);
  say(`열지 못했습니다. ${detail}`, true);
}

async function open(name: string, read: () => Promise<{ artwork: Artwork; actions: Action[]; over?: Action }>, sample?: string): Promise<void> {
  const mine = ++request;
  say(`${name} 여는 중…`);
  try {
    const pack = await read();
    if (mine !== request) return;
    const previous = { artwork, actions };
    ({ artwork, actions } = pack);
    try {
      show(actions[0], pack.over);
    } catch (error) {
      ({ artwork, actions } = previous);
      throw error;
    }
    listActions(name, sample);
    const temporary = [...actions, ...pack.over ? [pack.over] : []].flatMap(action => action.def.parts ?? []).filter(part => part.placeholder).length;
    say([sample ? '' : name, actions.length ? '' : '동작 없음', temporary ? `임시 그림 ${temporary}장` : '']
      .filter(Boolean).join(' · '));
  } catch (error) {
    if (mine === request) fail(error);
  }
}

const openFile = (picked?: File | null) => { if (picked) void open(picked.name, async () => loadPack(await picked.arrayBuffer(), loadBuiltin)); };
file.addEventListener('change', () => { openFile(file.files?.[0]); file.value = ''; });
for (const type of ['dragover', 'dragleave', 'drop']) {
  window.addEventListener(type, event => {
    event.preventDefault();
    document.body.classList.toggle('is-dropping', type === 'dragover');
    if (type === 'drop') openFile((event as DragEvent).dataTransfer?.files[0]);
  });
}
const openSample = (path: string) => open(path.split('/').pop()!, async () => {
    const response = await fetch(new URL(path, new URL(import.meta.env.BASE_URL, document.baseURI)));
    if (!response.ok) throw new ArtworkError(`cannot read ${path} (HTTP ${response.status})`);
    return loadPack(await response.arrayBuffer(), loadBuiltin);
  }, path);
const openCharacter = (id: string) => open(id, async () => {
    const [character, motion, name] = id.split('/');
    const { artwork, action, moves } = await loadSelected({ character, motion, background: null, actions: name ? [name] : [] });
    return { artwork, actions: action ? [action] : [], over: moves[0] };
  }, id);
// Phone drawer: tap the handle, or swipe the panel.
function drawer(open: boolean): void {
  panel.style.setProperty('--more', `${more.scrollHeight}px`);
  panel.classList.toggle('is-open', open);
  handle.setAttribute('aria-expanded', String(open));
}
let swipe: number | undefined, swiped = false;
handle.addEventListener('click', () => { if (!swiped) drawer(!panel.classList.contains('is-open')); });
panel.addEventListener('pointerdown', event => {
  swiped = false;
  swipe = (event.target as Element).closest('input, select, label, #play') ? undefined : event.clientY;
});
window.addEventListener('pointerup', event => {
  const moved = swipe === undefined ? 0 : event.clientY - swipe;
  swipe = undefined;
  if (Math.abs(moved) < 24) return;
  swiped = true;
  drawer(moved < 0);
});

new ResizeObserver(() => { scene?.resize(); applyView(); }).observe(wrap);

void openSelectedLibrary().then(({ index }) => {
  library = index.characters.filter(item => item.id !== 'hyangdani-bar')
    .flatMap(item => [...item.motions.map((motion): [string, string] => [`${item.label} · ${motion}`, `${item.id}/${motion}`]),
      ...(item.actions ?? []).map((name): [string, string] => [`${item.label} · ${name}`, `${item.id}/${item.defaultMotion}/${name}`])]);
}).catch(fail).then(() => {
  const wanted = new URLSearchParams(location.search).get('character');
  const found = library.find(([, id]) => id.split('/')[0] === wanted);
  return found ? openCharacter(found[1]) : openSample('samples/idle.zip');
}).finally(() => {
  if (!scene) {
    $('player').hidden = true;
    $('fallback').hidden = false;
    $('fallback').textContent = '캐릭터를 표시하지 못했습니다.';
  }
  // Hooks for scripts/action_pack/render.py.
  (window as unknown as Record<string, unknown>).__studio = {
    get scene() { return scene; },
    get actions() { return actions.map(({ def, keyTimes }) => ({ id: def.id, duration: def.duration, keyTimes })); },
    get limits() { return rigLimits(artwork.manifest); },
    select: (index: number) => show(actions[index]),
    /** One repeatable frame: idle clock fixed, eyes open unless the action says otherwise. */
    frame: (at: number | null, idle = 0, lines = false) => {
      if (!scene) return null;
      scene.paused = true;
      blink.hold('open');
      scene.time = idle;
      scene.actionTime = at;
      const view = [scene.skeleton, scene.partColumns] as const;
      [scene.skeleton, scene.partColumns] = [lines, null];
      scene.draw();
      const image = scene.canvas.toDataURL();
      [scene.skeleton, scene.partColumns] = view;
      return image;
    },
  };
});
