/**
 * compositor.test.ts — T1.10: the z-order decision (wrist over shirt).
 */
import { describe, expect, it } from "vitest";
import { wristInFront } from "../render/compositor";
import type { GarmentQuad } from "../render/mesh";
import type { Landmark } from "../pose/keypoints";

const quad: GarmentQuad = {
  topLeft: { x: 0.2, y: 0.2 },
  topRight: { x: 0.8, y: 0.2 },
  bottomRight: { x: 0.8, y: 0.8 },
  bottomLeft: { x: 0.2, y: 0.8 },
};

function landmarks(overrides: Partial<Record<number, Landmark>> = {}): Landmark[] {
  const lm: Landmark[] = Array.from({ length: 33 }, () => ({ x: 0.5, y: 0.5, z: 0, visibility: 1 }));
  lm[11] = { x: 0.3, y: 0.25, z: 0, visibility: 1 };
  lm[12] = { x: 0.7, y: 0.25, z: 0, visibility: 1 };
  lm[15] = { x: 0.9, y: 0.5, z: 0, visibility: 1 };
  lm[16] = { x: 0.95, y: 0.5, z: 0, visibility: 1 };
  for (const [k, v] of Object.entries(overrides)) lm[Number(k)] = v as Landmark;
  return lm;
}

describe("wristInFront", () => {
  it("is false when the wrists are outside the shirt", () => {
    expect(wristInFront(landmarks(), quad)).toBe(false);
  });

  it("is true when a wrist is inside the quad and closer than the shoulders", () => {
    const lm = landmarks({ 15: { x: 0.5, y: 0.5, z: -0.5, visibility: 1 } });
    expect(wristInFront(lm, quad)).toBe(true);
  });

  it("is false when the wrist is inside but behind the shoulders", () => {
    const lm = landmarks({ 15: { x: 0.5, y: 0.5, z: 0.5, visibility: 1 } });
    expect(wristInFront(lm, quad)).toBe(false);
  });

  it("is false when there are no landmarks or no quad", () => {
    expect(wristInFront(null, quad)).toBe(false);
    expect(wristInFront(landmarks({ 15: { x: 0.5, y: 0.5, z: -1 } }), null)).toBe(false);
  });
});
