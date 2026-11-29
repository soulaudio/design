import math
import numpy as np
from pipeline.geometry import contour_bbox, transform_contours, shear_contours


def _sample_points(contours, n_per_curve=6):
    pts = []
    for c in contours:
        cur = None
        for op in c.points:
            if op[0] == "move":
                cur = (op[1], op[2])
                pts.append(cur)
            elif op[0] == "line":
                cur = (op[1], op[2])
                pts.append(cur)
            elif op[0] == "curve":
                x0, y0 = cur
                for t in np.linspace(0, 1, n_per_curve):
                    mt = 1 - t
                    x = mt**3 * x0 + 3 * mt**2 * t * op[1] + 3 * mt * t**2 * op[3] + t**3 * op[5]
                    y = mt**3 * y0 + 3 * mt**2 * t * op[2] + 3 * mt * t**2 * op[4] + t**3 * op[6]
                    pts.append((x, y))
                cur = (op[5], op[6])
    return np.array(pts)


def measure_slant(contours) -> float:
    """Radians of glyph slant (positive = top leans right), measured as the shear
    dx/dy regressed over the outline points. Robust across round and diagonal
    glyphs: a symmetric upright shape gives ~0; a sheared one recovers the shear.

    Measure in FONT space (y up) so the sign matches `normalize_slant`.
    """
    pts = _sample_points(contours)
    if len(pts) < 3:
        return 0.0
    x = pts[:, 0]
    y = pts[:, 1]
    vy = y.var()
    if vy == 0:
        return 0.0
    k = ((x - x.mean()) * (y - y.mean())).mean() / vy  # dx/dy = shear = tan(slant)
    return math.atan(k)


