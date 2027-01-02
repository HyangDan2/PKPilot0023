import { ArtworkError, type Artwork, type LayerDef, type Manifest, type Articulation } from './artwork';
import { makeHairSpring, secondaryFlags, type secondaryMode } from './secondary';
import { jointIndices } from './refine-mesh';
import { makePoser, stateAt, type Action, type ActionState, type Pose } from './action';

type Layer = {
  def: LayerDef;
  tex: WebGLTexture;
  texes?: Record<string, WebGLTexture>;
  vao: WebGLVertexArrayObject;
  count: number;
};

// Specialize only validated numeric geometry at link time so the existing
// shader can still fold the same constant expressions for each package.
const literal = (n: number) => Number.isInteger(n) && !String(n).includes('e') ? `${n}.0` : String(n);
const pair = (values: readonly number[]) => `vec${values.length}(${values.map(literal).join(', ')})`;

type Trial = 'head' | 'arm' | 'both';
type Flags = ReturnType<typeof secondaryFlags>;
/** T0 is the idle loop. T1R is T1', the way back. */
export type SceneState = 'T0' | ActionState;

type SceneOptions = {
  gesture: boolean; expressive: boolean; trial?: Trial; range?: number;
  secondary?: ReturnType<typeof secondaryMode>; spring?: string; action?: Action;
  /** Actions with their own states, which start from and return to a looping action. */
  moves?: Action[];
};

function jointSource(manifest: Manifest, mode?: Trial): string {
  const rig = manifest.rig.articulation;
  if (!rig || !mode) return '';
  const blocks: string[] = [];
  if (mode !== 'arm') {
    const h = rig.head;
    const [x0, x1, x2, x3] = h.bridgeX;
    const [y0, y1] = h.bridgeY;
    const [neckStart, neckEnd] = h.neckBlend;
    const anchors = h.neckAttachments.map(rect => {
      const center = pair(rect.slice(0, 2));
      const radius = pair(rect.slice(2));
      return `weight *= smoothstep(0.85, 1.18, length((aPos - ${center}) / ${radius}));`;
    }).join('\n');
    blocks.push(`
      if (uHeadWeight != 0.0 && uHeadAngle != 0.0) {
        vec2 pivot = ${pair(manifest.pivots[h.pivot])};
        float weight = uHeadWeight * (1.0 - smoothstep(${literal(neckStart)}, ${literal(neckEnd)}, aPos.y));
        ${anchors}
        if (uBridge != 0.0) {
          weight *= smoothstep(${literal(x0)}, ${literal(x1)}, aPos.x)
            * (1.0 - smoothstep(${literal(x2)}, ${literal(x3)}, aPos.x))
            * (1.0 - smoothstep(${literal(y0)}, ${literal(y1)}, aPos.y));
        }
        vec2 relative = p - pivot;
        p += turn(relative, uHeadAngle * weight) - relative;
      }`);
  }
  if (mode !== 'head') {
    const a = rig.arm;
    blocks.push(`
      if (uArmWeight != 0.0 && (uArmJoint.x != 0.0 || uArmJoint.y != 0.0)) {
        vec2 wrist = ${pair(a.wrist)};
        vec2 elbow = ${pair(a.elbow)};
        float reach = smoothstep(${literal(a.reachX[0])}, ${literal(a.reachX[1])}, aPos.x)
          * (1.0 - smoothstep(${literal(a.reachY[0])}, ${literal(a.reachY[1])}, aPos.y));
        float distal = 1.0 - smoothstep(${literal(a.wristY[0])}, ${literal(a.wristY[1])}, aPos.y);
        vec2 distalPose = wrist + turn(p - wrist, uArmJoint.y * distal * reach);
        p = elbow + turn(distalPose - elbow, uArmJoint.x * reach);
      }`);
  }
  return blocks.join('\n');
}

// Generic joints and cloth. Uniform-driven, so any number of layers can use them.
const puppetHead = `
uniform vec4 uJoint[2];
uniform vec2 uJointBend[2];
uniform vec4 uFlow;
uniform vec3 uFlowWave;
vec2 bend(vec2 p, vec4 joint, vec2 amount) {
  float angle = amount.x * smoothstep(-amount.y, amount.y, dot(aPos - joint.xy, joint.zw));
  vec2 v = p - joint.xy;
  return joint.xy + vec2(cos(angle) * v.x - sin(angle) * v.y, sin(angle) * v.x + cos(angle) * v.y);
}`;
const puppetBody = `
  if (uFlow.y > uFlow.x) {
    float free = pow(clamp((aPos.y - uFlow.x) / (uFlow.y - uFlow.x), 0.0, 1.0), 1.6);
    float wave = uFlowWave.x - dot(aPos, uFlowWave.yz);
    p.x += free * (uFlow.z * (sin(wave) + 0.30 * sin(wave * 2.0 + 1.1)) + uFlow.w);
    p.y += free * uFlow.z * 0.15 * cos(wave);
  }
  if (uJointBend[0].x != 0.0) p = bend(p, uJoint[0], uJointBend[0]);
  if (uJointBend[1].x != 0.0) p = bend(p, uJoint[1], uJointBend[1]);`;

