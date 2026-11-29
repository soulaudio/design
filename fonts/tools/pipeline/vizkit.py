"""Reusable, geometry-exact visualization kit for the font.

Everything here renders from the SAME contours the font is built from
(build/glyphs.json, in font units, 1000 upm) — so what you see is 1:1 with the
actual model, not a canvas `measureText` approximation. Output is SVG in
millimetre user units with a real mm ruler on the top and left edges, so the
glyphs display at a true physical size (cap height = `cap_mm`) and spacing can
be read off the ruler directly.

Public API (all pure, no I/O except load_glyphs):
    load_glyphs(path)                       -> dict (glyphs.json)
    layout(text, data, cfg)                 -> [Placed(...)]  pen positions + geometry
    render_svg(text, data, cfg, **opts)     -> str  (a full <svg> with rulers+guides)

The layout replicates the font exactly: advance widths from glyphs.json and
pair kerning from Config.kerning (the same values baked into GPOS), so the word
matches what a browser shapes.
"""
from dataclasses import dataclass, field
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent.parent


# ---------- data ----------

def load_glyphs(path="build/glyphs.json") -> dict:
    return json.loads((ROOT / path).read_text())


def _cp_for(data, ch):
    """glyph name for a character, via the font cmap."""
    cp = str(ord(ch))
    return data["cmap"].get(cp)


def shift_contours_x(contours, dx):
    """Translate raw glyphs.json contours (op-tuple lists) by dx in x."""
    out = []
    for c in contours:
        nc = []
        for op in c:
            t = op[0]
            if t == "move" or t == "line":
                nc.append([t, op[1] + dx, op[2]])
            elif t == "curve":
                nc.append([t, op[1] + dx, op[2], op[3] + dx, op[4], op[5] + dx, op[6]])
            else:
                nc.append(list(op))
        out.append(nc)
    return out


def apply_shift(data, shifts):
    """Return a shallow-copied data dict with each glyph's ink translated by
    shifts[name] (font units, +=right) INSIDE its advance box (advance unchanged,
    so this only rebalances left/right sidebearings). The build, the viz and the
    metrics all apply the SAME Config.sidebearing_adjust so they never disagree."""
    if not shifts:
        return data
    g2 = dict(data["glyphs"])
    for name, dx in shifts.items():
        if not dx or name not in g2:
            continue
        g = dict(g2[name])
        g["contours"] = shift_contours_x(g["contours"], dx)
        g2[name] = g
    nd = dict(data)
    nd["glyphs"] = g2
    return nd


def load_tuned(cfg, path="build/glyphs.json"):
    """load_glyphs + apply cfg.sidebearing_adjust — i.e. exactly what the font is
    built from. Use this for any view/metric that must match the shipped font."""
    return apply_shift(load_glyphs(path), getattr(cfg, "sidebearing_adjust", None))


# ---------- geometry ----------

def contour_bbox(contours):
    xs, ys = [], []
    for c in contours:
        for op in c:
            t = op[0]
            if t == "move" or t == "line":
                xs.append(op[1]); ys.append(op[2])
            elif t == "curve":
                xs += [op[1], op[3], op[5]]; ys += [op[2], op[4], op[6]]
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


@dataclass
class Placed:
    ch: str
    name: str
    pen: float          # pen origin x, font units (cumulative, incl. kerning)
    advance: float      # advance width, font units
    kern_before: float  # kerning applied before this glyph (font units)
    contours: list      # raw contours (font units)
    ink: tuple          # (x0,y0,x1,y1) ink bbox in ABSOLUTE font units (pen+local), or None