def median_slant(slants: dict) -> float:
    vals = sorted(slants.values())
    return vals[len(vals) // 2] if vals else 0.0


def to_font_units(contours, img_h, src_cap_px, cfg):
    """Flip y (image->font), scale so src_cap_px maps to cfg.cap_height, baseline at 0."""
    scale = cfg.cap_height / src_cap_px
    flipped = transform_contours(contours, scale, -scale, 0, img_h * scale)
    _, y0, _, y1 = contour_bbox(flipped)
    return transform_contours(flipped, 1, 1, 0, -y0)


def normalize_slant(contours, current, target):
    """Shear so stroke slant goes from `current` to `target` radians about baseline y=0."""
    k = math.tan(target) - math.tan(current)
    return shear_contours(contours, k)


def apply_overshoot(contours, ch, cfg):
    """Scale round/pointed glyphs a hair taller so extremes reach cap+overshoot / -overshoot,
    making them optically match flat caps."""
    _, y0, _, y1 = contour_bbox(contours)
    h = y1 - y0 if y1 > y0 else 1
    top_over = cfg.overshoot if (ch in cfg.round_glyphs or ch in cfg.pointed_glyphs) else 0
    bot_over = cfg.overshoot if ch in cfg.round_glyphs else 0
    new_h = cfg.cap_height + top_over + bot_over
    sy = new_h / h
    out = transform_contours(contours, 1, sy, 0, 0)
    _, ny0, _, _ = contour_bbox(out)
    return transform_contours(out, 1, 1, 0, -ny0 - bot_over)


def sidebearings_for(ch, cfg):
    if ch in cfg.round_glyphs:
        cat = "round"
    elif ch in cfg.open_glyphs:
        cat = "open"
    elif ch.isalpha() or ch.isdigit():
        cat = "straight"
    else:
        cat = "default"
    lsb, rsb = cfg.sidebearings.get(cat, cfg.sidebearings["default"])
    ov = cfg.glyph_overrides.get(ch, {})
    return (ov.get("lsb", lsb), ov.get("rsb", rsb))


def body_bbox(ink_u8):
    """Bounding box of the glyph's main body — the union of its large components,
    ignoring detached texture specks. Used for BOTH equal sizing (height) and
    baseline/cap alignment (so a stray speck can't define the baseline).
    Returns (x0, y0, x1, y1) in pixels.
    """
    from pipeline.stage02_segment import label_components
    comps = label_components(ink_u8 < 128)
    if not comps:
        h, w = ink_u8.shape
        return (0, 0, w, h)
    masses = [b[4].sum() for b in comps]
    mx = max(masses)
    big = [b for b, m in zip(comps, masses) if m > 0.2 * mx]
    return (min(b[0] for b in big), min(b[1] for b in big),
            max(b[2] for b in big), max(b[3] for b in big))


def robust_cap_height(ink_u8):
    x0, y0, x1, y1 = body_bbox(ink_u8)
    return max(1, y1 - y0)


def to_font_units_body(contours, bbody, cfg, ch=""):
    """Scale + flip so the glyph's main BODY sits on the baseline (0) and reaches the
    cap line (cfg.cap_height), regardless of texture specks. Optical overshoot is
    folded in here (rounds/points extend a hair past baseline/cap). `bbody` = body
    bbox in the same pixel space as `contours`."""
    bx0, by0, bx1, by1 = bbody
    if ch in cfg.round_glyphs:                       # round: overshoot both ways
        top_over = bot_over = cfg.round_overshoot
    else:                                            # pointed: only at the pointed end
        top_over = cfg.point_overshoot if ch in cfg.point_top else 0
        bot_over = cfg.point_overshoot if ch in cfg.point_bottom else 0
    target_h = cfg.cap_height + top_over + bot_over
    scale = target_h / max(1, (by1 - by0))
    # x' = (x-bx0)*scale ; y' = (by1 - y)*scale - bot_over
    return transform_contours(contours, scale, -scale, -bx0 * scale, by1 * scale - bot_over)


def optical_sidebearings(ink_u8, scale, cfg, slant_tan=0.0):
    """Area-based optical spacing.

    Measures, per scanline, how far the ink is inset from the glyph's extreme edge
    (capped at `space_depth`), averages it, and sets sidebearing =
    space_target - mean_inset. A flat-sided glyph (H) keeps the full target; a
    receding glyph (O, A, V, L, T) tucks in by however much whitespace its own
    shape already contributes — so adjacent letters carry even *visual* gaps.

    The glyphs lean ~13 degrees, so the left/right edges are deslanted by
    `slant_tan` before measuring — otherwise a straight italic stem reads as a
    receding edge and every glyph collapses to the floor.

    `ink_u8`: the source glyph bitmap (ink=0/white=255). `scale`: px->font-unit factor.
    """
    mask = ink_u8 < 128
    if not mask.any():
        return cfg.space_target, cfg.space_target
    rows = np.where(mask.any(axis=1))[0]
    depth_px = cfg.space_depth / scale
    lefts = []
    rights = []
    for y in rows:
        xs = np.where(mask[y])[0]
        lefts.append(xs[0])
        rights.append(xs[-1])
    lefts = np.array(lefts, float)
    rights = np.array(rights, float)
    # deslant: a right-leaning stem is shifted right near the top (small y, far above
    # the baseline at rows.max()). Subtract that shift so a straight stem reads flat.
    corr = slant_tan * (rows.max() - rows)
    lefts -= corr
    rights -= corr
    minx = lefts.min()
    maxx = rights.max()
    inset_l = np.minimum(depth_px, lefts - minx).mean() * scale
    inset_r = np.minimum(depth_px, maxx - rights).mean() * scale
    lsb = cfg.space_target - inset_l
    rsb = cfg.space_target - inset_r
    clamp = lambda v: int(max(cfg.space_min, min(cfg.space_max, round(v))))
    return clamp(lsb), clamp(rsb)


def glyph_advance(contours, lsb, rsb):
    """Shift so left edge sits at lsb; advance = ink width + lsb + rsb."""
    x0, _, x1, _ = contour_bbox(contours)
    shifted = transform_contours(contours, 1, 1, lsb - x0, 0)
    width = (x1 - x0) + lsb + rsb
    return shifted, round(width)