function vertexSource(manifest: Manifest, mode?: Trial, flags?: Flags, action = false, morph = false) {
  const { breath, hair, gesture, expressive } = manifest.rig;
  const [anchorStart, anchorEnd] = breath.anchor;
  const [reachX0, reachX1] = gesture?.reachX ?? [0, 1];
  const [reachTop0, reachTop1] = gesture?.reachTop ?? [0, 1];
  const [reachBottom0, reachBottom1] = gesture?.reachBottom ?? [0, 1];
  const [fringeStart, fringeEnd] = expressive?.fringeY ?? [0, 1];
  const secondary = manifest.rig.secondary;
  const finger = flags?.finger ? secondary?.finger : undefined;
  const hairFollow = flags?.hair ? secondary?.hair : undefined;
  const protectedAreas = hairFollow?.protected.map(area =>
    `weight *= smoothstep(0.90, 1.18, length((aPos - ${pair(area.slice(0, 2))}) / ${pair(area.slice(2))}));`
  ).join('\n') ?? '';
  return `#version 300 es
precision highp float;
in vec2 aPos;
in vec2 aUV;
${morph ? 'in vec2 aMorph;\nuniform float uMorph;' : ''}
uniform vec2 uView;
uniform vec2 uOrigin;
uniform float uScale;
uniform float uCenterX;
uniform float uCrownY;
uniform float uBreathY;
uniform float uTime;
uniform float uBreath;
uniform float uHair;
uniform float uSway;
uniform float uSeed;
uniform float uFaceMotion;
uniform float uRaisedArm;
uniform float uBangFollow;
${mode || finger || hairFollow ? `uniform float uHeadAngle;
uniform float uHeadWeight;
uniform vec2 uArmJoint;
uniform float uArmWeight;
uniform float uBridge;
vec2 turn(vec2 point, float angle) {
  float cs = cos(angle), sn = sin(angle);
  return vec2(cs * point.x - sn * point.y, sn * point.x + cs * point.y);
}` : ''}
${finger ? 'uniform float uFingerAngle;' : ''}
${action ? 'uniform vec4 uPose;\nuniform vec2 uStretch;' : ''}
${manifest.rig.puppet ? puppetHead : ''}
${hairFollow ? 'uniform vec3 uFollow;' : ''}
out vec2 vUV;
out vec2 vStage;

void main() {
  vec2 p = aPos${morph ? ' + aMorph * uMorph' : ''};

  /* ---- breathing: chest expansion, waist pinned, head follows ---- */
  float yn = clamp((p.y - uBreathY) / ${literal(breath.span)}, 0.0, 1.0);
  float chestOffset = (yn - 0.53) / 0.23;
  float chest = exp(-chestOffset * chestOffset)
      * smoothstep(0.35, 0.48, yn) * (1.0 - smoothstep(0.72, 0.94, yn));
  float anchor = 1.0 - smoothstep(${literal(anchorStart)}, ${literal(anchorEnd)}, aPos.y);
  // Face layers carry neck and collar pixels too. Below the face they must use the
  // body's displacement, or the two layers part at the collar while breathing.
  float face = uFaceMotion${breath.faceBlend
    ? ` * (1.0 - smoothstep(${literal(breath.faceBlend[0])}, ${literal(breath.faceBlend[1])}, aPos.y))` : ''};
  float headW = mix(anchor, 1.0, face);
  float ph = uTime * (6.2831853 / ${literal(breath.period)});
  float s = sin(ph);
  float breath = uBreath;
  chest *= 1.0 - face;

  p.x = uCenterX + (p.x - uCenterX) * (1.0 + ${literal(breath.chestWidth)} * breath * chest * s);
  p.y -= ${literal(breath.chestLift)} * breath * chest * s + ${literal(breath.headLift)} * breath * headW * sin(ph - 0.6);

  /* ---- hair sway: travelling wave, zero at the crown ---- */
  float w = uSway;
  float d = max(0.0, p.y - uCrownY);
  float fall = clamp(d / ${literal(hair.span)}, 0.0, 1.0);
  float ph2 = uTime * 1.35 - d * ${literal(hair.phasePerPixel)} + uSeed;
  float amp = ${literal(hair.amplitude)} * uHair;
  p.x += w * amp * fall * fall * (sin(ph2) + 0.30 * sin(ph2 * 2.3 + 1.1));
  p.y += w * amp * 0.12 * fall * cos(ph2 * 0.9);

  // Only the fringe tips follow the gesture. The crown stays anchored.
  p.x += uBangFollow * smoothstep(${literal(fringeStart)}, ${literal(fringeEnd)}, aPos.y);

  // Ease the gesture to zero at the cuff and keep it off the torso.
  float reach = smoothstep(${literal(reachX0)}, ${literal(reachX1)}, aPos.x)
      * (1.0 - smoothstep(${literal(reachBottom0)}, ${literal(reachBottom1)}, aPos.y)) * smoothstep(${literal(reachTop0)}, ${literal(reachTop1)}, aPos.y);
  float angle = uRaisedArm * reach;
  vec2 arm = aPos - ${pair(gesture?.pivot ?? [0, 0])};
  float c = cos(angle), sn = sin(angle);
  p += vec2(c * arm.x - sn * arm.y, sn * arm.x + c * arm.y) - arm;

  ${finger ? `
    if (uFingerAngle != 0.0) {
      vec2 pivot = ${pair(finger.pivot)};
      float reach = 1.0 - smoothstep(${literal(finger.reachX[0])}, ${literal(finger.reachX[1])}, aPos.x);
      float ribbon = smoothstep(${literal(finger.ribbonY[0])}, ${literal(finger.ribbonY[1])}, aPos.y)
        * (1.0 - smoothstep(${literal(finger.ribbonY[2])}, ${literal(finger.ribbonY[3])}, aPos.y));
      float localX = smoothstep(${literal(finger.meshBox[0])}, ${literal(finger.reachX[0])}, aPos.x);
      vec2 fromJoint = p - pivot;
      p += turn(fromJoint, uFingerAngle * reach * ribbon * localX) - fromJoint;
    }` : ''}

  ${jointSource(manifest, mode)}

  ${hairFollow ? `
    if (uFollow.x != 0.0) {
      float weight = smoothstep(uFollow.y, uFollow.z, aPos.y);
      ${protectedAreas}
      vec2 relative = p - ${pair(manifest.pivots[manifest.rig.articulation!.head.pivot])};
      vec2 lag = turn(relative, uFollow.x / ${literal(hairFollow.lever)}) - relative;
      p += lag * weight * min(1.0, abs(uFollow.x) / max(0.0001, length(lag)));
    }` : ''}

  ${manifest.rig.puppet ? puppetBody : ''}

  ${action ? 'if (uStretch.x != 1.0) p.y = uStretch.y + (p.y - uStretch.y) * uStretch.x;\n  p = vec2(uPose.x * p.x - uPose.y * p.y, uPose.y * p.x + uPose.x * p.y) + uPose.zw;' : ''}

  vec2 screen = uOrigin + p * uScale;
  vec2 clip = (screen / uView) * 2.0 - 1.0;
  gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0);
  vUV = aUV;
  vStage = aPos;
}`;
}

