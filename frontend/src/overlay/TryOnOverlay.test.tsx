/**
 * TryOnOverlay.test.tsx — T1.14 failure UX + T1.17 accessibility.
 *
 * jsdom has no camera and no wasm, so every render here lands on one of the
 * failure paths — exactly what we want to cover.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { TryOnOverlay } from "./TryOnOverlay";

const colours = [
  { label: "Blue", url: "/g/blue.png" },
  { label: "White", url: "/g/white.png" },
];

afterEach(() => cleanup());

beforeEach(() => {
  // jsdom does not implement mediaDevices
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: { getUserMedia: vi.fn().mockRejectedValue(Object.assign(new Error("denied"), { name: "NotAllowedError" })) },
  });
});

describe("TryOnOverlay failure UX", () => {
  it("shows the permission message and both ways out", async () => {
    const fallback = vi.fn();
    render(<TryOnOverlay colours={colours} onFallbackToPhoto={fallback} />);
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("Camera permission was denied");
    expect(screen.getByRole("button", { name: /try again/i })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /upload a photo/i }));
    expect(fallback).toHaveBeenCalled();
  });

  it("disables the controls while the start failed", async () => {
    render(<TryOnOverlay colours={colours} />);
    await screen.findByRole("alert");
    expect((screen.getByRole("radio", { name: "M" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("keeps the controls keyboard reachable and labelled", async () => {
    render(<TryOnOverlay colours={colours} />);
    await screen.findByRole("alert");
    expect(screen.getByRole("toolbar", { name: /try-on controls/i })).toBeTruthy();
    expect(screen.getByRole("radiogroup", { name: /size/i })).toBeTruthy();
    expect(screen.getByRole("radiogroup", { name: /colour/i })).toBeTruthy();
    expect(screen.getByRole("radio", { name: "Blue" }).getAttribute("aria-checked")).toBe("true");
    expect(screen.getByRole("status")).toBeTruthy();
  });
});
