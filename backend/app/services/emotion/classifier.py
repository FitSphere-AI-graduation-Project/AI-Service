"""Reaction scorer — blendshape heuristics → liked / normal / did_not_like.

Mirrors frontend/src/pose/reaction_scorer.ts so the logic can be unit-tested in
Python. No image is ever passed here; the browser sends only the final label
(docs/10 §3).
"""
from __future__ import annotations

POS_THRESHOLD = 0.25
NEG_THRESHOLD = -0.25
HOLD_SECONDS = 1.5
EMA_ALPHA = 0.2


def score_frame(bs: dict[str, float]) -> tuple[float, float, float]:
    """Return (positive, negative, raw) for one frame's blendshape dict."""
    g = lambda k: float(bs.get(k, 0.0))  # noqa: E731
    smile = (g("mouthSmileLeft") + g("mouthSmileRight")) / 2
    squint = (g("cheekSquintLeft") + g("cheekSquintRight")) / 2
    frown = (g("mouthFrownLeft") + g("mouthFrownRight")) / 2
    brow = (g("browDownLeft") + g("browDownRight")) / 2
    upper_up = (g("mouthUpperUpLeft") + g("mouthUpperUpRight")) / 2
    sneer = g("noseSneer")

    pos = 0.55 * smile + 0.25 * squint
    neg = 0.45 * frown + 0.35 * brow + 0.20 * max(sneer, upper_up)
    return pos, neg, pos - neg


class EmaFilter:
    def __init__(self, alpha: float = EMA_ALPHA) -> None:
        self.alpha = alpha
        self.value: float | None = None

    def update(self, x: float) -> float:
        if self.value is None:
            self.value = x
        else:
            self.value = self.alpha * x + (1 - self.alpha) * self.value
        return self.value


class ReactionClassifier:
    """Streaming classifier with EMA + hysteresis + a 10 s session aggregator.

    A label is only *emitted* after the smoothed score stays past its threshold
    for HOLD_SECONDS (docs/10 §3). Transient spikes (blinks, talking, a single
    odd frame) therefore never flip the label.
    """

    def __init__(self) -> None:
        self.ema = EmaFilter()
        self.state = "normal"       # candidate label
        self.held = "normal"        # emitted label
        self._since = 0.0
        self._window: list[tuple[float, str]] = []

    def update(self, t: float, bs: dict[str, float]) -> str:
        _, _, raw = score_frame(bs)
        smooth = self.ema.update(raw)

        if smooth >= POS_THRESHOLD:
            target = "liked"
        elif smooth <= NEG_THRESHOLD:
            target = "did_not_like"
        else:
            target = "normal"

        if target != self.state:
            self.state = target
            self._since = t
        elif target != self.held and t - self._since >= HOLD_SECONDS:
            self.held = target

        self._window.append((t, self.held))
        self._window = [(tt, lbl) for tt, lbl in self._window if t - tt <= 10.0]
        return self.session_label(t)

    def session_label(self, t: float) -> str:
        recent = [lbl for tt, lbl in self._window if t - tt <= 10.0]
        if len(recent) < 2:
            return "normal"
        counts = {lbl: recent.count(lbl) for lbl in set(recent)}
        best = max(counts, key=lambda lbl: counts[lbl])
        if best != "normal" and counts[best] > len(recent) / 2:
            return best
        # "normal" is the majority, or no non-normal label dominates -> normal
        return "normal"