function fragmentSource(expressive: Manifest['rig']['expressive'], action = false) {
  const [left, right] = expressive?.iris ?? [[0, 0, 1, 1], [0, 0, 1, 1]];
  return `#version 300 es
precision highp float;
in vec2 vUV;
in vec2 vStage;
uniform float uGaze;
${action ? 'uniform float uGazeY;' : ''}
uniform sampler2D uTex;
uniform float uOpacity;
out vec4 outColor;

void main() {
  vec2 uv = vUV;
  if (uGaze != 0.0${action ? ' || uGazeY != 0.0' : ''}) {
    // Move the existing iris pixels within each eye. Fall off before the lashes.
    float left = 1.0 - smoothstep(0.20, 1.0, length((vStage - ${pair(left.slice(0, 2))}) / ${pair(left.slice(2))}));
    float right = 1.0 - smoothstep(0.20, 1.0, length((vStage - ${pair(right.slice(0, 2))}) / ${pair(right.slice(2))}));
    uv.x -= uGaze * max(left, right) / float(textureSize(uTex, 0).x);
${action ? '    uv.y -= uGazeY * max(left, right) / float(textureSize(uTex, 0).y);' : ''}
  }
  vec4 c = texture(uTex, uv);
  // premultiplied output into ONE / ONE_MINUS_SRC_ALPHA
  outColor = vec4(c.rgb * c.a * uOpacity, c.a * uOpacity);
}`;
}

function pulse(time: number, start: number, rise: number, hold: number, fall: number): number {
  const smooth = (t: number) => {
    const x = Math.max(0, Math.min(t, 1));
    return x * x * (3 - 2 * x);
  };
  return smooth((time - start) / rise) * (1 - smooth((time - start - rise - hold) / fall));
}

function cue(time: number, [amount, start, rise, hold, fall]: [number, number, number, number, number]) {
  return amount * pulse(time, start, rise, hold, fall);
}

function headAngle(time: number, head: Articulation['head'], range: number) {
  return (cue(time, head.left) - cue(time, head.right)) * range * Math.PI / 180;
}

function compile(gl: WebGL2RenderingContext, type: number, src: string): WebGLShader {
  const sh = gl.createShader(type)!;
  gl.shaderSource(sh, src);
  gl.compileShader(sh);
  if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
    const message = gl.getShaderInfoLog(sh);
    gl.deleteShader(sh);
    throw new Error(`shader compile failed: ${message}`);
  }
  return sh;
}

/** Triangles for lines and joint dots, dense enough to bend with the art under them. */
function skeletonMesh(paths: [number, number][][]) {
  const line = { pos: [] as number[], idx: [] as number[] }, dots = { pos: [] as number[], idx: [] as number[] };
  for (const path of paths) {
    for (const [i, [x, y]] of path.entries()) {
      const centre = dots.pos.length / 2;
      dots.pos.push(x, y);
      for (let k = 0; k < 16; k++) {
        dots.pos.push(x + 9 * Math.cos(k * Math.PI / 8), y + 9 * Math.sin(k * Math.PI / 8));
        dots.idx.push(centre, centre + 1 + k, centre + 1 + (k + 1) % 16);
      }
      const next = path[i + 1];
      if (!next) continue;
      const dx = next[0] - x, dy = next[1] - y, length = Math.hypot(dx, dy) || 1;
      const nx = -dy / length * 3, ny = dx / length * 3, steps = Math.max(1, Math.ceil(length / 10));
      const first = line.pos.length / 2;
      for (let k = 0; k <= steps; k++) {
        const px = x + dx * k / steps, py = y + dy * k / steps;
        line.pos.push(px + nx, py + ny, px - nx, py - ny);
        const v = first + 2 * k;
        if (k < steps) line.idx.push(v, v + 1, v + 2, v + 1, v + 3, v + 2);
      }
    }
  }
  return [line, dots];
}

type Bone = { layer: Layer; vao: WebGLVertexArrayObject; count: number; colour: WebGLTexture };

export class IdleScene {
  readonly canvas: HTMLCanvasElement;
  private gl: WebGL2RenderingContext;
  private program: WebGLProgram;
  private readonly textures: WebGLTexture[] = [];
  private readonly buffers: WebGLBuffer[] = [];
  private readonly arrays: WebGLVertexArrayObject[] = [];
  private released = false;
  private loc: Record<string, WebGLUniformLocation | null> = {};
  private layers: Layer[] = [];
  private manifest: Manifest;

  time = 0;
  paused = false;
  /** 1 is real time. */
  speed = 1;
  /** Layers left out of the picture, for checking what lies behind them. */
  readonly hidden = new Set<string>();
  breath = 0.5;
  hair = 0.5;
  opacity = 1;

  eyeState = 'open';

  private raf = 0;
  private prevNow = 0;
  private viewW = 1;
  private viewH = 1;
  private originX = 0;
  private originY = 0;
  private scale = 1;

  /** The part of the stage to show, [x, y, w, h]. The whole stage when unset. */
  view?: [number, number, number, number];

  /** Draws the joints over darkened art. */
  skeleton = false;
  /** Draws every moving part alone in its own cell, in this many columns, instead of the picture. */
  partColumns: number | null = null;
  /** Hair moves a pixel or two; its cells enlarge that motion by this much. */
  static readonly hairGain = 5;
  private bones?: Bone[];
  private shade?: { vao: WebGLVertexArrayObject; count: number; colour: WebGLTexture };

  /** Seconds into the loaded action, or null while idling. */
  actionTime: number | null = null;
  /** The action whose states replace the idle loop for now, and its time. Null in T0. */
  move: { action: Action; time: number } | null = null;
  /** The action just returned from. Hair and cloth still trail its motion as the loop starts over. */
  private left: Action | null = null;
  /** Called when the state changes. T0 is the idle loop. */
  onState?: (state: SceneState, action: string) => void;
  private readonly poser?: ReturnType<typeof makePoser>;

  onFrame?: (t: number) => void;
  frames: number[] = [];
  drawMs: number[] = [];
  firstFrameMs = 0;
  private bootAt = performance.now();
  private readonly spring?: (time: number) => number;

