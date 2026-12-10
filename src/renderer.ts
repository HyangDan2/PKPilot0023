/**
 * PKPilot0023 — WO-0002 idle renderer.
 *
 * Every part is one texture drawn on a grid mesh. Character layers share
 * a breathing field, while scenery is drawn with zero displacement:
 *   - breathing : chest centred expansion, the waist is pinned, the head follows
 *   - hair sway : travelling wave pinned at the crown, weighted per layer
 *                 (hair_side > hair_front > hair_back > head)
 * The manifest carries the stage size, the crop rect of every part and its sway
 * weight, so the rig is data driven.
 */

export type LayerDef = {
  name: string;
  src: string;
  rect: [number, number, number, number];
  z: number;
  sway: number;
  motion?: { breath: number; hair: number };
  states?: Record<string, string>;
};

export type Manifest = {
  stage: { w: number; h: number };
  layers: LayerDef[];
  eyeStates: Record<string, string>;
  crownY: number;
  pivots: Record<string, [number, number]>;
};

type Layer = {
  def: LayerDef;
  tex: WebGLTexture;
  texes?: Record<string, WebGLTexture>;
  vao: WebGLVertexArrayObject;
  count: number;
  seed: number;
};

const VERT = `#version 300 es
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
out vec2 vUV;
out vec2 vStage;

void main() {
  vec2 p = aPos;

  /* ---- breathing: chest expansion, waist pinned, head follows ---- */
  float yn = clamp((p.y - uBreathY) / 1180.0, 0.0, 1.0);
  float chestOffset = (yn - 0.53) / 0.23;
  float chest = exp(-chestOffset * chestOffset)
      * smoothstep(0.35, 0.48, yn) * (1.0 - smoothstep(0.72, 0.94, yn));
  float anchor = 1.0 - smoothstep(630.0, 920.0, aPos.y);
  float headW = mix(anchor, 1.0, uFaceMotion);
  float ph = uTime * (6.2831853 / 4.6);
  float s = sin(ph);
  float breath = uBreath;
  chest *= 1.0 - uFaceMotion;

  p.x = uCenterX + (p.x - uCenterX) * (1.0 + 0.010 * breath * chest * s);
  p.y -= 2.0 * breath * chest * s + 1.6 * breath * headW * sin(ph - 0.6);

  /* ---- hair sway: travelling wave, zero at the crown ---- */
  float w = uSway;
  float d = max(0.0, p.y - uCrownY);
  float fall = clamp(d / 1050.0, 0.0, 1.0);
  float ph2 = uTime * 1.35 - d * 0.0042 + uSeed;
  float amp = 13.0 * uHair;
  p.x += w * amp * fall * fall * (sin(ph2) + 0.30 * sin(ph2 * 2.3 + 1.1));
  p.y += w * amp * 0.12 * fall * cos(ph2 * 0.9);

  // Only the fringe tips follow the gesture. The crown stays anchored.
  p.x += uBangFollow * smoothstep(250.0, 460.0, aPos.y);

  // Ease the gesture to zero at the cuff and keep it off the torso.
  float reach = smoothstep(828.0, 887.0, aPos.x)
      * (1.0 - smoothstep(850.0, 962.0, aPos.y)) * smoothstep(747.0, 779.0, aPos.y);
  float angle = uRaisedArm * reach;
  vec2 arm = aPos - vec2(872.0, 962.0);
  float c = cos(angle), sn = sin(angle);
  p += vec2(c * arm.x - sn * arm.y, sn * arm.x + c * arm.y) - arm;

  vec2 screen = uOrigin + p * uScale;
  vec2 clip = (screen / uView) * 2.0 - 1.0;
  gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0);
  vUV = aUV;
  vStage = aPos;
}`;

const FRAG = `#version 300 es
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
    float left = 1.0 - smoothstep(0.20, 1.0, length((vStage - vec2(521.0, 428.0)) / vec2(28.0, 25.0)));
    float right = 1.0 - smoothstep(0.20, 1.0, length((vStage - vec2(640.0, 493.0)) / vec2(26.0, 23.0)));
    uv.x -= uGaze * max(left, right) / float(textureSize(uTex, 0).x);
  }
  vec4 c = texture(uTex, uv);
  // premultiplied output into ONE / ONE_MINUS_SRC_ALPHA
  outColor = vec4(c.rgb * c.a * uOpacity, c.a * uOpacity);
}`;

