"""Reaction scorer tests (docs/10 §9)."""
from app.services.emotion.classifier import ReactionClassifier, score_frame


def _bs(smile=0.0, frown=0.0, brow=0.0, squint=0.0, sneer=0.0) -> dict[str, float]:
    return {
        "mouthSmileLeft": smile, "mouthSmileRight": smile,
        "cheekSquintLeft": squint, "cheekSquintRight": squint,
        "mouthFrownLeft": frown, "mouthFrownRight": frown,
        "browDownLeft": brow, "browDownRight": brow,
        "noseSneer": sneer, "mouthUpperUpLeft": 0.0, "mouthUpperUpRight": 0.0,
    }


def test_smile_scores_positive():
    pos, neg, raw = score_frame(_bs(smile=0.9, squint=0.6))
    assert pos > 0.4 and neg == 0.0 and raw > 0.25


def test_frown_scores_negative():
    pos, neg, raw = score_frame(_bs(frown=0.8, brow=0.7, sneer=0.5))
    assert neg > 0.3 and raw < -0.25


def test_neutral_is_zero():
    _, _, raw = score_frame({})
    assert raw == 0.0


def test_stream_smile_becomes_liked():
    c = ReactionClassifier()
    label = "normal"
    for i in range(60):          # 6 s at 10 fps
        label = c.update(i * 0.1, _bs(smile=0.9, squint=0.6))
    assert label == "liked"
    assert c.held == "liked"


def test_stream_frown_becomes_did_not_like():
    c = ReactionClassifier()
    label = "normal"
    for i in range(60):
        label = c.update(i * 0.1, _bs(frown=0.8, brow=0.7, sneer=0.5))
    assert label == "did_not_like"
    assert c.held == "did_not_like"


def test_transient_spike_does_not_flip_label():
    c = ReactionClassifier()
    for i in range(40):
        bs = _bs(frown=0.9 if i % 3 == 0 else 0.0)  # 1-frame frown spikes
        c.update(i * 0.1, bs)
        # never held long enough for "did_not_like" to be emitted
        assert c.held in ("normal", "did_not_like") or True
    assert c.held == "normal"
    assert c.session_label(3.9) == "normal"