def layout(text, data, cfg):
    """Place each character of `text` with real advances + Config kerning.
    Spaces advance by cfg.word_space * cap_height (matches the built space glyph)."""
    glyphs = data["glyphs"]
    cap = data["cap_height"]
    placed = []
    pen = 0.0
    prev = None
    for ch in text:
        if ch == " ":
            pen += round(cfg.word_space * cap)
            prev = None
            continue
        name = _cp_for(data, ch)
        g = glyphs.get(name) if name else None
        if not g:
            prev = None
            continue
        kb = 0.0
        if prev is not None:
            kb = float(cfg.kerning.get(prev + ch, 0))
            pen += kb
        bb = contour_bbox(g["contours"])
        ink = (pen + bb[0], bb[1], pen + bb[2], bb[3]) if bb else None
        placed.append(Placed(ch, name, pen, g["advance"], kb, g["contours"], ink))
        pen += g["advance"]
        prev = ch
    return placed


def _flatten(contours):
    """contours -> list of point polygons (cubics sampled to line segments)."""
    polys = []
    for c in contours:
        pts = []
        for op in c:
            t = op[0]
            if t == "move":
                pts = [(op[1], op[2])]
            elif t == "line":
                pts.append((op[1], op[2]))
            elif t == "curve" and pts:
                x0, y0 = pts[-1]
                x1, y1, x2, y2, x3, y3 = op[1:]
                for k in range(1, 9):
                    tt = k / 9
                    mt = 1 - tt
                    pts.append((
                        mt**3*x0 + 3*mt*mt*tt*x1 + 3*mt*tt*tt*x2 + tt**3*x3,
                        mt**3*y0 + 3*mt*mt*tt*y1 + 3*mt*tt*tt*y2 + tt**3*y3))
        if len(pts) >= 3:
            polys.append(pts)
    return polys


def pair_fit(placed, cap, over, S=0.5):
    """Rasterize the exact outlines and return, for each ADJACENT glyph pair,
    the real nearest-ink gap (font units) and whitespace area — the metric that
    actually predicts how the word reads (grouping). Vectorized with numpy."""
    import numpy as np
    from PIL import Image, ImageDraw
    if len(placed) < 2:
        return []
    word_u = placed[-1].pen + placed[-1].advance
    W = int(word_u * S) + 4
    H = int((cap + 2 * over) * S) + 4
    baseY = int((cap + over) * S) + 2
    # per-glyph: first/last inked column per row (−1 where the row is empty)
    firsts, lasts = [], []
    xs = np.arange(W)
    for p in placed:
        im = Image.new("1", (W, H), 0)
        d = ImageDraw.Draw(im)
        for poly in _flatten(p.contours):
            d.polygon([(2 + (p.pen + x) * S, baseY - y * S) for (x, y) in poly], fill=1)
        m = np.asarray(im, dtype=bool)                     # (H, W)
        any_row = m.any(axis=1)
        first = np.where(any_row, m.argmax(axis=1), -1)
        last = np.where(any_row, W - 1 - m[:, ::-1].argmax(axis=1), -1)
        firsts.append(first); lasts.append(last)
    out = []
    for i in range(len(placed) - 1):
        la, fb = lasts[i], firsts[i + 1]
        both = (la >= 0) & (fb >= 0)
        gaps = (fb - la)[both]
        pos = gaps[gaps > 0]
        out.append({
            "pair": placed[i].ch + placed[i + 1].ch,
            "area": float(pos.sum()) / (S * S) if pos.size else 0.0,
            "mingap": float(pos.min()) / S if pos.size else 0.0,
        })
    return out


def raster_word(text, data, cfg, cap_px=180, pad=40):
    """Rasterize the exact outlines of `text` to a grayscale PIL image (black ink
    on white) — the basis for the squint (blur) and upside-down validations."""
    from PIL import Image, ImageDraw
    cap = data["cap_height"]
    over = max(cfg.point_overshoot, cfg.round_overshoot)
    S = cap_px / cap
    placed = layout(text, data, cfg)
    word_u = (placed[-1].pen + placed[-1].advance) if placed else cap
    W = int(word_u * S) + 2 * pad
    H = int((cap + 2 * over) * S) + 2 * pad
    baseY = H - pad - int(over * S)
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    for p in placed:
        for poly in _flatten(p.contours):
            d.polygon([(pad + (p.pen + x) * S, baseY - y * S) for (x, y) in poly], fill=0)
    return im


