import { describe, expect, it } from "vitest";
import { ReactionClassifier, scoreFrame } from "./reaction_scorer";

const smile = { mouthSmileLeft: 0.9, mouthSmileRight: 0.9, cheekSquintLeft: 0.6, cheekSquintRight: 0.6 };
const frown = { mouthFrownLeft: 0.8, mouthFrownRight: 0.8, browDownLeft: 0.7, browDownRight: 0.7 };
const neutral = {};

describe("reaction scorer", () => {
  it("scores a smile positive and a frown negative", () => {
    expect(scoreFrame(smile).raw).toBeGreaterThan(0.25);
    expect(scoreFrame(frown).raw).toBeLessThan(-0.25);
    expect(scoreFrame(neutral).raw).toBe(0);
  });

  it("a held smile becomes liked", () => {
    const c = new ReactionClassifier();
    let label = "normal";
    for (let i = 0; i < 60; i++) label = c.update(i * 0.1, smile);
    expect(label).toBe("liked");
  });

  it("a held frown becomes did_not_like", () => {
    const c = new ReactionClassifier();
    let label = "normal";
    for (let i = 0; i < 60; i++) label = c.update(i * 0.1, frown);
    expect(label).toBe("did_not_like");
  });

  it("transient spikes never flip the label", () => {
    const c = new ReactionClassifier();
    const labels: string[] = [];
    for (let i = 0; i < 40; i++) labels.push(c.update(i * 0.1, i % 3 === 0 ? frown : neutral));
    expect(labels).not.toContain("did_not_like");
  });
});
