import string
from pipeline.geometry import Contour, contour_bbox


def synth_zero(glyphs):
    """Digit 0 reuses the O outline (user decision)."""
    return [Contour(list(c.points)) for c in glyphs["O"]]


def _stroke_weight(glyphs):
    if "I" in glyphs:
        x0, _, x1, _ = contour_bbox(glyphs["I"])
        return max(40, x1 - x0)
    return 110


def synth_J(glyphs, cfg):
    """Parametric fallback J (used only if the real scanned J is unavailable).

    A stem down the right that curves left into a hook at the baseline, matched to
    the measured stroke weight and cap height.
    """
    w = _stroke_weight(glyphs)
    cap = cfg.cap_height
    rx = max(120, int(w * 2.2))     # hook radius
    stem_x = rx * 2 - w
    top = cap
    k = 0.5523
    xr = stem_x + w                  # right outer edge
    pts = [("move", xr, top)]
    pts.append(("line", xr, rx))                                        # stem outer down
    pts.append(("curve", xr, rx - rx * k, xr - rx + rx * k, 0, xr - rx, 0))
    pts.append(("curve", xr - rx - rx * k, 0, xr - 2 * rx, rx - rx * k, xr - 2 * rx, rx))
    pts.append(("line", xr - 2 * rx + w, rx))
    ir = rx - w
    pts.append(("curve", xr - 2 * rx + w, rx - ir * k, xr - rx - ir * k, w, xr - rx, w))
    pts.append(("curve", xr - rx + ir * k, w, xr - w, rx - ir * k, xr - w, rx))
    pts.append(("line", xr - w, top))                                  # inner stem up
    pts.append(("close",))
    return [Contour(pts)]


def lowercase_components():
    return {lo: up for lo, up in zip(string.ascii_lowercase, string.ascii_uppercase)}


def space_advance(cfg):
    return round(cfg.cap_height * getattr(cfg, "word_space", 0.42))
