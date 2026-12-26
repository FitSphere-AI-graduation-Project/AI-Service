/**
 * Reaction scorer — mirror of backend/app/services/emotion/classifier.py.
 * docs/10 §3. Runs in the browser on FaceLandmarker blendshapes only;
 * no pixels ever leave the device.
 */
export type ReactionLabel = "liked" | "normal" | "did_not_like";

export type Blendshapes = Record<string, number>;

export const POS_THRESHOLD = 0.25;
export const NEG_THRESHOLD = -0.25;
export const HOLD_SECONDS = 1.5;
export const EMA_ALPHA = 0.2;

export function scoreFrame(bs: Blendshapes): { pos: number; neg: number; raw: number } {
  const g = (k: string) => bs[k] ?? 0;
  const smile = (g("mouthSmileLeft") + g("mouthSmileRight")) / 2;
  const squint = (g("cheekSquintLeft") + g("cheekSquintRight")) / 2;
  const frown = (g("mouthFrownLeft") + g("mouthFrownRight")) / 2;
  const brow = (g("browDownLeft") + g("browDownRight")) / 2;
  const upperUp = (g("mouthUpperUpLeft") + g("mouthUpperUpRight")) / 2;
  const sneer = g("noseSneer");

  const pos = 0.55 * smile + 0.25 * squint;
  const neg = 0.45 * frown + 0.35 * brow + 0.2 * Math.max(sneer, upperUp);
  return { pos, neg, raw: pos - neg };
}

export class EmaFilter {
  private value: number | null = null;
  constructor(private readonly alpha = EMA_ALPHA) {}

  update(x: number): number {
    this.value = this.value === null ? x : this.alpha * x + (1 - this.alpha) * this.value;
    return this.value;
  }
}

/**
 * Streaming classifier with hysteresis + 10 s session aggregator.
 * `update(tSeconds, blendshapes)` returns the session label.
 */
export class ReactionClassifier {
  private ema = new EmaFilter();
  private state: ReactionLabel = "normal"; // candidate label
  private held: ReactionLabel = "normal";  // emitted label (after HOLD_SECONDS)
  private since = 0;
  private window: Array<{ t: number; label: ReactionLabel }> = [];

  update(t: number, bs: Blendshapes): ReactionLabel {
    const { raw } = scoreFrame(bs);
    const smooth = this.ema.update(raw);

    const target: ReactionLabel =
      smooth >= POS_THRESHOLD ? "liked" : smooth <= NEG_THRESHOLD ? "did_not_like" : "normal";

    if (target !== this.state) {
      this.state = target;
      this.since = t;
    } else if (target !== this.held && t - this.since >= HOLD_SECONDS) {
      this.held = target;
    }

    this.window.push({ t, label: this.held });
    this.window = this.window.filter((w) => t - w.t <= 10);
    return this.sessionLabel(t);
  }

  sessionLabel(t: number): ReactionLabel {
    const recent = this.window.filter((w) => t - w.t <= 10);
    if (recent.length < 2) return "normal";
    const counts: Record<string, number> = {};
    for (const r of recent) counts[r.label] = (counts[r.label] ?? 0) + 1;
    let best: ReactionLabel = "normal";
    let bestCount = 0;
    for (const [label, count] of Object.entries(counts)) {
      if (count > bestCount) {
        best = label as ReactionLabel;
        bestCount = count;
      }
    }
    if (best !== "normal" && bestCount > recent.length / 2) return best;
    return "normal";
  }

  get current(): ReactionLabel {
    return this.held;
  }
}
