import math
from pipeline.geometry import Contour
from pipeline.config import Config
from pipeline.metrics import to_font_units, sidebearings_for, glyph_advance, measure_slant


def _rect(x0, y0, x1, y1):
    return [Contour([("move", x0, y0), ("line", x1, y0), ("line", x1, y1),
                     ("line", x0, y1), ("close",)])]


def test_to_font_units_sets_cap_height():
    cfg = Config()
    cs = _rect(10, 10, 40, 110)  # 100px tall in image space
    out = to_font_units(cs, img_h=120, src_cap_px=100, cfg=cfg)
    ys = [p[2] for c in out for p in c.points if p[0] in ("move", "line")]
    assert abs((max(ys) - min(ys)) - cfg.cap_height) < 2
    assert abs(min(ys)) < 2  # baseline ~0


def test_sidebearings_round_tighter_than_straight():
    cfg = Config()
    assert sidebearings_for("O", cfg)[0] < sidebearings_for("H", cfg)[0]


def test_glyph_advance_positions_lsb():
    cs = _rect(0, 0, 300, 700)
    shifted, adv = glyph_advance(cs, lsb=80, rsb=80)
    xs = [p[1] for c in shifted for p in c.points if p[0] in ("move", "line")]
    assert abs(min(xs) - 80) < 1
    assert abs(adv - (300 + 160)) < 1


def test_measure_slant_detects_tilt():
    k = math.tan(math.radians(10))
    cs = [Contour([("move", 0, 0), ("line", 300, 0), ("line", 300 + k * 700, 700),
                   ("line", k * 700, 700), ("close",)])]
    ang = measure_slant(cs)
    assert ang > 0
