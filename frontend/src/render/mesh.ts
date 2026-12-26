/**
 * Garment mesh anchors — docs/05 §5.
 * Turns shoulder/hip (or knee, sitting mode) keypoints into a quad in
 * normalised [0..1] coordinates, plus the homography from texture to screen.
 */
import type { Anchors } from "../pose/keypoints";

/** Estimated shoulder→hip height as a multiple of shoulder width (close-up mode). */
export const TORSO_RATIO = 1.15;

export interface Point {
  x: number;
  y: number;
}

export interface GarmentQuad {
  topLeft: Point;
  topRight: Point;
  bottomLeft: Point;
  bottomRight: Point;
}

export interface MeshOptions {
  collarDrop?: number;   // fraction of shoulder width (default 0.04)
  sizeScale?: number;    // 0.85 .. 1.15 from the size chips (default 1.0)
  sittingThreshold?: number; // hip-to-shoulder vertical gap below this => sitting (default 0.10)
}

function ellipse(a: Point, b: Point, scale: number): [Point, Point] {
  const cx = (a.x + b.x) / 2;
  const cy = (a.y + b.y) / 2;
  const dx = (a.x - cx) * scale;
  const dy = (a.y - cy) * scale;
  return [{ x: cx - dx, y: cy - dy }, { x: cx + dx, y: cy + dy }];
}

export function buildQuad(anchors: Anchors, opts: MeshOptions = {}): GarmentQuad | null {
  if (anchors.status !== "ok" || !anchors.leftShoulder || !anchors.rightShoulder) {
    return null;
  }
  const collarDrop = opts.collarDrop ?? 0.04;
  const scale = opts.sizeScale ?? 1.0;

  // shoulder line, scaled around its centre
  const [ls, rs] = ellipse(anchors.leftShoulder, anchors.rightShoulder, scale);
  const drop = anchors.shoulderWidth * collarDrop;
  const topLeft = { x: ls.x, y: ls.y - drop };
  const topRight = { x: rs.x, y: rs.y - drop };

  // bottom anchors: hips when standing, knees when sitting
  let bl: Point;
  let br: Point;
  if (anchors.leftHip && anchors.rightHip) {
    [bl, br] = ellipse(anchors.leftHip, anchors.rightHip, scale);
  } else if (anchors.leftKnee && anchors.rightKnee) {
    const [kl, kr] = ellipse(anchors.leftKnee, anchors.rightKnee, scale);
    // a seated shirt ends above the knee
    const midShoulderY = (ls.y + rs.y) / 2;
    const midKneeY = (kl.y + kr.y) / 2;
    const hipY = midShoulderY + (midKneeY - midShoulderY) * 0.55;
    bl = { x: kl.x, y: hipY };
    br = { x: kr.x, y: hipY };
  } else {
    // Close-up framing (hips + knees out of frame): estimate the torso from
    // the shoulder span so the garment still has a believable height.
    const midY = ((ls.y + rs.y) / 2) + anchors.shoulderWidth * TORSO_RATIO;
    bl = { x: ls.x, y: midY };
    br = { x: rs.x, y: midY };
  }

  return { topLeft, topRight, bottomLeft: bl, bottomRight: br };
}

/** 3x3 homography mapping the unit square [0,1]^2 to the quad (TL,TR,BR,BL). */
export function squareToQuad(q: GarmentQuad, w: number, h: number): number[] {
  const p0 = { x: q.topLeft.x * w, y: q.topLeft.y * h };
  const p1 = { x: q.topRight.x * w, y: q.topRight.y * h };
  const p2 = { x: q.bottomRight.x * w, y: q.bottomRight.y * h };
  const p3 = { x: q.bottomLeft.x * w, y: q.bottomLeft.y * h };

  const sx = p0.x - p1.x + p2.x - p3.x;
  const sy = p0.y - p1.y + p2.y - p3.y;
  let g = 0;
  let hh = 0;
  if (Math.abs(sx) > 1e-9 || Math.abs(sy) > 1e-9) {
    const dx1 = p1.x - p2.x;
    const dx2 = p3.x - p2.x;
    const dy1 = p1.y - p2.y;
    const dy2 = p3.y - p2.y;
    const det = dx1 * dy2 - dx2 * dy1;
    if (Math.abs(det) > 1e-9) {
      g = (sx * dy2 - dx2 * sy) / det;
      hh = (dx1 * sy - sx * dy1) / det;
    }
  }
  return [
    p1.x - p0.x + g * p1.x, p3.x - p0.x + hh * p3.x, p0.x,
    p1.y - p0.y + g * p1.y, p3.y - p0.y + hh * p3.y, p0.y,
    g, hh, 1,
  ];
}

export function applyH(m: number[], u: number, v: number): Point {
  const w = m[6] * u + m[7] * v + m[8];
  return {
    x: (m[0] * u + m[1] * v + m[2]) / w,
    y: (m[3] * u + m[4] * v + m[5]) / w,
  };
}
