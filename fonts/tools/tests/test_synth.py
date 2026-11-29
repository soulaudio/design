from pipeline.geometry import Contour, contour_bbox
from pipeline.config import Config
from pipeline.synth import synth_zero, synth_J, lowercase_components, space_advance


def _box(w, h):
    return [Contour([("move", 0, 0), ("line", w, 0), ("line", w, h),
                     ("line", 0, h), ("close",)])]


def test_zero_copies_O():
    o = _box(400, 700)
    z = synth_zero({"O": o})
    assert contour_bbox(z) == contour_bbox(o)


def test_J_has_height_near_cap():
    cfg = Config()
    glyphs = {"I": _box(90, 700), "U": _box(380, 700)}
    j = synth_J(glyphs, cfg)
    x0, y0, x1, y1 = contour_bbox(j)
    assert 650 <= (y1 - y0) <= 760


def test_lowercase_maps_all_26():
    m = lowercase_components()
    assert len(m) == 26 and m["a"] == "A" and m["z"] == "Z"


def test_space_positive():
    assert space_advance(Config()) > 0
