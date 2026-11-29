import numpy as np
from pipeline.config import Config
from pipeline.metrics import optical_sidebearings
from pipeline.geometry import distress


def _letter_bitmap(kind):
    """Build a tiny upright test glyph (ink=0/white=255)."""
    img = np.full((100, 80), 255, np.uint8)
    if kind == "flat":          # a solid vertical bar hugging the left edge (like I/H stem)
        img[5:95, 10:30] = 0
    elif kind == "round":       # a ring that recedes on both sides (like O)
        yy, xx = np.ogrid[:100, :80]
        r = ((yy - 50) / 45) ** 2 + ((xx - 40) / 30) ** 2
        img[(r <= 1) & (r >= 0.45)] = 0
    return img


def test_optical_spacing_flat_gets_more_than_round():
    cfg = Config()
    flat = optical_sidebearings(_letter_bitmap("flat"), scale=7.0, cfg=cfg)
    round_ = optical_sidebearings(_letter_bitmap("round"), scale=7.0, cfg=cfg)
    # a flat left edge earns the full target; a receding round edge tucks in
    assert flat[0] > round_[0]


def test_optical_spacing_within_bounds():
    cfg = Config()
    lsb, rsb = optical_sidebearings(_letter_bitmap("round"), scale=7.0, cfg=cfg)
    assert cfg.space_min <= lsb <= cfg.space_max
    assert cfg.space_min <= rsb <= cfg.space_max


def test_distress_changes_pixels_and_is_deterministic():
    img = np.full((60, 60), 255, np.uint8)
    img[10:50, 10:50] = 0
    a = distress(img, amount=0.6, seed=42)
    b = distress(img, amount=0.6, seed=42)
    assert np.array_equal(a, b)            # reproducible
    assert not np.array_equal(a, img)      # actually added texture


def test_distress_zero_is_noop():
    img = np.full((40, 40), 255, np.uint8)
    img[5:35, 5:35] = 0
    assert np.array_equal(distress(img, 0.0, seed=1), img)
