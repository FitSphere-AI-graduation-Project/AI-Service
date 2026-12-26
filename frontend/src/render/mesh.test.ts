import { describe, expect, it } from "vitest";
import { applyH, buildQuad, squareToQuad } from "./mesh";
import type { Anchors } from "../pose/keypoints";

const anchors: Anchors = {
  status: "ok",
  leftShoulder: { x: 0.3, y: 0.3, visibility: 0.9 },
  rightShoulder: { x: 0.7, y: 0.3, visibility: 0.9 },
  leftHip: { x: 0.35, y: 0.6, visibility: 0.9 },
  rightHip: { x: 0.65, y: 0.6, visibility: 0.9 },
  shoulderWidth: 0.4,
};

describe("garment mesh", () => {
  it("builds a quad from shoulders and hips", () => {
    const q = buildQuad(anchors)!;
    expect(q).not.toBeNull();
    expect(q.topLeft.y).toBeLessThan(0.3); // collar drop above the shoulder line
    expect(q.bottomLeft.y).toBeCloseTo(0.6, 5);
  });

  it("falls back to knees when hips are hidden (sitting mode)", () => {
    const sitting: Anchors = {
      status: "ok",
      leftShoulder: { x: 0.3, y: 0.3 },
      rightShoulder: { x: 0.7, y: 0.3 },
      leftKnee: { x: 0.35, y: 0.7 },
      rightKnee: { x: 0.65, y: 0.7 },
      shoulderWidth: 0.4,
    };
    const q = buildQuad(sitting)!;
    expect(q.bottomLeft.y).toBeLessThan(0.7); // shirt ends above the knee
    expect(q.bottomLeft.y).toBeGreaterThan(0.3);
  });

  it("returns null when there is no person", () => {
    expect(buildQuad({ status: "no_person", shoulderWidth: 0 })).toBeNull();
  });

  it("homography maps the unit square corners onto the quad", () => {
    const q = buildQuad(anchors)!;
    const m = squareToQuad(q, 1000, 1000);
    const tl = applyH(m, 0, 0);
    const br = applyH(m, 1, 1);
    expect(tl.x).toBeCloseTo(q.topLeft.x * 1000, 3);
    expect(tl.y).toBeCloseTo(q.topLeft.y * 1000, 3);
    expect(br.x).toBeCloseTo(q.bottomRight.x * 1000, 3);
    expect(br.y).toBeCloseTo(q.bottomRight.y * 1000, 3);
  });
});

describe("close-up framing (hips + knees out of frame)", () => {
  it("estimates a torso from the shoulders instead of returning null", () => {
    const closeUp: Anchors = {
      status: "ok",
      leftShoulder: { x: 0.3, y: 0.4, z: -0.05, visibility: 0.95 },
      rightShoulder: { x: 0.7, y: 0.4, z: -0.05, visibility: 0.95 },
      torsoEstimate: true,
      shoulderWidth: 0.4,
    };
    const q = buildQuad(closeUp)!;
    expect(q).not.toBeNull();
    expect(q.bottomLeft.y).toBeGreaterThan(q.topLeft.y + 0.4);
    expect(q.bottomLeft.y).toBeLessThan(1.2);
  });
});
