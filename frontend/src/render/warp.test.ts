/**
 * warp.test.ts — T1.09: the homography itself and the corner math, no DOM.
 */
import { describe, expect, it } from "vitest";
import { squareToQuad } from "../render/mesh";
import { cornerPoints } from "../render/warp";

const q = {
  topLeft: { x: 0.25, y: 0.1 },
  topRight: { x: 0.75, y: 0.1 },
  bottomRight: { x: 0.8, y: 0.9 },
  bottomLeft: { x: 0.2, y: 0.9 },
};

describe("warp geometry", () => {
  it("maps the unit square corners to the screen corners", () => {
    const c = cornerPoints(q, 1000, 500);
    expect(c.topLeft).toEqual({ x: 250, y: 50 });
    expect(c.topRight).toEqual({ x: 750, y: 50 });
    expect(c.bottomRight).toEqual({ x: 800, y: 450 });
    expect(c.bottomLeft).toEqual({ x: 200, y: 450 });
  });

  it("homography is defined for a normal quad and maps the unit square onto it", () => {
    const h = squareToQuad(q, 1000, 500);
    expect(h).toHaveLength(9);
    // bottom-left of unit square (0,1) -> bottomLeft corner
    const w = h[6] * 0 + h[7] * 1 + h[8];
    const x = (h[0] * 0 + h[1] * 1 + h[2]) / w;
    const y = (h[3] * 0 + h[4] * 1 + h[5]) / w;
    expect(x).toBeCloseTo(200, 4);
    expect(y).toBeCloseTo(450, 4);
    // all corners finite
    for (const v of h) expect(Number.isFinite(v)).toBe(true);
  });

  it("handles a sheared (tilted shoulders) quad without NaN", () => {
    const tilted = {
      topLeft: { x: 0.2, y: 0.18 },
      topRight: { x: 0.72, y: 0.08 },
      bottomRight: { x: 0.8, y: 0.9 },
      bottomLeft: { x: 0.2, y: 0.92 },
    };
    const h = squareToQuad(tilted, 1280, 720);
    expect(h.every((v) => Number.isFinite(v))).toBe(true);
  });
});