function pulse(time: number, start: number, rise: number, hold: number, fall: number): number {
  const smooth = (t: number) => {
    const x = Math.max(0, Math.min(t, 1));
    return x * x * (3 - 2 * x);
  };
  return smooth((time - start) / rise) * (1 - smooth((time - start - rise - hold) / fall));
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

async function loadImage(url: string): Promise<HTMLImageElement> {
  const img = new Image();
  img.decoding = 'async';
  img.src = url;
  await img.decode();
  return img;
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
  private readonly params = new URLSearchParams(location.search);
  private readonly raisedArm = this.params.get('gesture') === '1';
  private readonly expressive = this.params.get('expressive') === '1';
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

  constructor(canvas: HTMLCanvasElement, gl: WebGL2RenderingContext) {
    this.canvas = canvas;
    this.gl = gl;
    const vs = compile(gl, gl.VERTEX_SHADER, VERT);
    const fs = compile(gl, gl.FRAGMENT_SHADER, FRAG);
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
      'uTime', 'uBreath', 'uHair', 'uSway', 'uSeed', 'uTex', 'uOpacity', 'uRaisedArm', 'uBangFollow', 'uGaze']) {
      this.loc[n] = gl.getUniformLocation(p, n);
    }
    gl.uniform1i(this.loc.uTex!, 0);
    gl.disable(gl.DEPTH_TEST);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    this.manifest = { stage: { w: 1639, h: 2048 }, layers: [], eyeStates: {}, crownY: 200, pivots: {} };
  }

  static async create(canvas: HTMLCanvasElement): Promise<IdleScene> {
    const gl = canvas.getContext('webgl2', {
      alpha: true,
      antialias: false,
      premultipliedAlpha: true,
      powerPreference: 'high-performance',
    });
    if (!gl) throw new Error('webgl2-unavailable');
    const scene = new IdleScene(canvas, gl);
    await scene.load();
    return scene;
  }

  private layerTexes: Record<string, Record<string, WebGLTexture>> = {};

  private async upload(url: string): Promise<WebGLTexture> {
    const gl = this.gl;
    const img = await loadImage(url);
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

  private async load(): Promise<void> {
    const gl = this.gl;
    const base = import.meta.env.BASE_URL;
    const manifest: Manifest = await (await fetch(`${base}parts/manifest.json`)).json();
    this.manifest = manifest;
    const aniso = gl.getExtension('EXT_texture_filter_anisotropic');

    for (const def of manifest.layers) {
      // every layer that carries `states` (eyes now, mouth/expressions later) is one
      // rect with a texture per state, so the swap never moves the part
      const src = def.states?.['open'] ?? def.src;
      const splitBody = (this.raisedArm || this.expressive) && def.name === 'body';
      const img = splitBody ? null : await loadImage(`${base}${src}`);
      const bodyPixels = splitBody ? await this.loadSplitBody(base, def) : null;
      const tex = gl.createTexture()!;
      gl.bindTexture(gl.TEXTURE_2D, tex);
      if (bodyPixels) {
        const [, , width, height] = def.rect;
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, bodyPixels);
      } else {
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img!);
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
          this.layerTexes[def.name][st] = await this.upload(`${base}${def.states[st]}`);
        }
      }
      const seed = def.name === 'hair_back' ? 0.8 : def.name === 'hair_side' ? 0.35 : def.name === 'hair_front' ? 0 : 2.0;
      const layer: Layer = { def, tex, texes: this.layerTexes[def.name], vao: null as unknown as WebGLVertexArrayObject, count: 0, seed };
      this.buildMesh(layer);
      this.layers.push(layer);
    }
    this.layers.sort((a, b) => a.def.z - b.def.z || (a.def.name < b.def.name ? -1 : 1));
  }

  private async loadSplitBody(base: string, def: LayerDef): Promise<Uint8Array> {
    const directory = `${base}parts/raised-arm/`;
    const pieces = await Promise.all([
      loadImage(`${directory}body-without-raised-arm.png`),
      loadImage(`${directory}raised-hand-forearm.png`),
    ]);
    const [, , width, height] = def.rect;
    if (pieces.some(img => img.naturalWidth !== width || img.naturalHeight !== height)) {
      throw new Error('Raised arm artwork does not match the body rectangle');
    }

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
    for (let j = 0; j <= segY; j++) {
      const v = j / segY;
      const y = ry + rh * v;
      for (let i = 0; i <= segX; i++) {
        const u = i / segX;
        pos.push(rx + rw * u, y);
        uv.push(u, v);
      }
    }
    const idx: number[] = [];
    for (let j = 0; j < segY; j++) {
      for (let i = 0; i < segX; i++) {
        const a = j * (segX + 1) + i;
        idx.push(a, a + segX + 1, a + 1, a + 1, a + segX + 1, a + segX + 2);
      }
    }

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
    gl.uniform1f(this.loc.uCenterX!, this.manifest.stage.w * 0.5);
    gl.uniform1f(this.loc.uCrownY!, this.manifest.crownY);
    gl.uniform1f(this.loc.uBreathY!, this.manifest.stage.h * 0.10);
    gl.uniform1f(this.loc.uTime!, this.time);
    gl.uniform1f(this.loc.uHair!, this.hair);
    gl.uniform1f(this.loc.uOpacity!, this.opacity);

    // One short performance, then ordinary idle continues.
    const gaze = this.expressive ? 5 * pulse(this.time, 3.2, 0.30, 1.25, 0.75) : 0;
    const arm = this.expressive ? -0.035 * pulse(this.time, 3.7, 0.65, 0.20, 1.10)
      : this.raisedArm ? 0.035 * Math.sin(this.time * 2 * Math.PI / 5.8) : 0;
    const bangs = this.expressive ? 3 * pulse(this.time, 4.05, 0.55, 0.30, 1.55) : 0;
    for (const layer of this.layers) {
      if (layer.def.states && !this.eyeState) continue;
      gl.bindVertexArray(layer.vao);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, layer.texes?.[this.eyeState] ?? layer.tex);
      const { name, motion, sway } = layer.def;
      const staticLayer = name === 'background' || name === 'foreground';
      const faceLayer = name === 'head' || name === 'eyes' || name === 'mouth';
      gl.uniform1f(this.loc.uFaceMotion!, Number(faceLayer));
      gl.uniform1f(this.loc.uBreath!, this.breath * (motion?.breath ?? Number(!staticLayer)));
      gl.uniform1f(this.loc.uSway!, motion?.hair ?? (staticLayer || faceLayer ? 0 : sway));
      gl.uniform1f(this.loc.uSeed!, layer.seed);
      gl.uniform1f(this.loc.uRaisedArm!, name === 'body' ? arm : 0);
      gl.uniform1f(this.loc.uBangFollow!, name === 'hair_front' ? bangs : 0);
      gl.uniform1f(this.loc.uGaze!, name === 'eyes' && this.eyeState === 'open' ? gaze : 0);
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
