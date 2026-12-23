import { ArtworkError, type Artwork, type LayerDef, type Manifest, type Articulation } from './artwork';
import { makeHairSpring, secondaryFlags, type secondaryMode } from './secondary';
import { jointIndices } from './refine-mesh';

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
type SceneOptions = {
  gesture: boolean; expressive: boolean; trial?: Trial; range?: number;
  secondary?: ReturnType<typeof secondaryMode>; spring?: string;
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

function vertexSource(manifest: Manifest, mode?: Trial, flags?: Flags) {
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
${hairFollow ? 'uniform vec3 uFollow;' : ''}
out vec2 vUV;
out vec2 vStage;

void main() {
  vec2 p = aPos;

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

  vec2 screen = uOrigin + p * uScale;
  vec2 clip = (screen / uView) * 2.0 - 1.0;
  gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0);
  vUV = aUV;
  vStage = aPos;
}`;
}

function fragmentSource(expressive: Manifest['rig']['expressive']) {
  const [left, right] = expressive?.iris ?? [[0, 0, 1, 1], [0, 0, 1, 1]];
  return `#version 300 es
precision highp float;
in vec2 vUV;
in vec2 vStage;
uniform float uGaze;
uniform sampler2D uTex;
uniform float uOpacity;
out vec4 outColor;

void main() {
  vec2 uv = vUV;
  if (uGaze != 0.0) {
    // Move the existing iris pixels within each eye. Fall off before the lashes.
    float left = 1.0 - smoothstep(0.20, 1.0, length((vStage - ${pair(left.slice(0, 2))}) / ${pair(left.slice(2))}));
    float right = 1.0 - smoothstep(0.20, 1.0, length((vStage - ${pair(right.slice(0, 2))}) / ${pair(right.slice(2))}));
    uv.x -= uGaze * max(left, right) / float(textureSize(uTex, 0).x);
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
    throw new Error(`shader compile failed: ${gl.getShaderInfoLog(sh)}`);
  }
  return sh;
}

export class IdleScene {
  readonly canvas: HTMLCanvasElement;
  private gl: WebGL2RenderingContext;
  private program: WebGLProgram;
  private loc: Record<string, WebGLUniformLocation | null> = {};
  private layers: Layer[] = [];
  private manifest: Manifest;

  time = 0;
  paused = false;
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

  onFrame?: (t: number) => void;
  frames: number[] = [];
  drawMs: number[] = [];
  firstFrameMs = 0;
  private bootAt = performance.now();
  private readonly spring?: (time: number) => number;

  private constructor(canvas: HTMLCanvasElement, gl: WebGL2RenderingContext, manifest: Manifest,
    private readonly raisedArm: boolean, private readonly expressive: boolean,
    private readonly trial?: Trial, private readonly trialRange = 0,
    private readonly secondary?: Flags, preset?: string) {
    this.manifest = manifest;
    this.canvas = canvas;
    this.gl = gl;
    if (secondary?.hair) {
      const head = manifest.rig.articulation!.head;
      this.spring = makeHairSpring(manifest.rig.secondary!, preset!,
        time => headAngle(time, head, head.preferred));
    }
    const vs = compile(gl, gl.VERTEX_SHADER, vertexSource(manifest, trial, secondary));
    const fs = compile(gl, gl.FRAGMENT_SHADER, fragmentSource(manifest.rig.expressive));
    const p = gl.createProgram()!;
    gl.attachShader(p, vs);
    gl.attachShader(p, fs);
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
      throw new Error(`program link failed: ${gl.getProgramInfoLog(p)}`);
    }
    this.program = p;
    gl.useProgram(p);
    for (const n of ['uView', 'uOrigin', 'uScale', 'uCenterX', 'uCrownY', 'uBreathY', 'uFaceMotion',
      'uTime', 'uBreath', 'uHair', 'uSway', 'uSeed', 'uTex', 'uOpacity', 'uRaisedArm', 'uBangFollow', 'uGaze', 'uHeadAngle', 'uHeadWeight', 'uArmJoint', 'uArmWeight', 'uBridge', 'uFingerAngle', 'uFollow']) {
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
    const flags = options.secondary ? secondaryFlags(options.secondary) : undefined;
    const secondary = artwork.manifest.rig.secondary;
    if (flags && (!secondary || options.gesture || options.expressive || options.trial)) {
      throw new ArtworkError('secondary trial is unavailable with the selected mode');
    }
    const preset = flags?.hair ? options.spring ?? secondary!.hair.preferred : undefined;
    if (preset && !Object.prototype.hasOwnProperty.call(secondary!.hair.presets, preset)) {
      throw new ArtworkError('unsupported hair spring');
    }
    const mode = flags ? (flags.head && flags.arm ? 'both' : flags.head ? 'head' : flags.arm ? 'arm' : undefined)
      : options.gesture || options.expressive ? undefined : options.trial;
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
    const scene = new IdleScene(canvas, gl, artwork.manifest, options.gesture, options.expressive, mode, range, flags, preset);
    scene.load(artwork.images);
    return scene;
  }

  private layerTexes: Record<string, Record<string, WebGLTexture>> = {};

  private upload(img: HTMLImageElement): WebGLTexture {
    const gl = this.gl;
    const tex = gl.createTexture()!;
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

    for (const def of manifest.layers) {
      // every layer that carries `states` (eyes now, mouth/expressions later) is one
      // rect with a texture per state, so the swap never moves the part
      const repair = this.trial === 'arm' || this.trial === 'both'
        ? manifest.rig.articulation?.arm.backgroundRepair : undefined;
      const src = repair?.layer === def.name ? repair.src : def.states?.['open'] ?? def.src;
      const bodyPixels = (this.raisedArm || this.expressive) && gesture?.layer === def.name
        ? this.composePieces(gesture.pieces.map(path => images.get(path)!), def) : null;
      const tex = gl.createTexture()!;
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
    const gl = this.gl;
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
    const vao = gl.createVertexArray()!;
    gl.bindVertexArray(vao);
    const mk = (data: number[], size: number, loc: number) => {
      const buf = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
    };
    mk(pos, 2, gl.getAttribLocation(this.program, 'aPos'));
    mk(uv, 2, gl.getAttribLocation(this.program, 'aUV'));
    const ib = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(idx), gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    layer.vao = vao;
    layer.count = idx.length;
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
    const fit = Math.min(w / st.w, h / st.h);
    this.scale = fit;
    this.originX = (w - st.w * fit) / 2;
    this.originY = (h - st.h * fit) / 2;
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

    const trial = this.expressive ? this.manifest.rig.expressive : undefined;
    const gesture = this.manifest.rig.gesture;
    const gaze = trial ? cue(this.time, trial.gaze) : 0;
    const arm = trial ? cue(this.time, trial.arm) : this.raisedArm && gesture
      ? gesture.amplitude * Math.sin(this.time * 2 * Math.PI / gesture.period) : 0;
    const bangs = trial ? cue(this.time, trial.fringe) : 0;
    const head = this.trial === 'head' || this.trial === 'both' ? this.manifest.rig.articulation!.head : undefined;
    const jointArm = this.trial === 'arm' || this.trial === 'both' ? this.manifest.rig.articulation!.arm : undefined;
    const secondary = this.secondary ? this.manifest.rig.secondary : undefined;
    const jointTime = secondary ? this.time % secondary.period : this.time;
    const finger = this.secondary?.finger ? secondary?.finger : undefined;
    const fingerAngle = finger ? cue(jointTime, finger.cue) : 0;
    const follow = this.spring?.(jointTime) ?? 0;
    if (head) {
      const range = this.trial === 'both' || secondary ? head.preferred : this.trialRange;
      const tilt = headAngle(jointTime, head, range);
      gl.uniform1f(this.loc.uHeadAngle!, tilt);
    }
    if (jointArm && gesture) {
      const range = this.trial === 'both' || secondary ? jointArm.preferred : this.trialRange;
      const elbow = (cue(jointTime, jointArm.lift) + cue(jointTime, jointArm.lower))
        * gesture.amplitude * range;
      gl.uniform2f(this.loc.uArmJoint!, elbow, cue(jointTime, jointArm.wristCue));
    }
    for (const layer of this.layers) {
      if (layer.def.states && !this.eyeState) continue;
      gl.bindVertexArray(layer.vao);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, layer.texes?.[this.eyeState] ?? layer.tex);
      const { name, motion, faceAnchor, phase } = layer.def;
      gl.uniform1f(this.loc.uFaceMotion!, Number(faceAnchor));
      gl.uniform1f(this.loc.uBreath!, this.breath * motion.breath);
      gl.uniform1f(this.loc.uSway!, motion.hair);
      gl.uniform1f(this.loc.uSeed!, phase);
      gl.uniform1f(this.loc.uRaisedArm!, name === gesture?.layer ? arm : 0);
      gl.uniform1f(this.loc.uBangFollow!, name === trial?.fringeLayer ? bangs : 0);
      gl.uniform1f(this.loc.uGaze!, name === trial?.gazeLayer && this.eyeState === 'open' ? gaze : 0);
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
      gl.drawElements(gl.TRIANGLES, layer.count, gl.UNSIGNED_SHORT, 0);
    }
    gl.bindVertexArray(null);
  }

  start(): void {
    const loop = (now: number) => {
      this.raf = requestAnimationFrame(loop);
      if (this.prevNow === 0) this.firstFrameMs = now - this.bootAt;
      const dt = this.prevNow ? Math.min(0.1, (now - this.prevNow) / 1000) : 0;
      if (this.prevNow && !this.paused) {
        this.frames.push(now - this.prevNow);
        if (this.frames.length > 1200) this.frames.shift();
      }
      this.prevNow = now;
      if (!this.paused) this.time += dt;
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

  stop(): void {
    cancelAnimationFrame(this.raf);
  }
}
