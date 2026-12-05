/**
 * PKPilot0023 — minimal idle renderer.
 *
 * One texture per body part, drawn as a deformed grid mesh on WebGL2.
 * A single displacement field is shared by every layer, so layers that are
 * split from the same painting stay perfectly registered:
 *   - breathing  : chest-centred expansion + a tiny head follow (function of y only)
 *   - hair sway  : travelling wave pinned at the crown, phase delay growing toward
 *                  the tips, weighted by a per-vertex hair mask
 */

export type LayerDef = {
  name: string;
  src: string;
  rect: [number, number, number, number]; // x, y, w, h in stage units
  z: number;
};

export type Manifest = {
  stage: { w: number; h: number };
  layers: LayerDef[];
  eyeStates: Record<string, string>;
  crownY: number;
};

type Layer = {
  def: LayerDef;
  tex: WebGLTexture;
  vao: WebGLVertexArrayObject;
  count: number;
  hairWeight: number;
  seed: number;
};

const VERT = `#version 300 es
precision highp float;
in vec2 aPos;      // stage units
in vec2 aUV;
in float aHairW;   // 0..1 hair influence
uniform vec2 uView;      // drawing buffer size (px)
uniform vec2 uOrigin;    // stage origin in drawing buffer (px)
uniform float uScale;    // px per stage unit
uniform float uCenterX;
uniform float uCrownY;
uniform float uTime;
uniform float uBreath;   // 0..1
uniform float uHair;     // 0..1
uniform float uHairLayer;// 0..1 weight of this layer in the hair field
uniform float uSeed;
out vec2 vUV;
out float vStageY;

void main() {
  vec2 p = aPos;

  // ---- breathing (chest centred, waist pinned, face only follows) ----
  float yn = clamp((p.y - 40.0) / 1180.0, 0.0, 1.0);
  float chest = exp(-pow((yn - 0.64) / 0.24, 2.0));
  float headW = exp(-pow((yn - 0.20) / 0.19, 2.0));
  float ph = uTime * (6.2831853 / 4.4);
  float s = sin(ph);
  float breath = uBreath;

  p.x = uCenterX + (p.x - uCenterX) * (1.0 + 0.016 * breath * chest * s);
  p.y -= 2.2 * breath * chest * s + 1.3 * breath * headW * sin(ph - 0.55);

  // ---- hair sway: travelling wave, zero at the crown ----
  float w = aHairW * uHairLayer;
  float d = max(0.0, p.y - uCrownY);
  float fall = clamp(d / 900.0, 0.0, 1.0);
  float ph2 = uTime * 1.45 - d * 0.0050 + uSeed;
  float amp = 16.0 * uHair;
  p.x += w * amp * fall * (sin(ph2) + 0.32 * sin(ph2 * 2.27 + 1.1));
  p.y += w * amp * 0.16 * fall * cos(ph2 * 0.9);

  vec2 screen = uOrigin + p * uScale;
  vec2 clip = (screen / uView) * 2.0 - 1.0;
  gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0);
  vUV = aUV;
  vStageY = p.y;
}`;

const FRAG = `#version 300 es
precision highp float;
in vec2 vUV;
in float vStageY;
uniform sampler2D uTex;
out vec4 outColor;

void main() {
  vec4 c = texture(uTex, vUV);
  // the bust is cropped mid chest: fade the cut edge into the backdrop so the
  // character sits in the scene instead of ending on a hard line
  float v = clamp((vStageY - 930.0) / 324.0, 0.0, 1.0);
  float fade = 1.0 - v * v;
  // premultiplied output straight into ONE / ONE_MINUS_SRC_ALPHA: fully transparent
  // texels contribute nothing, so no discard is needed (and none is paid for)
  outColor = vec4(c.rgb * c.a * fade, c.a * fade);
}`;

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

/** hair weight lookup, sampled from the exported mask */
function makeMaskSampler(img: HTMLImageElement) {
  const c = document.createElement('canvas');
  c.width = img.naturalWidth;
  c.height = img.naturalHeight;
  const ctx = c.getContext('2d', { willReadFrequently: true })!;
  ctx.drawImage(img, 0, 0);
  const data = ctx.getImageData(0, 0, c.width, c.height).data;
  return (x: number, y: number): number => {
    const px = Math.min(c.width - 1, Math.max(0, Math.round((x / 1254) * c.width)));
    const py = Math.min(c.height - 1, Math.max(0, Math.round((y / 1254) * c.height)));
    return data[(py * c.width + px) * 4] / 255;
  };
}

export class IdleScene {
  readonly canvas: HTMLCanvasElement;
  private gl: WebGL2RenderingContext;
  private program: WebGLProgram;
  private loc: Record<string, WebGLUniformLocation | null> = {};
  private layers: Layer[] = [];
  private manifest: Manifest;
  private maskAt: (x: number, y: number) => number;

  time = 0;
  paused = false;
  breath = 0.5;
  hair = 0.5;
  eyeState = 'open';

  private raf = 0;
  private prevNow = 0;
  private viewW = 1;
  private viewH = 1;
  private originX = 0;
  private originY = 0;
  private scale = 1;

