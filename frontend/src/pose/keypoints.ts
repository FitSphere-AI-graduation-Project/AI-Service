/**
 * Pose landmark indices — MediaPipe BlazePose (33 points) — docs/05 §3.
 */
export const KEYPOINTS = {
  NOSE: 0,
  LEFT_EAR: 7,
  RIGHT_EAR: 8,
  LEFT_SHOULDER: 11,
  RIGHT_SHOULDER: 12,
  LEFT_ELBOW: 13,
  RIGHT_ELBOW: 14,
  LEFT_WRIST: 15,
  RIGHT_WRIST: 16,
  LEFT_HIP: 23,
  RIGHT_HIP: 24,
  LEFT_KNEE: 25,
  RIGHT_KNEE: 26,
  LEFT_ANKLE: 27,
  RIGHT_ANKLE: 28,
} as const;

export interface Landmark {
  x: number;
  y: number;
  z?: number;
  visibility?: number;
}

export type AnchorsStatus = "ok" | "no_person" | "too_far" | "low_visibility";

export interface Anchors {
  status: AnchorsStatus;
  leftShoulder?: Landmark;
  rightShoulder?: Landmark;
  leftHip?: Landmark;
  rightHip?: Landmark;
  leftKnee?: Landmark;
  rightKnee?: Landmark;
  /** True when both hips and knees are out of frame (close-up webcam). */
  torsoEstimate?: boolean;
  shoulderWidth: number;
}

export const MIN_VISIBILITY = 0.6;
export const TOO_FAR_WIDTH = 0.15; // shoulder span relative to frame width
/** Estimated shoulder→hip height as a multiple of shoulder width (close-up mode). */
export const TORSO_RATIO = 1.15;

/**
 * Pick the anchor landmarks from the 33 points and decide whether the body
 * is usable for the overlay.
 */
export function extractAnchors(lm: Landmark[]): Anchors {
  if (!lm || lm.length < 29) {
    return { status: "no_person", shoulderWidth: 0 };
  }
  const ls = lm[KEYPOINTS.LEFT_SHOULDER];
  const rs = lm[KEYPOINTS.RIGHT_SHOULDER];
  const lh = lm[KEYPOINTS.LEFT_HIP];
  const rh = lm[KEYPOINTS.RIGHT_HIP];
  const lk = lm[KEYPOINTS.LEFT_KNEE];
  const rk = lm[KEYPOINTS.RIGHT_KNEE];

  const vis = (p: Landmark) => p.visibility ?? 1;
  const shouldersVisible = vis(ls) >= MIN_VISIBILITY && vis(rs) >= MIN_VISIBILITY;
  if (!shouldersVisible) {
    return { status: "no_person", shoulderWidth: 0 };
  }
  const shoulderWidth = Math.hypot(ls.x - rs.x, ls.y - rs.y);
  if (shoulderWidth < TOO_FAR_WIDTH) {
    return { status: "too_far", shoulderWidth };
  }

  // Ground truth first: hips (standing) or knees (sitting). When both are out
  // of frame (close-up webcam) we tell mesh.ts to estimate the torso from the
  // shoulders via `torsoEstimate`.
  const hipsVisible = vis(lh) >= MIN_VISIBILITY && vis(rh) >= MIN_VISIBILITY;
  const kneesVisible = vis(lk) >= MIN_VISIBILITY && vis(rk) >= MIN_VISIBILITY;

  return {
    status: "ok",
    leftShoulder: ls,
    rightShoulder: rs,
    leftHip: hipsVisible ? lh : undefined,
    rightHip: hipsVisible ? rh : undefined,
    leftKnee: hipsVisible || !kneesVisible ? undefined : lk,
    rightKnee: hipsVisible || !kneesVisible ? undefined : rk,
    torsoEstimate: !hipsVisible && !kneesVisible,
    shoulderWidth,
  };
}

export function lineAngle(a: Landmark, b: Landmark): number {
  return Math.atan2(b.y - a.y, b.x - a.x);
}
