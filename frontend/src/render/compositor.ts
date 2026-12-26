/**
 * compositor.ts — docs/05 §6.
 *
 * Paints the video frame and the warped garment onto one output canvas, with
 * z-order handling for the wrist ("hand over shirt") and an optional mirror
 * for the selfie-camera view.
 */
import type { Landmark } from "../pose/keypoints";
import type { GarmentQuad } from "./mesh";

export interface CompositorFrame {
  /** The live camera frame (HTMLVideoElement). */
  video: HTMLVideoElement | HTMLCanvasElement;
  /** Output canvas to draw on (same pixel size as the frame). */
  target: HTMLCanvasElement;
  /** Warped garment canvas (transparent background) from warp.ts. */
  garment: HTMLCanvasElement | null;
  /** Quad in normalised coords (used for the wrist-over-shirt test). */
  quad: GarmentQuad | null;
  /** Smoothed landmarks, if the compositor should handle the wrist. */
  landmarks?: Landmark[] | null;
  /** Mirror the whole output horizontally (selfie view). */
  mirror?: boolean;
}

const WRIST_FEATHER_PX = 6;

/** Is the wrist in front of the garment (inside the quad bbox and z < shoulder z)? */
export function wristInFront(landmarks: Landmark[] | null | undefined, quad: GarmentQuad | null): boolean {
  if (!landmarks || landmarks.length < 17 || !quad) return false;
  const wl = landmarks[15];
  const wr = landmarks[16];
  const zShoulder = Math.min(landmarks[11].z ?? 0, landmarks[12].z ?? 0);
  const inside = (p: Landmark) =>
    p.x >= Math.min(quad.topLeft.x, quad.bottomLeft.x) &&
    p.x <= Math.max(quad.topRight.x, quad.bottomRight.x) &&
    p.y >= Math.min(quad.topLeft.y, quad.topRight.y) &&
    p.y <= Math.max(quad.bottomLeft.y, quad.bottomRight.y);
  const front = (p: Landmark) => (p.z ?? 0) < zShoulder;
  return (inside(wl) && front(wl)) || (inside(wr) && front(wr));
}

/**
 * Draw one composited frame. The caller passes a canvas sized to the
 * camera frame; the garment canvas is drawn with its alpha.
 */
export function composeFrame(f: CompositorFrame): void {
  const ctx = f.target.getContext("2d");
  if (!ctx) return;
  const w = f.target.width;
  const h = f.target.height;

  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, w, h);

  if (f.mirror) {
    ctx.translate(w, 0);
    ctx.scale(-1, 1);
  }

  // 1. video frame
  ctx.drawImage(f.video as CanvasImageSource, 0, 0, w, h);

  // 2. garment on top, with alpha
  if (f.garment) {
    ctx.drawImage(f.garment, 0, 0, w, h);
  }

  // 3. hand-over-shirt: redraw the arm region from the video above the shirt
  if (f.garment && wristInFront(f.landmarks, f.quad) && f.landmarks) {
    for (const p of [f.landmarks[15], f.landmarks[16]]) {
      const cx = p.x * w;
      const cy = p.y * h;
      const r = Math.max(w, h) * 0.09;
      // feathered soft ellipse: draw the arm region into a temp canvas, apply
      // a radial alpha mask, then composite it over the garment.
      const tmp = document.createElement("canvas");
      tmp.width = w;
      tmp.height = h;
      const tctx = tmp.getContext("2d");
      if (!tctx) continue;
      tctx.drawImage(f.video as CanvasImageSource, 0, 0, w, h);
      const grad = tctx.createRadialGradient(cx, cy, r - WRIST_FEATHER_PX, cx, cy, r);
      grad.addColorStop(0, "rgba(0,0,0,1)");
      grad.addColorStop(1, "rgba(0,0,0,0)");
      tctx.globalCompositeOperation = "destination-in";
      tctx.fillStyle = grad;
      tctx.beginPath();
      tctx.arc(cx, cy, r, 0, Math.PI * 2);
      tctx.fill();
      ctx.drawImage(tmp, 0, 0);
    }
  }

  ctx.restore();
}

/** Composite a still capture (video + garment) into a PNG blob URL. */
export function captureFrame(f: CompositorFrame, type = "image/png"): Promise<Blob | null> {
  const out = document.createElement("canvas");
  out.width = f.target.width;
  out.height = f.target.height;
  composeFrame({ ...f, target: out });
  return new Promise((resolve) => out.toBlob((b) => resolve(b), type, 0.95));
}