  // instrumentation
  frames: number[] = [];
  drawMs: number[] = [];
  firstFrameMs = 0;
  private bootAt = performance.now();
  onFrame?: (t: number) => void;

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
    for (const n of [
      'uView', 'uOrigin', 'uScale', 'uCenterX', 'uCrownY', 'uTime',
      'uBreath', 'uHair', 'uHairLayer', 'uSeed', 'uTex',
    ]) {
      this.loc[n] = gl.getUniformLocation(p, n);
    }
    gl.uniform1i(this.loc.uTex!, 0);
    gl.disable(gl.DEPTH_TEST);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    this.manifest = { stage: { w: 1254, h: 1254 }, layers: [], eyeStates: {}, crownY: 70 };
    this.maskAt = () => 0;
  }

  static async create(canvas: HTMLCanvasElement): Promise<IdleScene> {
    const gl = canvas.getContext('webgl2', {
      alpha: true,
      // no MSAA: the parts are alpha-blended sprites, so geometry AA would only
      // double-blend the layer seams and cost 4x fill rate
      antialias: false,
      premultipliedAlpha: true,
      powerPreference: 'high-performance',
    });
    if (!gl) throw new Error('webgl2-unavailable');
    const scene = new IdleScene(canvas, gl);
    await scene.load();
    return scene;
  }

  private async load(): Promise<void> {
    const gl = this.gl;
    const base = import.meta.env.BASE_URL;
    const manifest: Manifest = await (await fetch(`${base}parts/manifest.json`)).json();
    this.manifest = manifest;
    this.maskAt = makeMaskSampler(await loadImage(`${base}parts/hairmask.png`));

    const aniso = gl.getExtension('EXT_texture_filter_anisotropic');

    for (const def of manifest.layers) {
      const img = await loadImage(`${base}${def.src}`);
      const tex = gl.createTexture()!;
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_NEAREST);
      if (aniso) {
        gl.texParameterf(gl.TEXTURE_2D, aniso.TEXTURE_MAX_ANISOTROPY_EXT, 1);
      }
      gl.generateMipmap(gl.TEXTURE_2D);

      // every layer that shows hair uses the same weight, so the copies of the same
      // hair pixels that live on two layers are displaced identically (no ghosting
      // where the front hair fades in over the head)
      const hairWeight = def.name.startsWith('hair') || def.name === 'head' ? 1 : 0;
      const seed = def.name === 'hair_back' ? 0.9 : def.name === 'hair_front' ? 0 : (def.name === 'head' ? 2.1 : 0);
      const layer: Layer = { def, tex, vao: null as unknown as WebGLVertexArrayObject, count: 0, hairWeight, seed };
      this.buildMesh(layer);
      this.layers.push(layer);
    }
    this.layers.sort((a, b) => a.def.z - b.def.z || (a.def.name < b.def.name ? -1 : 1));
  }

  /** grid mesh over the layer rect (padded by the max displacement) */
  private buildMesh(layer: Layer): void {
    const gl = this.gl;
    const [rx, ry, rw, rh] = layer.def.rect;
    // the exported PNG already carries its own transparent margin, so the mesh maps
    // 1:1 onto the crop and the deformation never stretches real pixels
    const pad = 0;
    const x0 = rx - pad;
    const y0 = ry - pad;
    const x1 = rx + rw + pad;
    const y1 = ry + rh + pad;
    const segX = Math.max(8, Math.min(96, Math.round(rw / 16)));
    const segY = Math.max(8, Math.min(96, Math.round(rh / 16)));

    const pos: number[] = [];
    const uv: number[] = [];
    const hw: number[] = [];
    for (let j = 0; j <= segY; j++) {
      const v = j / segY;
      const y = y0 + (y1 - y0) * v;
      for (let i = 0; i <= segX; i++) {
        const u = i / segX;
        const x = x0 + (x1 - x0) * u;
        pos.push(x, y);
        const tu = Math.min(1, Math.max(0, (x - rx) / rw));
        const tv = Math.min(1, Math.max(0, (y - ry) / rh));
        uv.push(tu, tv);
        hw.push(layer.hairWeight > 0 ? this.maskAt(x, y) : 0);
      }
    }
    const idx: number[] = [];
    for (let j = 0; j < segY; j++) {
      for (let i = 0; i < segX; i++) {
        const a = j * (segX + 1) + i;
        const b = a + 1;
        const c = a + segX + 1;
        const d = c + 1;
        idx.push(a, c, b, b, c, d);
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
    const pl = gl.getAttribLocation(this.program, 'aPos');
    const ul = gl.getAttribLocation(this.program, 'aUV');
    const hl = gl.getAttribLocation(this.program, 'aHairW');
    mk(pos, 2, pl);
    mk(uv, 2, ul);
    mk(hw, 1, hl);
    const ib = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(idx), gl.STATIC_DRAW);
    gl.bindVertexArray(null);

    layer.vao = vao;
    layer.count = idx.length;
  }

  /** recompute the fit of the stage inside the canvas */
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
    const fit = Math.min(w / (st.w * 1.02), h / (st.h * 1.0));
    this.scale = fit;
    this.originX = (w - st.w * fit) / 2;
    this.originY = h - st.h * fit; // the bust is cropped at the stage bottom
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
    gl.uniform1f(this.loc.uTime!, this.time);
    gl.uniform1f(this.loc.uBreath!, this.breath);
    gl.uniform1f(this.loc.uHair!, this.hair);

    for (const layer of this.layers) {
      const isEye = layer.def.name.startsWith('eyes_');
      if (isEye && layer.def.name !== `eyes_${this.eyeState}`) continue;
      gl.bindVertexArray(layer.vao);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, layer.tex);
      gl.uniform1f(this.loc.uHairLayer!, layer.hairWeight);
      gl.uniform1f(this.loc.uSeed!, layer.seed);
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

      const t0 = performance.now();
      this.draw();
      const t1 = performance.now();
      if (!this.paused) {
        this.drawMs.push(t1 - t0);
        if (this.drawMs.length > 1200) this.drawMs.shift();
      }
      this.onFrame?.(this.time);
    };
    this.raf = requestAnimationFrame(loop);
  }

  stop(): void {
    cancelAnimationFrame(this.raf);
  }
}
