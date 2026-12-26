import { describe, expect, it } from "vitest";
import { extractAnchors, type Landmark } from "./keypoints";

function pts(overrides: Record<number, Partial<Landmark>> = {}): Landmark[] {
  const lm: Landmark[] = Array.from({ length: 33 }, () => ({ x: 0.5, y: 0.8, z: 0, visibility: 0.1 }));
  lm[0] = { x: 0.5, y: 0.2, visibility: 0.99 };
  lm[11] = { x: 0.3, y: 0.35, visibility: 0.95 };
  lm[12] = { x: 0.7, y: 0.35, visibility: 0.95 };
  lm[23] = { x: 0.35, y: 0.7, visibility: 0.95 };
  lm[24] = { x: 0.65, y: 0.7, visibility: 0.95 };
  for (const [i, o] of Object.entries(overrides)) lm[Number(i)] = { ...lm[Number(i)], ...o };
  return lm;
}

describe("extractAnchors", () => {
  it("keeps standing mode when the hips are visible", () => {
    const a = extractAnchors(pts());
    expect(a.status).toBe("ok");
    expect(a.leftHip).toBeTruthy();
    expect(a.torsoEstimate).toBeFalsy();
  });

  it("falls back to knees when the hips are hidden (sitting)", () => {
    const a = extractAnchors(
      pts({
        23: { visibility: 0.1 },
        24: { visibility: 0.1 },
        25: { x: 0.35, y: 0.85, visibility: 0.9 },
        26: { x: 0.65, y: 0.85, visibility: 0.9 },
      }),
    );
    expect(a.status).toBe("ok");
    expect(a.leftKnee).toBeTruthy();
    expect(a.leftHip).toBeUndefined();
  });

  it("accepts close-up framing when hips and knees are both out of frame", () => {
    const a = extractAnchors(
      pts({
        23: { visibility: 0.05 },
        24: { visibility: 0.05 },
        25: { visibility: 0.05 },
        26: { visibility: 0.05 },
      }),
    );
    expect(a.status).toBe("ok");
    expect(a.torsoEstimate).toBe(true);
    expect(a.shoulderWidth).toBeGreaterThan(0.15);
  });

  it("still reports no_person when the shoulders are not visible", () => {
    const a = extractAnchors(pts({ 11: { visibility: 0.2 }, 12: { visibility: 0.2 } }));
    expect(a.status).toBe("no_person");
  });
});