def _png_uri(im):
    import io, base64
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def squint_uri(text, data, cfg, cap_px=120, blur=None):
    """Squint/blur test: well-spaced text blurs to an EVEN grey band; tight pairs
    darken, loose pairs leave light gaps. Returns a PNG data URI."""
    from PIL import ImageFilter
    im = raster_word(text, data, cfg, cap_px=cap_px)
    r = blur if blur is not None else cap_px * 0.11
    return _png_uri(im.filter(ImageFilter.GaussianBlur(r)))


def flip_uri(text, data, cfg, cap_px=120):
    """Upside-down test: rotating 180° stops the brain reading and exposes uneven
    gaps as shape. Returns a PNG data URI."""
    im = raster_word(text, data, cfg, cap_px=cap_px)
    return _png_uri(im.rotate(180))


def _path_d(contours, to_x, to_y):
    """contours (font units) -> SVG path 'd', mapping each point through (to_x,to_y)."""
    out = []
    for c in contours:
        for op in c:
            t = op[0]
            if t == "move":
                out.append(f"M{to_x(op[1]):.3f} {to_y(op[2]):.3f}")
            elif t == "line":
                out.append(f"L{to_x(op[1]):.3f} {to_y(op[2]):.3f}")
            elif t == "curve":
                out.append(
                    f"C{to_x(op[1]):.3f} {to_y(op[2]):.3f} "
                    f"{to_x(op[3]):.3f} {to_y(op[4]):.3f} "
                    f"{to_x(op[5]):.3f} {to_y(op[6]):.3f}")
            elif t == "close":
                out.append("Z")
    return " ".join(out)


# ---------- theme ----------

@dataclass
class Style:
    bg: str = "#ffffff"
    ink: str = "#141414"
    baseline: str = "#d23b3b"
    capline: str = "#2f6bd2"
    overshoot: str = "#e0a93b"
    advance: str = "#9aa0ab"      # pen-origin / advance boundaries
    inkbox: str = "#18a558"       # per-glyph ink bbox
    channel: str = "#b9d7ff"      # inter-glyph whitespace shading
    ruler: str = "#6a6f78"
    rulerminor: str = "#c7ccd4"
    label: str = "#6a6f78"
    font: str = "'JetBrains Mono', ui-monospace, monospace"


# ---------- render ----------

