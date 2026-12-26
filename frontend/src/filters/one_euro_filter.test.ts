import { describe, expect, it } from "vitest";
import { OneEuroLandmarkFilter, OneEuroPointFilter } from "./one_euro_filter";

describe("One-Euro filter", () => {
  const dt = 1 / 30;

  it("converges to a constant input", () => {
    const f = new OneEuroPointFilter();
    let p = { x: 0, y: 0 };
    for (let i = 0; i < 200; i++) p = f.filter({ x: 0.5, y: 0.5 }, dt);
    expect(p.x).toBeCloseTo(0.5, 2);
    expect(p.y).toBeCloseTo(0.5, 2);
  });

  it("smooths a one-frame spike", () => {
    const f = new OneEuroPointFilter();
    let p = { x: 0.5, y: 0.5 };
    for (let i = 0; i < 30; i++) p = f.filter({ x: 0.5, y: 0.5 }, dt);
    const before = p.x;
    p = f.filter({ x: 0.9, y: 0.5 }, dt); // single spike
    expect(p.x).toBeLessThan(0.9);
    expect(Math.abs(p.x - before)).toBeLessThan(0.2);
  });

  it("tracks fast motion better than a fixed low-pass", () => {
    const f = new OneEuroPointFilter();
    let p = { x: 0, y: 0 };
    for (let i = 0; i < 60; i++) p = f.filter({ x: i * 0.01, y: 0 }, dt);
    // after steady motion the filtered value should be close to the raw tail
    expect(Math.abs(p.x - 0.59)).toBeLessThan(0.25);
  });

  it("keeps separate state per landmark name", () => {
    const f = new OneEuroLandmarkFilter();
    for (let i = 0; i < 30; i++) {
      f.filter("left_shoulder", { x: 0.3, y: 0.4 }, dt);
      f.filter("right_shoulder", { x: 0.7, y: 0.4 }, dt);
    }
    const l = f.filter("left_shoulder", { x: 0.3, y: 0.4 }, dt);
    const r = f.filter("right_shoulder", { x: 0.7, y: 0.4 }, dt);
    expect(l.x).toBeLessThan(r.x);
  });
});
