/**
 * warp.ts — docs/05 §5, §10.
 *
 * Homography warp of a garment image (RGBA) onto a quad in screen space.
 *
 * Two paths with the same API:
 *   - WebGL (default): vertex shader maps the unit square to the quad,
 *     fragment shader samples the garment texture.
 *   - Canvas2D fallback (no WebGL): draws the garment as an affine-mapped
 *     parallelogram approximation.
 *
 * The homography itself comes from mesh.ts (`squareToQuad`) so both paths
 * agree on where the corners land.
 */
import type { GarmentQuad, Point } from "./mesh";
import { squareToQuad } from "./mesh";

export type WarpBackend = "webgl" | "canvas2d";

export interface WarpResult {
  backend: WarpBackend;
  /** The canvas/bitmap holding the warped garment, ready to be drawn. */
  canvas: HTMLCanvasElement;
  /** Screen-space corners actually drawn (TL, TR, BR, BL). */
  corners: { topLeft: Point; topRight: Point; bottomRight: Point; bottomLeft: Point };
  /** true when the quad was non-degenerate and the garment was drawn. */
  drawn: boolean;
}

const VERTEX_SHADER = `
attribute vec2 aPos;      // unit square [0..1]^2
attribute vec2 aUv;       // texture coords
uniform mat3 uH;          // unit square -> screen pixels
varying vec2 vUv;
void main() {
  vec3 p = uH * vec3(aPos, 1.0);
  vec2 screen = p.xy / p.z;                    // pixel space
  vec2 clip = (screen / uViewport) * 2.0 - 1.0;
  gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0);
  vUv = aUv;
}`;

const FRAGMENT_SHADER = `
precision mediump float;
uniform sampler2D uTex;
varying vec2 vUv;
void main() {
  vec4 c = texture2D(uTex, vUv);
  if (c.a < 0.01) discard;
  gl_FragColor = c;
}`;

function compile(gl: WebGLRenderingContext, type: number, src: string): WebGLShader {
  const sh = gl.createShader(type);
  if (!sh) throw new Error("warp: createShader failed");
  gl.shaderSource(sh, src);
  gl.compileShader(sh);
  if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
    const log = gl.getShaderInfoLog(sh) ?? "unknown";
    gl.deleteShader(sh);
    throw new Error("warp: shader compile failed: " + log);
  }
  return sh;
}

function buildProgram(gl: WebGLRenderingContext): WebGLProgram {
  const vs = compile(gl, gl.VERTEX_SHADER, VERTEX_SHADER);
  const fs = compile(gl, gl.FRAGMENT_SHADER, FRAGMENT_SHADER);
  const prog = gl.createProgram();
  if (!prog) throw new Error("warp: createProgram failed");
  gl.attachShader(prog, vs);
  gl.attachShader(prog, fs);
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
    const log = gl.getProgramInfoLog(prog) ?? "unknown";
    throw new Error("warp: program link failed: " + log);
  }
  gl.deleteShader(vs);
  gl.deleteShader(fs);
  return prog;
}

export function cornerPoints(q: GarmentQuad, w: number, h: number) {
  return {
    topLeft: { x: q.topLeft.x * w, y: q.topLeft.y * h },
    topRight: { x: q.topRight.x * w, y: q.topRight.y * h },
    bottomRight: { x: q.bottomRight.x * w, y: q.bottomRight.y * h },
    bottomLeft: { x: q.bottomLeft.x * w, y: q.bottomLeft.y * h },
  };
}

/** Create an offscreen canvas + detect whether a WebGL context is available. */
export function createWarpCanvas(width: number, height: number): { canvas: HTMLCanvasElement; backend: WarpBackend } {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  let backend: WarpBackend = "canvas2d";
  try {
    const probe = document.createElement("canvas").getContext("webgl");
    if (probe) backend = "webgl";
  } catch {
    backend = "canvas2d";
  }
  return { canvas, backend };
}

/**
 * Warp `garment` onto the quad `q` (normalised [0..1] coords) and return the
 * composited result canvas. `width`/`height` are the output pixel size.
 */