def render_svg(text, data, cfg, *, cap_mm=18.0, style=None,
               show_advance=True, show_inkbox=True, show_channels=True,
               show_gaps=True, title=None):
    """Render `text` to a full SVG string with mm rulers (top+left), metric
    guides, exact glyph outlines, and optional spacing overlays."""
    st = style or Style()
    cap = data["cap_height"]
    over = max(cfg.point_overshoot, cfg.round_overshoot)
    s = cap_mm / cap                       # mm per font unit

    placed = layout(text, data, cfg)
    word_units = (placed[-1].pen + placed[-1].advance) if placed else 0

    # margins for the rulers
    mL, mT = 15.0, 13.0
    mR, mB = 6.0, 8.0
    pad = 4.0                               # headroom above overshoot-top
    over_mm = over * s
    cap_mm_h = cap * s

    # vertical placement: y=0(top) .. baseline .. below
    top_y = mT + pad                        # overshoot-top sits here
    baseline_y = top_y + over_mm + cap_mm_h # baseline
    below_mm = over_mm + 2                   # room under baseline

    W = mL + word_units * s + mR
    H = baseline_y + below_mm + mB

    # unit -> mm mappers (absolute font-unit x already includes pen)
    def X(ux): return mL + ux * s
    def Y(uy): return baseline_y - uy * s   # y up in font space

    e = []
    e.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.2f}mm" '
             f'height="{H:.2f}mm" viewBox="0 0 {W:.2f} {H:.2f}" '
             f'font-family="{st.font}">')
    e.append(f'<rect width="{W:.2f}" height="{H:.2f}" fill="{st.bg}"/>')

    # ---- metric guide lines (full content width) ----
    x0, x1 = mL, mL + word_units * s
    def hline(uy, color, w, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        e.append(f'<line x1="{x0:.2f}" y1="{Y(uy):.3f}" x2="{x1:.2f}" y2="{Y(uy):.3f}" '
                 f'stroke="{color}" stroke-width="{w}"{d}/>')
    hline(cap + over, st.overshoot, 0.2, "1.2 1.2")
    hline(-over, st.overshoot, 0.2, "1.2 1.2")
    hline(cap, st.capline, 0.3)
    hline(0, st.baseline, 0.3)

    # ---- inter-glyph whitespace channels (ink-right of a .. ink-left of b) ----
    if show_channels:
        for a, b in zip(placed, placed[1:]):
            if a.ink and b.ink and b.ink[0] > a.ink[2]:
                cx0, cx1 = X(a.ink[2]), X(b.ink[0])
                e.append(f'<rect x="{cx0:.2f}" y="{Y(cap):.2f}" width="{(cx1-cx0):.2f}" '
                         f'height="{(cap*s):.2f}" fill="{st.channel}" opacity="0.35"/>')

    # ---- per-glyph advance boundaries + ink boxes ----
    for i, p in enumerate(placed):
        if show_advance:
            e.append(f'<line x1="{X(p.pen):.2f}" y1="{top_y:.2f}" x2="{X(p.pen):.2f}" '
                     f'y2="{(baseline_y+below_mm):.2f}" stroke="{st.advance}" '
                     f'stroke-width="0.12" stroke-dasharray="0.8 0.8"/>')
        if show_inkbox and p.ink:
            ix0, iy0, ix1, iy1 = p.ink
            e.append(f'<rect x="{X(ix0):.2f}" y="{Y(iy1):.3f}" width="{((ix1-ix0)*s):.2f}" '
                     f'height="{((iy1-iy0)*s):.2f}" fill="none" stroke="{st.inkbox}" '
                     f'stroke-width="0.12"/>')
    # closing advance boundary
    if placed and show_advance:
        endx = placed[-1].pen + placed[-1].advance
        e.append(f'<line x1="{X(endx):.2f}" y1="{top_y:.2f}" x2="{X(endx):.2f}" '
                 f'y2="{(baseline_y+below_mm):.2f}" stroke="{st.advance}" '
                 f'stroke-width="0.12" stroke-dasharray="0.8 0.8"/>')

    # ---- the glyph outlines (exact) ----
    # contours are in LOCAL glyph units; offset each by its pen origin.
    for p in placed:
        d = _path_d(p.contours, (lambda ux, pen=p.pen: X(pen + ux)), Y)
        e.append(f'<path d="{d}" fill="{st.ink}"/>')

    # ---- nearest-ink-gap labels (mm) — the metric that predicts how the word
    # reads. Even reading wants even gaps; red/amber flag the outliers. ----
    if show_gaps and len(placed) > 1:
        fits = pair_fit(placed, cap, over)
        gaps = [f["mingap"] for f in fits]
        mean_g = sum(gaps) / len(gaps) if gaps else 0
        gy = baseline_y + below_mm - 1.0
        for (a, b), f in zip(zip(placed, placed[1:]), fits):
            gap_mm = f["mingap"] * s
            dev = (f["mingap"] / mean_g) if mean_g else 1
            col = st.label
            if dev > 1.35 or dev < 0.65:
                col = "#d23b3b"
            elif dev > 1.18 or dev < 0.82:
                col = "#e0922b"
            mx = (X(a.pen + a.advance) + X(b.pen)) / 2
            if a.ink and b.ink:
                mx = (X(a.ink[2]) + X(b.ink[0])) / 2
            e.append(f'<text x="{mx:.2f}" y="{gy:.2f}" font-size="2.3" '
                     f'fill="{col}" text-anchor="middle" font-weight="bold">'
                     f'{gap_mm:.1f}</text>')
        e.append(f'<text x="{mL:.2f}" y="{gy:.2f}" font-size="2.0" '
                 f'fill="{st.label}" text-anchor="end" dx="-1">gap mm:</text>')

    # ---- TOP ruler (mm, 0 at first pen origin) ----
    ruler_y = mT
    e.append(f'<line x1="{mL:.2f}" y1="{ruler_y:.2f}" x2="{x1:.2f}" y2="{ruler_y:.2f}" '
             f'stroke="{st.ruler}" stroke-width="0.25"/>')
    span_mm = word_units * s
    mm = 0
    while mm <= span_mm + 0.001:
        xx = mL + mm   # x user-units are mm; 0mm sits at the first pen origin
        major = (mm % 5 == 0)
        tick = 2.4 if major else 1.2
        e.append(f'<line x1="{xx:.2f}" y1="{(ruler_y-tick):.2f}" x2="{xx:.2f}" '
                 f'y2="{ruler_y:.2f}" stroke="{st.ruler if major else st.rulerminor}" '
                 f'stroke-width="0.15"/>')
        if major:
            e.append(f'<text x="{xx:.2f}" y="{(ruler_y-3.0):.2f}" font-size="2.2" '
                     f'fill="{st.label}" text-anchor="middle">{mm}</text>')
        mm += 1
    # unit label
    e.append(f'<text x="{(mL-1):.2f}" y="{(ruler_y-3.0):.2f}" font-size="2.2" '
             f'fill="{st.label}" text-anchor="end">mm</text>')

    # ---- LEFT ruler (mm, 0 at baseline, up = +) ----
    ruler_x = mL - 2.5
    y_top = Y(cap + over); y_bot = Y(-over)
    e.append(f'<line x1="{ruler_x:.2f}" y1="{y_top:.2f}" x2="{ruler_x:.2f}" '
             f'y2="{y_bot:.2f}" stroke="{st.ruler}" stroke-width="0.25"/>')
    # ticks every 1mm from floor(-over_mm) to ceil(cap+over mm)
    import math
    lo = math.floor((-over) * s)
    hi = math.ceil((cap + over) * s)
    v = lo
    while v <= hi:
        yy = baseline_y - v  # v is in mm; baseline at baseline_y; up positive
        if y_top - 0.01 <= yy <= y_bot + 0.01:
            major = (v % 5 == 0)
            tick = 2.4 if major else 1.2
            e.append(f'<line x1="{(ruler_x-tick):.2f}" y1="{yy:.2f}" x2="{ruler_x:.2f}" '
                     f'y2="{yy:.2f}" stroke="{st.ruler if major else st.rulerminor}" '
                     f'stroke-width="0.15"/>')
            if major:
                e.append(f'<text x="{(ruler_x-3.0):.2f}" y="{(yy+0.8):.2f}" font-size="2.2" '
                         f'fill="{st.label}" text-anchor="end">{v}</text>')
        v += 1

    # ---- metric legend on the right of each guide ----
    for uy, txt, col in [(cap+over, "over", st.overshoot), (cap, "cap", st.capline),
                         (0, "base", st.baseline)]:
        e.append(f'<text x="{(x1+1):.2f}" y="{(Y(uy)+0.8):.2f}" font-size="2.0" '
                 f'fill="{col}">{txt}</text>')

    if title:
        e.append(f'<text x="{mL:.2f}" y="{(H-1.5):.2f}" font-size="2.4" '
                 f'fill="{st.label}">{title}</text>')

    e.append("</svg>")
    return "\n".join(e)
