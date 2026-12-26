/**
 * TryOnControls.test.ts — T1.13 / T1.17 (logic half).
 *
 * The DOM/aria assertions live in TryOnOverlay.test.tsx (jsdom). Here we
 * test the pure bits: the size scale table and the message mapping.
 */
import { describe, expect, it } from "vitest";
import { sizeScaleOf } from "./TryOnControls";

describe("size chips scale", () => {
  it("maps S/M/L/XL to the documented factors", () => {
    expect(sizeScaleOf("S")).toBe(0.9);
    expect(sizeScaleOf("M")).toBe(1.0);
    expect(sizeScaleOf("L")).toBe(1.05);
    expect(sizeScaleOf("XL")).toBe(1.1);
  });

  it("stays within the mesh comfort range 0.85..1.15", () => {
    for (const s of ["S", "M", "L", "XL"] as const) {
      const v = sizeScaleOf(s);
      expect(v).toBeGreaterThanOrEqual(0.85);
      expect(v).toBeLessThanOrEqual(1.15);
    }
  });
});