export function warpGarment(
  garment: CanvasImageSource,
  garmentWidth: number,
  garmentHeight: number,
  q: GarmentQuad,
  width: number,
  height: number,
): WarpResult {
  const corners = cornerPoints(q, width, height);
  const { canvas, backend } = createWarpCanvas(width, height);

  if (backend === "webgl") {
    try {
      const gl = canvas.getContext("webgl");
      if (!gl) throw new Error("no gl");
      const drawn = drawWebGL(gl, garment, q, width, height);
      return { backend: "webgl", canvas, corners, drawn };
    } catch {
      // fall through to 2D
    }
  }
  const ctx = canvas.getContext("2d");
  const drawn = ctx ? drawCanvas2D(ctx, garment, garmentWidth, garmentHeight, corners) : false;
  return { backend: "canvas2d", canvas, corners, drawn };
}

/**
 * Fast path for the per-frame loop: a persistent WebGL warp canvas that is
 * re-rendered every frame from the same garment texture (no program/texture
 * churn per frame). Falls back to `warpGarment` when WebGL is unavailable.
 */
export class GarmentWarper {
  readonly canvas: HTMLCanvasElement;
  readonly backend: WarpBackend;
  private gl: WebGLRenderingContext | null = null;
  private prog: WebGLProgram | null = null;
  private tex: WebGLTexture | null = null;
  private posBuf: WebGLBuffer | null = null;
  private uvBuf: WebGLBuffer | null = null;
  private aPos = -1;
  private aUv = -1;
  private uH: WebGLUniformLocation | null = null;
  private uViewport: WebGLUniformLocation | null = null;
  private uTex: WebGLUniformLocation | null = null;
  private garment: TexImageSource;
  private gw: number;
  private gh: number;
  private width: number;
  private height: number;

  constructor(garment: TexImageSource, gw: number, gh: number, width: number, height: number) {
    this.garment = garment;
    this.gw = gw;
    this.gh = gh;
    this.width = width;
    this.height = height;
    const built = createWarpCanvas(width, height);
    this.canvas = built.canvas;
    this.backend = built.backend;
    if (built.backend === "webgl") {
      try {
        this.initGL();
      } catch {
        this.backend = "canvas2d";
      }
    }
  }

  private initGL(): void {
    const gl = this.canvas.getContext("webgl");
    if (!gl) throw new Error("no gl");
    const prog = buildProgram(gl);
    gl.useProgram(prog);
    const posBuf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, posBuf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 1, 1, 0, 1]), gl.STATIC_DRAW);
    const aPos = gl.getAttribLocation(prog, "aPos");
    gl.enableVertexAttribArray(aPos);
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);
    const uvBuf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, uvBuf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 1, 1, 0, 1]), gl.STATIC_DRAW);
    const aUv = gl.getAttribLocation(prog, "aUv");
    gl.enableVertexAttribArray(aUv);
    gl.vertexAttribPointer(aUv, 2, gl.FLOAT, false, 0, 0);
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, 0);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, this.garment);
    this.prog = prog;
    this.posBuf = posBuf;
    this.uvBuf = uvBuf;
    this.tex = tex;
    this.aPos = aPos;
    this.aUv = aUv;
    this.gl = gl;
    this.uH = gl.getUniformLocation(prog, "uH");
    this.uViewport = gl.getUniformLocation(prog, "uViewport");
    this.uTex = gl.getUniformLocation(prog, "uTex");
  }

  /** Resize the internal canvas when the output canvas changes (camera ready). */
  resize(width: number, height: number): boolean {
    if (this.width === width && this.height === height) return false;
    this.width = width;
    this.height = height;
    this.canvas.width = width;
    this.canvas.height = height;
    if (this.gl) {
      this.dispose();
      this.gl = null;
    }
    if (this.backend === "webgl") {
      try {
        this.initGL();
      } catch {
        (this as any).backend = "canvas2d";
      }
    }
    return true;
  }

  /** Swap the garment texture (colour variant) without rebuilding the program. */
  setGarment(garment: TexImageSource, gw: number, gh: number): void {
    this.garment = garment;
    this.gw = gw;
    this.gh = gh;
    const gl = this.gl;
    if (gl && this.tex) {
      gl.bindTexture(gl.TEXTURE_2D, this.tex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, garment as TexImageSource);
    }
  }

  /** Re-render for the current quad. Returns false when the quad is degenerate. */
  render(q: GarmentQuad): boolean {
    if (this.gl && this.prog && this.uH && this.uViewport && this.uTex) {
      const gl = this.gl;
      gl.useProgram(this.prog);
      gl.uniformMatrix3fv(this.uH, false, new Float32Array(squareToQuad(q, this.width, this.height)));
      gl.uniform2f(this.uViewport, this.width, this.height);
      gl.uniform1i(this.uTex, 0);
      gl.viewport(0, 0, this.width, this.height);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.drawArrays(gl.TRIANGLE_FAN, 0, 4);
      return true;
    }
    const ctx = this.canvas.getContext("2d");
    if (!ctx) return false;
    ctx.clearRect(0, 0, this.width, this.height);
    return drawCanvas2D(ctx, this.garment as CanvasImageSource, this.gw, this.gh, cornerPoints(q, this.width, this.height));
  }

  dispose(): void {
    const gl = this.gl;
    if (!gl) return;
    if (this.tex) gl.deleteTexture(this.tex);
    if (this.posBuf) gl.deleteBuffer(this.posBuf);
    if (this.uvBuf) gl.deleteBuffer(this.uvBuf);
    if (this.prog) gl.deleteProgram(this.prog);
    this.gl = null;
    this.tex = null;
    this.posBuf = null;
    this.uvBuf = null;
    this.prog = null;
  }
}