  private constructor(canvas: HTMLCanvasElement, gl: WebGL2RenderingContext, manifest: Manifest,
    private readonly raisedArm: boolean, private readonly expressive: boolean,
    private readonly trial?: Trial, private readonly trialRange = 0,
    private readonly secondary?: Flags, preset?: string, readonly action?: Action, readonly moves: Action[] = []) {
    if (moves.length && !action?.def.loop) throw new ArtworkError('actions with states need a looping idle');
    if (action) this.poser = makePoser(action, manifest, moves);
    this.manifest = manifest;
    this.canvas = canvas;
    this.gl = gl;
    if (secondary?.hair) {
      const head = manifest.rig.articulation!.head;
      const rig = manifest.rig.secondary!;
      if (action) {
        // The hair trails the action's own head motion and comes to rest before it ends.
        const { duration } = action.def, settle: [number, number] = [Math.max(0, duration - 3), Math.max(0.1, duration - 0.4)];
        this.spring = makeHairSpring({ ...rig, period: duration, hair: { ...rig.hair, settle } }, preset!,
          time => this.poser!(time).headTilt);
      } else this.spring = makeHairSpring(rig, preset!, time => headAngle(time, head, head.preferred));
    }
    const p = gl.createProgram()!;
    try {
      const vs = compile(gl, gl.VERTEX_SHADER, vertexSource(manifest, trial, secondary, Boolean(action), moves.some(move => move.layers.some(layer => layer.morph))));
      gl.attachShader(p, vs);
      gl.deleteShader(vs); // Attached shaders live up to the deletion of their program.
      const fs = compile(gl, gl.FRAGMENT_SHADER, fragmentSource(manifest.rig.expressive, Boolean(action)));
      gl.attachShader(p, fs);
      gl.deleteShader(fs);
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
        throw new Error(`program link failed: ${gl.getProgramInfoLog(p)}`);
      }
    } catch (error) {
      gl.deleteProgram(p);
      throw error;
    }
    this.program = p;
    gl.useProgram(p);
    for (const n of ['uView', 'uOrigin', 'uScale', 'uCenterX', 'uCrownY', 'uBreathY', 'uFaceMotion',
      'uTime', 'uBreath', 'uHair', 'uSway', 'uSeed', 'uTex', 'uOpacity', 'uRaisedArm', 'uBangFollow', 'uGaze', 'uHeadAngle', 'uHeadWeight', 'uArmJoint', 'uArmWeight', 'uBridge', 'uFingerAngle', 'uFollow', 'uPose', 'uStretch', 'uMorph', 'uGazeY',
      'uJoint', 'uJointBend', 'uFlow', 'uFlowWave']) {
      this.loc[n] = gl.getUniformLocation(p, n);
    }
    gl.uniform1i(this.loc.uTex!, 0);
    gl.disable(gl.DEPTH_TEST);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    const { breath } = manifest.rig;
    gl.uniform1f(this.loc.uCenterX!, breath.centerX);
    gl.uniform1f(this.loc.uCrownY!, manifest.crownY);
    gl.uniform1f(this.loc.uBreathY!, breath.originY);
  }

  static create(canvas: HTMLCanvasElement, artwork: Artwork,
    options: SceneOptions): IdleScene {
    if (options.gesture && !artwork.manifest.rig.gesture) throw new ArtworkError('gesture is unsupported');
    if (options.expressive && !artwork.manifest.rig.expressive) throw new ArtworkError('expressive is unsupported');
    if (options.action && (options.gesture || options.expressive || options.trial || options.secondary)) {
      throw new ArtworkError('an action cannot be combined with an experiment mode');
    }
    const secondary = artwork.manifest.rig.secondary;
    const flags = options.secondary ? secondaryFlags(options.secondary)
      : options.action && secondary ? secondaryFlags('combined') : undefined;
    if (flags && (!secondary || options.gesture || options.expressive || options.trial)) {
      throw new ArtworkError('secondary trial is unavailable with the selected mode');
    }
    const preset = flags?.hair ? options.spring ?? secondary!.hair.preferred : undefined;
    if (preset && !Object.prototype.hasOwnProperty.call(secondary!.hair.presets, preset)) {
      throw new ArtworkError('unsupported hair spring');
    }
    const mode = flags ? (flags.head && flags.arm ? 'both' : flags.head ? 'head' : flags.arm ? 'arm' : undefined)
      : options.gesture || options.expressive ? undefined
        : options.action && artwork.manifest.rig.articulation ? 'both' : options.trial;
    const articulation = artwork.manifest.rig.articulation;
    let range = 0;
    if (mode && !articulation) throw new ArtworkError('joint trial is unsupported');
    if ((mode === 'head' || mode === 'arm') && articulation) {
      const config = articulation[mode];
      range = options.range ?? config.preferred;
      const candidates = mode === 'head' ? articulation.head.degrees : articulation.arm.scales;
      if (!candidates.includes(range)) throw new ArtworkError('unsupported joint trial range');
    }
    const gl = canvas.getContext('webgl2', {
      alpha: true,
      antialias: false,
      premultipliedAlpha: true,
      powerPreference: 'high-performance',
    });
    if (!gl) throw new Error('webgl2-unavailable');
    const scene = new IdleScene(canvas, gl, artwork.manifest, options.gesture, options.expressive, mode, range, flags, preset, options.action, options.moves);
    try {
      scene.load(options.action ? new Map([artwork, options.action, ...options.moves ?? []].flatMap(({ images }) => [...images])) : artwork.images);
      return scene;
    } catch (error) {
      scene.release();
      throw error;
    }
  }

  private layerTexes: Record<string, Record<string, WebGLTexture>> = {};

  private texture(): WebGLTexture {
    const texture = this.gl.createTexture()!;
    this.textures.push(texture);
    return texture;
  }

  private buffer(): WebGLBuffer {
    const buffer = this.gl.createBuffer()!;
    this.buffers.push(buffer);
    return buffer;
  }

  private upload(img: HTMLImageElement): WebGLTexture {
    const gl = this.gl;
    const tex = this.texture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_NEAREST);
    gl.generateMipmap(gl.TEXTURE_2D);
    return tex;
  }

  private load(images: Artwork['images']): void {
    const gl = this.gl;
    const { manifest } = this;
    const gesture = manifest.rig.gesture;
    const aniso = gl.getExtension('EXT_texture_filter_anisotropic');

    for (const def of [...manifest.layers, ...this.action?.layers ?? [], ...this.moves.flatMap(move => move.layers)]) {
      // every layer that carries `states` (eyes now, mouth/expressions later) is one
      // rect with a texture per state, so the swap never moves the part
      const repair = this.trial === 'arm' || this.trial === 'both'
        ? manifest.rig.articulation?.arm.backgroundRepair : undefined;
      const src = repair?.layer === def.name ? repair.src : def.states?.['open'] ?? def.src;
      const bodyPixels = (this.raisedArm || this.expressive) && gesture?.layer === def.name
        ? this.composePieces(gesture.pieces.map(path => images.get(path)!), def) : null;
      const tex = this.texture();
      gl.bindTexture(gl.TEXTURE_2D, tex);
      if (bodyPixels) {
        const [, , width, height] = def.rect;
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, bodyPixels);
      } else {
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, images.get(src)!);
      }
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_NEAREST);
      if (aniso) gl.texParameterf(gl.TEXTURE_2D, aniso.TEXTURE_MAX_ANISOTROPY_EXT, 1);
      gl.generateMipmap(gl.TEXTURE_2D);

      if (def.states) {
        this.layerTexes[def.name] = { open: tex };
        for (const st of Object.keys(def.states)) {
          if (st === 'open') continue;
          this.layerTexes[def.name][st] = this.upload(images.get(def.states[st])!);
        }
      }
      const layer: Layer = { def, tex, texes: this.layerTexes[def.name],
        vao: null as unknown as WebGLVertexArrayObject, count: 0 };
      this.buildMesh(layer);
      this.layers.push(layer);
    }
    this.layers.sort((a, b) => a.def.z - b.def.z || (a.def.name < b.def.name ? -1 : 1));
  }

  private composePieces(pieces: HTMLImageElement[], def: LayerDef): Uint8Array {
    const [, , width, height] = def.rect;

    // Assemble straight RGBA texels before filtering, avoiding alpha rounding from Canvas 2D.
    const gl = this.gl;
    const framebuffer = gl.createFramebuffer();
    const texture = gl.createTexture();
    gl.bindFramebuffer(gl.FRAMEBUFFER, framebuffer);
    gl.bindTexture(gl.TEXTURE_2D, texture);
    try {
      const [body, arm] = pieces.map(img => {
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
        gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
        if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) {
          throw new Error('Could not read raised arm artwork');
        }
        const pixels = new Uint8Array(width * height * 4);
        gl.readPixels(0, 0, width, height, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
        return pixels;
      });
      for (let i = 0; i < body.length; i += 4) {
        if (arm[i + 3] !== 0) {
          body[i] = arm[i];
          body[i + 1] = arm[i + 1];
          body[i + 2] = arm[i + 2];
          body[i + 3] = arm[i + 3];
        }
      }
      return body;
    } finally {
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.deleteFramebuffer(framebuffer);
      gl.deleteTexture(texture);
    }
  }

  private buildMesh(layer: Layer): void {
    const [rx, ry, rw, rh] = layer.def.rect;
    const segX = Math.max(8, Math.min(120, Math.round(rw / 22)));
    const segY = Math.max(8, Math.min(120, Math.round(rh / 22)));

    const pos: number[] = [];
    const uv: number[] = [];
    const append = (i: number, j: number) => {
      const index = pos.length / 2;
      const u = i / segX, v = j / segY;
      pos.push(rx + rw * u, ry + rh * v);
      uv.push(u, v);
      return index;
    };
    for (let j = 0; j <= segY; j++) {
      for (let i = 0; i <= segX; i++) append(i, j);
    }
    const finger = this.secondary?.finger ? this.manifest.rig.secondary?.finger : undefined;
    const box = finger?.layer === layer.def.name ? finger.meshBox : undefined;
    const logicalBox: [number, number, number, number] | undefined = box && [
      (box[0] - rx) * segX / rw, (box[1] - ry) * segY / rh,
      (box[2] - rx) * segX / rw, (box[3] - ry) * segY / rh,
    ];
    const idx = jointIndices(segX, segY, append, logicalBox);
    if (pos.length / 2 > 65535) throw new ArtworkError('joint mesh is too dense');
    const vao = this.vertexArray(pos, uv, idx, this.moved(layer.def, uv));
    layer.vao = vao;
    layer.count = idx.length;
  }

  /** How far each point of a part, given as u, v, goes in the part's other shape. */
  private moved({ morph }: LayerDef, uv: number[]): number[] {
    const moved: number[] = [];
    if (morph) for (let i = 0; i < uv.length; i += 2) {
      const x = uv[i] * (morph.columns - 1), y = uv[i + 1] * (morph.rows - 1);
      const c = Math.min(morph.columns - 2, Math.floor(x)), r = Math.min(morph.rows - 2, Math.floor(y)), u = x - c, v = y - r;
      for (const axis of [0, 1]) {
        const at = (column: number, row: number) => morph.points[(row * morph.columns + column) * 2 + axis];
        moved.push((at(c, r) * (1 - u) + at(c + 1, r) * u) * (1 - v) + (at(c, r + 1) * (1 - u) + at(c + 1, r + 1) * u) * v);
      }
    }
    return moved;
  }

  private vertexArray(pos: number[], uv: number[], idx: number[], moved: number[] = []): WebGLVertexArrayObject {
    const gl = this.gl;
    const vao = gl.createVertexArray()!;
    this.arrays.push(vao);
    gl.bindVertexArray(vao);
    const mk = (data: number[], size: number, loc: number) => {
      const buf = this.buffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
    };
    mk(pos, 2, gl.getAttribLocation(this.program, 'aPos'));
    mk(uv, 2, gl.getAttribLocation(this.program, 'aUV'));
    if (moved.length) mk(moved, 2, gl.getAttribLocation(this.program, 'aMorph'));
    const ib = this.buffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(idx), gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    return vao;
  }

  private buildBones(): Bone[] {
    const gl = this.gl;
    const colour = (...rgba: number[]) => {
      const tex = this.texture();
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(rgba));
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
      return tex;
    };
    const mesh = ({ pos, idx }: { pos: number[]; idx: number[] }, def?: LayerDef) => {
      // A bone bends with its part.
      const inside = (value: number, i: number) => Math.min(1, Math.max(0, (value - def!.rect[i % 2]) / def!.rect[i % 2 + 2]));
      const moved = def?.morph ? this.moved(def, pos.map(inside)) : [];
      return { vao: this.vertexArray(pos, pos.map(() => 0.5), idx, moved), count: idx.length };
    };
    const { stage: { w, h }, skeleton } = this.manifest;
    this.shade = { ...mesh({ pos: [0, 0, w, 0, 0, h, w, h], idx: [0, 1, 2, 1, 3, 2] }), colour: colour(12, 10, 16, 255) };

    const paths = (skeleton?.bones ?? []).map(({ layer, path }) =>
      ({ layer, points: path.map(name => skeleton!.joints[name]) }));
    const actions = [this.action, ...this.moves].flatMap(action => action ? [action.def] : []);
    for (const { skeleton: own } of actions) {
      for (const { layer, path } of own?.bones ?? []) paths.push({ layer, points: path.map(name => own!.joints[name]) });
    }
    // An action without a skeleton shows the pivot of each part, joined to the parent part's pivot.
    const parts = actions.filter(def => !def.skeleton).flatMap(def => def.parts ?? []);
    for (const part of parts) {
      paths.push({ layer: part.name, points: [part.pivot] });
      const parent = parts.find(other => other.name === part.parent);
      if (parent) paths.push({ layer: parent.name, points: [parent.pivot, part.pivot] });
    }
    const colours = [colour(90, 230, 255, 255), colour(255, 214, 90, 255)];
    const byLayer = this.layers.map(layer =>
      ({ layer, meshes: skeletonMesh(paths.filter(path => path.layer === layer.def.name).map(path => path.points)) }));
    // Every line first, so joints stay on top.
    const bones = colours.flatMap((tint, i) => byLayer.filter(({ meshes }) => meshes[i].idx.length)
      .map(({ layer, meshes }): Bone => ({ layer, colour: tint, ...mesh(meshes[i], layer.def) })));
    return bones;
  }

  /** Every layer drawn at this moment, back to front. */
  get drawn(): string[] {
    const pose = this.actionTime === null ? undefined : this.poser?.(this.actionTime, this.move).poses;
    return this.layers.map(layer => layer.def.name).filter(name => !pose || (pose.has(name) && pose.get(name)!.opacity > 0))
      .sort((a, b) => (pose?.get(a)?.z ?? 0) - (pose?.get(b)?.z ?? 0));
  }

  /** Parts that can move, back to front. While an action plays, the ones it draws at this moment. */
  get parts(): string[] {
    const moving = new Set(this.moves.flatMap(move => move.layers.map(def => def.name)));
    if (this.move) {
      const still = new Set(this.layers.filter(({ def }) => !moving.has(def.name) && !def.motion.breath && !def.motion.hair).map(({ def }) => def.name));
      return this.drawn.filter(name => !still.has(name));
    }
    return this.layers.map(layer => layer.def).filter(({ name }) => !moving.has(name))
      .filter(({ name, motion }) => motion.breath || motion.hair || this.action?.layers.some(part => part.name === name))
      .map(({ name }) => name);
  }

  /** The part of the stage that a layer covers in this pose. */
  private covered({ rect: [x, y, w, h], morph }: LayerDef, pose: Pose): LayerDef['rect'] {
    const outline = morph ? Array.from({ length: morph.columns * morph.rows }, (_, i) => [
      x + w * (i % morph.columns) / (morph.columns - 1) + morph.points[i * 2] * pose.morph,
      y + h * Math.floor(i / morph.columns) / (morph.rows - 1) + morph.points[i * 2 + 1] * pose.morph,
    ]) : [[x, y], [x + w, y], [x, y + h], [x + w, y + h]];
    const corners = outline.map(([px, py]) => {
      const sy = pose.floor + (py - pose.floor) * pose.stretch;
      return [pose.a * px - pose.b * sy + pose.x, pose.b * px + pose.a * sy + pose.y];
    });
    const xs = corners.map(([px]) => px), ys = corners.map(([, py]) => py), left = Math.min(...xs), top = Math.min(...ys);
    return [left, top, Math.max(...xs) - left, Math.max(...ys) - top];
  }

  private partCells(poses?: Map<string, Pose>) {
    const names = this.parts, columns = this.partColumns!, rows = Math.ceil(names.length / columns);
    const { stage } = this.manifest, w = this.viewW / columns, h = this.viewH / rows;
    const label = 34 * this.viewH / Math.max(1, this.canvas.clientHeight);
    return new Map(names.map((name, i) => {
      const own = this.action?.layers.some(part => part.name === name);
      const { def } = this.layers.find(layer => layer.def.name === name)!, pose = this.move ? poses?.get(name) : undefined;
      // A part of the loop can travel anywhere, so its cell shows the whole stage. In an action the cell follows the part.
      const [rx, ry, rw, rh] = pose ? this.covered(def, pose) : own ? [0, 0, stage.w, stage.h] : def.rect;
      const x = i % columns * w, y = Math.floor(i / columns) * h;
      const scale = Math.min(w / rw, (h - label) / rh) * 0.86;
      return [name, { x: Math.round(x), y: Math.round(y), w: Math.round(w), h: Math.round(h), scale,
        originX: x + w / 2 - (rx + rw / 2) * scale, originY: y + label + (h - label) / 2 - (ry + rh / 2) * scale }];
    }));
  }

  resize(): void {
    const c = this.canvas;
    const rect = c.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(1, Math.round(rect.width * dpr));
    const h = Math.max(1, Math.round(rect.height * dpr));
    if (c.width !== w || c.height !== h) {
      c.width = w;
      c.height = h;
    }
    this.viewW = w;
    this.viewH = h;
    const st = this.manifest.stage;
    const [vx, vy, vw, vh] = this.view ?? [0, 0, st.w, st.h];
    const fit = Math.min(w / vw, h / vh);
    this.scale = fit;
    this.originX = (w - vw * fit) / 2 - vx * fit;
    this.originY = (h - vh * fit) / 2 - vy * fit;
  }

  draw(): void {
    const gl = this.gl;
    gl.viewport(0, 0, this.viewW, this.viewH);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.useProgram(this.program);
    gl.uniform2f(this.loc.uView!, this.viewW, this.viewH);
    gl.uniform2f(this.loc.uOrigin!, this.originX, this.originY);
    gl.uniform1f(this.loc.uScale!, this.scale);
    gl.uniform1f(this.loc.uTime!, this.time);
    gl.uniform1f(this.loc.uHair!, this.hair);
    gl.uniform1f(this.loc.uOpacity!, this.opacity);

    const pose = this.actionTime === null ? undefined : this.poser?.(this.actionTime, this.move);
    const eyeState = pose && pose.eyes !== 'auto' ? pose.eyes : this.eyeState;
    const partNames = new Set([this.action, ...this.moves].flatMap(action => action?.layers.map(def => def.name) ?? []));
    const layers = pose
      ? this.layers.filter(layer => pose.poses.has(layer.def.name)).sort((a, b) => pose.poses.get(a.def.name)!.z - pose.poses.get(b.def.name)!.z)
      : this.layers.filter(layer => !partNames.has(layer.def.name));
    if (this.action) {
      // Action parts may wait outside the picture.
      const { w, h } = this.manifest.stage;
      gl.enable(gl.SCISSOR_TEST);
      gl.scissor(Math.round(this.originX), Math.round(this.viewH - this.originY - h * this.scale),
        Math.round(w * this.scale), Math.round(h * this.scale));
    }

    const trial = this.expressive ? this.manifest.rig.expressive : undefined;
    const gesture = this.manifest.rig.gesture;
    const gaze = trial ? cue(this.time, trial.gaze) : pose?.gazeX ?? 0;
    const arm = trial ? cue(this.time, trial.arm) : this.raisedArm && gesture
      ? gesture.amplitude * Math.sin(this.time * 2 * Math.PI / gesture.period) : 0;
    const bangs = trial ? cue(this.time, trial.fringe) : 0;
    const head = this.trial === 'head' || this.trial === 'both' ? this.manifest.rig.articulation!.head : undefined;
    const jointArm = this.trial === 'arm' || this.trial === 'both' ? this.manifest.rig.articulation!.arm : undefined;
    const secondary = this.secondary ? this.manifest.rig.secondary : undefined;
    const jointTime = secondary ? this.time % secondary.period : this.time;
    const finger = this.secondary?.finger ? secondary?.finger : undefined;
    const fingerAngle = this.action ? pose?.finger ?? 0 : finger ? cue(jointTime, finger.cue) : 0;
    const follow = this.spring?.(this.action ? this.actionTime ?? 0 : jointTime) ?? 0;
    if (head) {
      const range = this.trial === 'both' || secondary ? head.preferred : this.trialRange;
      const tilt = this.action ? pose?.headTilt ?? 0 : headAngle(jointTime, head, range);
      gl.uniform1f(this.loc.uHeadAngle!, tilt);
    }
    if (jointArm && gesture) {
      const range = this.trial === 'both' || secondary ? jointArm.preferred : this.trialRange;
      const elbow = (cue(jointTime, jointArm.lift) + cue(jointTime, jointArm.lower))
        * gesture.amplitude * range;
      if (this.action) gl.uniform2f(this.loc.uArmJoint!, pose?.elbow ?? 0, pose?.wrist ?? 0);
      else gl.uniform2f(this.loc.uArmJoint!, elbow, cue(jointTime, jointArm.wristCue));
    }
    const puppet = this.manifest.rig.puppet;
    const placed = this.layers.some(layer => layer.def.place);
    /** Sets everything that moves this layer. False when the layer is not drawn. */
    const place = (layer: Layer): boolean => {
      if (this.hidden.has(layer.def.name) || (layer.def.states && !eyeState)) return false;
      if (this.action) {
        const p = pose?.poses.get(layer.def.name);
        if (p?.opacity === 0) return false;
        gl.uniform4f(this.loc.uPose!, p?.a ?? 1, p?.b ?? 0, p?.x ?? 0, p?.y ?? 0);
        gl.uniform2f(this.loc.uStretch!, p?.stretch ?? 1, p?.floor ?? 0);
        gl.uniform1f(this.loc.uMorph!, p?.morph ?? 0);
        gl.uniform1f(this.loc.uOpacity!, this.opacity * (p?.opacity ?? 1));
        gl.uniform1f(this.loc.uGazeY!, layer.def.name === this.manifest.rig.expressive?.gazeLayer
          && eyeState === 'open' ? pose?.gazeY ?? 0 : 0);
      }
      const { name, motion, faceAnchor, phase, place: at } = layer.def;
      if (placed) {
        gl.uniform2f(this.loc.uOrigin!, this.originX + (at?.x ?? 0) * this.scale, this.originY + (at?.y ?? 0) * this.scale);
        gl.uniform1f(this.loc.uScale!, this.scale * (at?.scale ?? 1));
      }
      if (puppet) this.setPuppet(layer.def, pose);
      gl.uniform1f(this.loc.uFaceMotion!, Number(faceAnchor));
      gl.uniform1f(this.loc.uBreath!, this.breath * motion.breath);
      gl.uniform1f(this.loc.uSway!, motion.hair);
      gl.uniform1f(this.loc.uSeed!, phase);
      gl.uniform1f(this.loc.uRaisedArm!, name === gesture?.layer ? arm : 0);
      gl.uniform1f(this.loc.uBangFollow!, name === trial?.fringeLayer ? bangs : 0);
      gl.uniform1f(this.loc.uGaze!, name === this.manifest.rig.expressive?.gazeLayer && eyeState === 'open' ? gaze : 0);
      if (head) {
        const bridge = name === head.bridgeLayer;
        gl.uniform1f(this.loc.uBridge!, Number(bridge));
        gl.uniform1f(this.loc.uHeadWeight!, Number(bridge || head.layers.includes(name)));
      }
      if (jointArm) {
        gl.uniform1f(this.loc.uArmWeight!, Number(name === gesture?.layer));
      }
      if (finger) gl.uniform1f(this.loc.uFingerAngle!, name === finger.layer ? fingerAngle : 0);
      if (this.spring) {
        const layer = secondary?.hair.layers[name];
        gl.uniform3f(this.loc.uFollow!, layer ? follow * layer.weight : 0, ...(layer?.tip ?? [0, 1]));
      }
      return true;
    };
    const paint = (vao: WebGLVertexArrayObject, count: number, texture: WebGLTexture) => {
      gl.bindVertexArray(vao);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_SHORT, 0);
    };
    if (this.partColumns) {
      const cells = this.partCells(pose?.poses);
      gl.enable(gl.SCISSOR_TEST);
      for (const layer of layers) {
        const cell = cells.get(layer.def.name);
        if (!cell || !place(layer)) continue;
        const { name, motion } = layer.def, tips = secondary?.hair.layers[name];
        gl.uniform1f(this.loc.uSway!, motion.hair * IdleScene.hairGain);
        if (this.spring && tips) {
          gl.uniform3f(this.loc.uFollow!, follow * tips.weight * IdleScene.hairGain, ...tips.tip);
        }
        gl.uniform1f(this.loc.uScale!, cell.scale);
        gl.uniform2f(this.loc.uOrigin!, cell.originX, cell.originY);
        gl.scissor(cell.x, this.viewH - cell.y - cell.h, cell.w, cell.h);
        paint(layer.vao, layer.count, layer.texes?.[eyeState] ?? layer.tex);
      }
    } else for (const layer of layers) {
      if (place(layer)) paint(layer.vao, layer.count, layer.texes?.[eyeState] ?? layer.tex);
    }
    if (this.skeleton && !this.partColumns) {
      this.bones ??= this.buildBones();
      const still = layers.find(layer => !layer.def.motion.breath && !layer.def.motion.hair);
      if (still && place(still)) {
        // The shade covers the stage, whatever an action does to the layer it borrows its settings from.
        if (this.action) {
          gl.uniform4f(this.loc.uPose!, 1, 0, 0, 0);
          gl.uniform2f(this.loc.uStretch!, 1, 0);
        }
        gl.uniform2f(this.loc.uOrigin!, this.originX, this.originY);
        gl.uniform1f(this.loc.uScale!, this.scale);
        gl.uniform1f(this.loc.uOpacity!, 0.45);
        paint(this.shade!.vao, this.shade!.count, this.shade!.colour);
      }
      for (const bone of this.bones) {
        if (!layers.includes(bone.layer) || !place(bone.layer)) continue;
        gl.uniform1f(this.loc.uOpacity!, 1);
        paint(bone.vao, bone.count, bone.colour);
      }
      gl.uniform1f(this.loc.uOpacity!, this.opacity);
    }
    gl.bindVertexArray(null);
    gl.disable(gl.SCISSOR_TEST);
  }

  private setPuppet(def: LayerDef, pose?: ReturnType<ReturnType<typeof makePoser>>): void {
    const gl = this.gl;
    const joints = { ...this.manifest.rig.puppet!.joints, ...this.action?.def.joints, ...this.move?.action.def.joints };
    const at = [0, 0, 0, 0, 0, 0, 0, 0], bend = [0, 1, 0, 1];
    (def.joints ?? []).forEach((name, i) => {
      const { pivot, toward: [x, y], soft } = joints[name], length = Math.hypot(x, y);
      at.splice(i * 4, 4, ...pivot, x / length, y / length);
      bend.splice(i * 2, 2, pose?.joints[name] ?? 0, soft);
    });
    gl.uniform4fv(this.loc.uJoint!, at);
    gl.uniform2fv(this.loc.uJointBend!, bend);
    const { flow } = def;
    if (!flow) {
      gl.uniform4f(this.loc.uFlow!, 0, 0, 0, 0);
      return;
    }
    gl.uniform4f(this.loc.uFlow!, ...flow.y, flow.amplitude * this.hair, flow.lag ? this.trail(def.name, flow.delay) * flow.lag : 0);
    gl.uniform3f(this.loc.uFlowWave!, this.time * 2 * Math.PI / flow.period + flow.phase, ...flow.ripple);
  }

  /** Degrees a layer has turned lately, still to be followed by its free end. A pure function of time. */
  private trail(name: string, delay: number): number {
    if (this.actionTime === null || !this.poser) return 0;
    const { duration, loop } = this.action!.def;
    const { move, left } = this;
    const angle = (ago: number) => {
      const time = this.actionTime! - ago;
      if (!move && left && time < 0) {
        const { a, b } = this.poser!(0, { action: left, time: left.def.duration + time }).poses.get(name)!;
        return Math.atan2(b, a) * 180 / Math.PI;
      }
      const { a, b } = this.poser!(loop ? (time + duration) % duration : Math.max(0, time),
        move && { action: move.action, time: move.time - ago }).poses.get(name)!;
      return Math.atan2(b, a) * 180 / Math.PI;
    };
    const past = [0.4, 0.7, 1].map(part => angle(delay * part));
    return angle(0) - past.reduce((sum, value) => sum + value, 0) / past.length;
  }

  start(): void {
    const loop = (now: number) => {
      this.raf = requestAnimationFrame(loop);
      if (this.prevNow === 0) this.firstFrameMs = now - this.bootAt;
      const dt = this.prevNow ? Math.min(0.1, (now - this.prevNow) / 1000) * this.speed : 0;
      if (this.prevNow && !this.paused) {
        this.frames.push(now - this.prevNow);
        if (this.frames.length > 1200) this.frames.shift();
      }
      this.prevNow = now;
      if (!this.paused) {
        this.time += dt;
        if (this.action && this.actionTime !== null) {
          const { duration, loop } = this.action.def;
          this.actionTime += dt;
          if (this.actionTime >= duration) {
            this.actionTime = loop ? this.actionTime % duration : null;
            this.left = null;
          }
          if (this.move) {
            const { def } = this.move.action, before = this.state;
            this.move.time += dt;
            if (this.move.time >= def.duration) {
              // T1' was drawn to meet the idle loop's first pose, so the loop starts over.
              this.actionTime = this.move.time - def.duration;
              this.left = this.move.action;
              this.move = null;
            }
            if (this.state !== before) this.onState?.(this.state, def.id);
          }
        }
      }
      this.onFrame?.(this.time);
      const t0 = performance.now();
      this.draw();
      const t1 = performance.now();
      if (!this.paused) {
        this.drawMs.push(t1 - t0);
        if (this.drawMs.length > 1200) this.drawMs.shift();
      }
    };
    this.raf = requestAnimationFrame(loop);
  }

  /** T0 while idling, else the state of the action being played. */
  get state(): SceneState {
    return this.move ? stateAt(this.move.action.def, this.move.time)?.state ?? 'T0' : 'T0';
  }

  /** Leaves T0 for an action. False while another action has not returned to T0. */
  play(id: string): boolean {
    const action = this.moves.find(move => move.def.id === id);
    if (!action) throw new ArtworkError(`unknown action ${id}`);
    if (this.state !== 'T0' || this.actionTime === null) return false;
    this.move = { action, time: 0 };
    this.onState?.('T1', id);
    return true;
  }

  stop(): void {
    cancelAnimationFrame(this.raf);
  }

  /** Retire this scene while keeping the canvas and context for the next one. */
  release(): void {
    if (this.released) return;
    this.released = true;
    this.stop();
    this.onFrame = this.onState = undefined;
    const gl = this.gl;
    gl.bindVertexArray(null);
    gl.useProgram(null);
    for (const vao of this.arrays) gl.deleteVertexArray(vao);
    for (const buffer of this.buffers) gl.deleteBuffer(buffer);
    for (const texture of this.textures) gl.deleteTexture(texture);
    gl.deleteProgram(this.program);
    this.arrays.length = this.buffers.length = this.textures.length = 0;
  }

  /** Final shutdown of a dedicated canvas. */
  dispose(): void {
    if (this.released) return;
    this.release();
    this.gl.getExtension('WEBGL_lose_context')?.loseContext();
  }
}
