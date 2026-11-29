from dataclasses import dataclass
import numpy as np
import potrace


@dataclass
class Contour:
    # list of op tuples:
    #   ("move", x, y)
    #   ("line", x, y)
    #   ("curve", x1, y1, x2, y2, x, y)
    #   ("close",)
    points: list


def _dilate(m):
    out = m.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            out |= np.roll(np.roll(m, dy, 0), dx, 1)
    return out


def _erode(m):
    return ~_dilate(~m)


def distress(ink_u8: np.ndarray, amount: float, seed: int) -> np.ndarray:
    """Amplify grit on a near-bilevel glyph: ragged edges + interior pinholes.

    The scans are nearly solid black, so authentic texture is limited. This adds
    controlled, seeded noise before tracing: toggle pixels in a band around the
    boundary (ragged edge) and punch sparse white specks in the interior
    (dry-marker pinholes). Seeded per glyph so each letter differs but every build
    is identical. `ink_u8`: ink=0/white=255. Returns same convention.
    """
    if amount <= 0:
        return ink_u8
    rng = np.random.default_rng(seed)
    m = ink_u8 < 128  # True = ink
    inner = _erode(_erode(m))
    outer = _dilate(_dilate(m))
    edge = outer & ~inner
    nm = m.copy()
    flip = edge & (rng.random(m.shape) < 0.30 * amount)
    nm[flip] = ~nm[flip]                       # ragged edge
    holes = _erode(inner) & (rng.random(m.shape) < 0.018 * amount)
    holes = _dilate(holes)
    nm[holes] = False                          # interior pinholes
    return np.where(nm, 0, 255).astype(np.uint8)


def trace_bitmap(ink_u8: np.ndarray, turdsize: int = 1, alphamax: float = 0.0) -> list:
    """Trace a bitmap into contours.

    ink_u8: uint8 image with ink=0, white=255 (REQUIRED convention). potrace does
    `data > 127.5` then inverts internally, so any other format traces garbage.

    Grit knobs (both dialled low for a raw, authentic dry-marker look):
      - `turdsize` small keeps tiny interior speck/pinhole contours (the texture).
      - `alphamax` low keeps sharp jagged corners instead of smoothing to curves.
      - `opticurve=False` keeps the ragged edge in the main contour (no curve opt).
    Background noise is already gone (stage02 masks each glyph to its component),
    so low turdsize mostly re-adds genuine texture, not dirt.
    """
    assert ink_u8.dtype == np.uint8, "pass uint8 ink=0/white=255"
    path = potrace.Bitmap(ink_u8).trace(
        turdsize=turdsize, alphamax=alphamax, opticurve=False, opttolerance=0.2)
    contours = []
    for curve in path.curves:
        sp = curve.start_point
        pts = [("move", sp.x, sp.y)]
        for seg in curve.segments:
            if seg.is_corner:
                c = seg.c
                e = seg.end_point
                pts.append(("line", c.x, c.y))
                pts.append(("line", e.x, e.y))
            else:
                c1, c2, e = seg.c1, seg.c2, seg.end_point
                pts.append(("curve", c1.x, c1.y, c2.x, c2.y, e.x, e.y))
        pts.append(("close",))
        contours.append(Contour(pts))
    return contours


def _xy(op):
    if op[0] in ("move", "line"):
        return [(op[1], op[2])]
    if op[0] == "curve":
        return [(op[1], op[2]), (op[3], op[4]), (op[5], op[6])]
    return []


def contour_bbox(contours: list):
    xs = []
    ys = []
    for c in contours:
        for op in c.points:
            for (x, y) in _xy(op):
                xs.append(x)
                ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys))


def transform_contours(contours, sx, sy, tx, ty):
    """Affine: x' = x*sx + tx, y' = y*sy + ty (sy negative flips y)."""
    out = []
    for c in contours:
        pts = []
        for op in c.points:
            if op[0] == "close":
                pts.append(op)
                continue
            if op[0] == "curve":
                _, x1, y1, x2, y2, x, y = op
                pts.append(("curve", x1 * sx + tx, y1 * sy + ty,
                            x2 * sx + tx, y2 * sy + ty, x * sx + tx, y * sy + ty))
            else:
                tag, x, y = op
                pts.append((tag, x * sx + tx, y * sy + ty))
        out.append(Contour(pts))
    return out


def shear_contours(contours, k):
    """Horizontal shear x' = x + k*y (used for slant normalization)."""
    out = []
    for c in contours:
        pts = []
        for op in c.points:
            if op[0] == "close":
                pts.append(op)
                continue
            if op[0] == "curve":
                _, x1, y1, x2, y2, x, y = op
                pts.append(("curve", x1 + k * y1, y1, x2 + k * y2, y2, x + k * y, y))
            else:
                tag, x, y = op
                pts.append((tag, x + k * y, y))
        out.append(Contour(pts))
    return out


def rotate_contours(contours, deg, cx=0.0, cy=0.0):
    """Rotate contours by `deg` (counter-clockwise in font space) about (cx, cy)."""
    import math
    r = math.radians(deg)
    cs_, sn = math.cos(r), math.sin(r)

    def rot(x, y):
        x -= cx
        y -= cy
        return (x * cs_ - y * sn + cx, x * sn + y * cs_ + cy)
    out = []
    for c in contours:
        pts = []
        for op in c.points:
            if op[0] == "close":
                pts.append(op)
            elif op[0] == "curve":
                x1, y1 = rot(op[1], op[2]); x2, y2 = rot(op[3], op[4]); x, y = rot(op[5], op[6])
                pts.append(("curve", x1, y1, x2, y2, x, y))
            else:
                x, y = rot(op[1], op[2])
                pts.append((op[0], x, y))
        out.append(Contour(pts))
    return out


def draw_to_pen(contours, pen):
    """Replay contours into a fontTools pen (coords already in font space)."""
    for c in contours:
        for op in c.points:
            if op[0] == "move":
                pen.moveTo((op[1], op[2]))
            elif op[0] == "line":
                pen.lineTo((op[1], op[2]))
            elif op[0] == "curve":
                pen.curveTo((op[1], op[2]), (op[3], op[4]), (op[5], op[6]))
            elif op[0] == "close":
                pen.closePath()