function drawWebGL(
  gl: WebGLRenderingContext,
  garment: CanvasImageSource,
  q: GarmentQuad,
  width: number,
  height: number,
): boolean {
  const prog = buildProgram(gl);
  gl.useProgram(prog);

  // unit square as two triangles (TL, TR, BR, BL)
  const pos = new Float32Array([0, 0, 1, 0, 1, 1, 0, 1]);
  const uv = new Float32Array([0, 0, 1, 0, 1, 1, 0, 1]);
  const posBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, posBuf);
  gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW);
  const aPos = gl.getAttribLocation(prog, "aPos");
  gl.enableVertexAttribArray(aPos);
  gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

  const uvBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, uvBuf);
  gl.bufferData(gl.ARRAY_BUFFER, uv, gl.STATIC_DRAW);
  const aUv = gl.getAttribLocation(prog, "aUv");
  gl.enableVertexAttribArray(aUv);
  gl.vertexAttribPointer(aUv, 2, gl.FLOAT, false, 0, 0);

  const h = squareToQuad(q, width, height);
  const uH = gl.getUniformLocation(prog, "uH");
  gl.uniformMatrix3fv(uH, false, new Float32Array(h));

  const uViewport = gl.getUniformLocation(prog, "uViewport");
  gl.uniform2f(uViewport, width, height);

  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, 0);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, garment as TexImageSource);
  gl.uniform1i(gl.getUniformLocation(prog, "uTex"), 0);

  gl.viewport(0, 0, width, height);
  gl.clearColor(0, 0, 0, 0);
  gl.clear(gl.COLOR_BUFFER_BIT);
  gl.drawArrays(gl.TRIANGLE_FAN, 0, 4);

  gl.deleteBuffer(posBuf);
  gl.deleteBuffer(uvBuf);
  gl.deleteTexture(tex);
  gl.deleteProgram(prog);
  return true;
}

function drawCanvas2D(
  ctx: CanvasRenderingContext2D,
  garment: CanvasImageSource,
  gw: number,
  gh: number,
  c: { topLeft: Point; topRight: Point; bottomRight: Point; bottomLeft: Point },
): boolean {
  const p0 = c.topLeft;
  const p1 = c.topRight;
  const p2 = c.bottomRight;
  const p3 = c.bottomLeft;
  // degenerate quad -> skip
  const area = Math.abs((p1.x - p0.x) * (p3.y - p0.y) - (p3.x - p0.x) * (p1.y - p0.y));
  if (area < 1) return false;

  // affine approximation of the homography: map the garment image rect to a
  // parallelogram through the top-left / top-right / bottom-left corners, then
  // clip to the true quad so the silhouette stays right.
  const sx = (p1.x - p0.x) / gw;
  const sy = (p1.y - p0.y) / gw;
  const tx = (p3.x - p0.x) / gh;
  const ty = (p3.y - p0.y) / gh;

  ctx.save();
  ctx.beginPath();
  ctx.moveTo(p0.x, p0.y);
  ctx.lineTo(p1.x, p1.y);
  ctx.lineTo(p2.x, p2.y);
  ctx.lineTo(p3.x, p3.y);
  ctx.closePath();
  ctx.clip();
  ctx.setTransform(sx, sy, tx, ty, p0.x, p0.y);
  ctx.drawImage(garment, 0, 0, gw, gh);
  ctx.restore();
  return true;
}
