"""Extract glyph outlines directly from the Inkscape vector references.

The SVGs (`abeceda.svg`, `j nula pomlcky gulicky.svg`) are vector tracings of the
same hand-lettering, with the dry-brush texture baked into the paths as hundreds
of tiny subpaths. Using them as the source beats re-tracing rasters: the texture
is native, there is no threshold step, and the letter bodies are clean enough to
size equally.

Pipeline: parse paths -> subpaths; rasterize + segment into letter regions
(connected components, dilated to pull each letter's texture together); assign
every subpath to a letter by centroid; emit per-glyph vector contours (+ a
rasterized bitmap for the spacing/slant measurements downstream).
"""
import re
import io
import os
from pathlib import Path
import numpy as np
from PIL import Image
import resvg_py
from fontTools.svgLib.path import parse_path
from fontTools.pens.recordingPen import RecordingPen
from pipeline.geometry import (Contour, transform_contours, contour_bbox,
                               rotate_contours)
from pipeline.stage02_segment import label_components, filter_noise, group_rows, assign_row

# design sources live beside the tools, in the font family's sources/ dir:
#   fonts/soul-audio-hand-drawn/sources/{abeceda.svg, j-nula-pomlcky-gulicky.svg}
# Override with SOUL_FONT_SRC if you keep them elsewhere.
DL = os.environ.get(
    "SOUL_FONT_SRC",
    str(Path(__file__).resolve().parents[2] / "soul-audio-hand-drawn" / "sources"))
RENDER_SCALE = 10  # px per SVG user unit (viewBox is 210x297)
RASTER_PAD = 40    # leading pad (px) baked into contours AND bitmap so they share an origin


def _paths(svg_text):
    return re.findall(r'\bd="([^"]+)"', svg_text)


def _subpaths(d):
    pen = RecordingPen()
    parse_path(d, pen)
    subs = []
    cur = []
    for cmd, args in pen.value:
        if cmd == "moveTo" and cur:
            subs.append(cur)
            cur = []
        cur.append((cmd, args))
    if cur:
        subs.append(cur)
    return subs


def _sub_to_contour(sub):
    pts = []
    for cmd, args in sub:
        if cmd == "moveTo":
            pts.append(("move", args[0][0], args[0][1]))
        elif cmd == "lineTo":
            pts.append(("line", args[0][0], args[0][1]))
        elif cmd == "curveTo":
            c1, c2, e = args
            pts.append(("curve", c1[0], c1[1], c2[0], c2[1], e[0], e[1]))
        elif cmd == "qCurveTo":
            # convert quadratic(s) to cubic; args = (*offcurves, oncurve)
            # handle the common single-quad case robustly
            on = args[-1]
            prev = pts[-1]
            px, py = (prev[5], prev[6]) if prev[0] == "curve" else (prev[1], prev[2])
            for i in range(len(args) - 1):
                qx, qy = args[i]
                ex, ey = args[i + 1] if i + 1 < len(args) - 1 else on
                c1 = (px + 2 / 3 * (qx - px), py + 2 / 3 * (qy - py))
                c2 = (ex + 2 / 3 * (qx - ex), ey + 2 / 3 * (qy - ey))
                pts.append(("curve", c1[0], c1[1], c2[0], c2[1], ex, ey))
                px, py = ex, ey
        elif cmd == "closePath":
            pts.append(("close",))
    return Contour(pts)


def _contour_pts(sub):
    xs = []
    ys = []
    for cmd, args in sub:
        for p in args:
            if isinstance(p, tuple):
                xs.append(p[0])
                ys.append(p[1])
    return xs, ys


def _sub_bbox(sub):
    xs, ys = _contour_pts(sub)
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def _render_mask(svg_text):
    svg = svg_text.replace('width="210mm"', f'width="{210*RENDER_SCALE}"')
    svg = svg.replace('height="297mm"', f'height="{297*RENDER_SCALE}"')
    png = resvg_py.svg_to_bytes(svg_string=svg)
    im = Image.open(io.BytesIO(bytes(png))).convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    bg.alpha_composite(im)
    return np.array(bg.convert("L"))


def _dilate_n(mask, n):
    m = mask.copy()
    for _ in range(n):
        d = m.copy()
        d[1:, :] |= m[:-1, :]
        d[:-1, :] |= m[1:, :]
        d[:, 1:] |= m[:, :-1]
        d[:, :-1] |= m[:, 1:]
        m = d
    return m


def segment_cells(svg_text, rows, dilate=8):
    """Return (gray, cells) where cells = list of (char, occurrence_idx, px_bbox)."""
    gray = _render_mask(svg_text)
    ink = gray < 128
    merged = _dilate_n(ink, dilate)
    boxes = filter_noise(label_components(merged))
    grouped = group_rows(boxes, len(rows))
    cells = []
    seen = {}
    for row_boxes, seq in zip(grouped, rows):
        mapping = assign_row(row_boxes, seq)
        for ch, b in mapping.items():
            occ = seen.get(ch, 0)
            seen[ch] = occ + 1
            cells.append((ch, occ, (b[0], b[1], b[2], b[3])))
    return gray, cells


def _assign_subpaths(svg_text, cells, margin=12):
    """Assign every subpath to a letter cell by centroid. Because the glyphs are
    slanted their cell bboxes overlap, so among the cells that contain the centroid
    we pick the one whose CENTER is nearest (not just the first match) — otherwise a
    thin glyph like I loses its stroke to an overlapping neighbour. Returns
    {(char,occ): [subpath]}."""
    centers = [((x0 + x1) / 2, (y0 + y1) / 2) for _, _, (x0, y0, x1, y1) in cells]
    groups = {}
    for d in _paths(svg_text):
        for sub in _subpaths(d):
            bb = _sub_bbox(sub)
            if not bb:
                continue
            cx = (bb[0] + bb[2]) / 2 * RENDER_SCALE
            cy = (bb[1] + bb[3]) / 2 * RENDER_SCALE
            cand = [i for i, (ch, occ, (x0, y0, x1, y1)) in enumerate(cells)
                    if x0 - margin <= cx <= x1 + margin and y0 - margin <= cy <= y1 + margin]
            if not cand:
                continue
            i = min(cand, key=lambda i: (cx - centers[i][0])**2 + (cy - centers[i][1])**2)
            ch, occ, _ = cells[i]
            groups.setdefault((ch, occ), []).append(sub)
    return groups


def extract_glyphs(svg_text, rows, prefer_occ=None):
    """Return (traced, bitmaps): per-char list[Contour] (SVG units, local origin) and
    a cropped grayscale bitmap (ink=0/white=255) for downstream measurements.

    prefer_occ: {char: occurrence_idx} to disambiguate duplicates; default first (0).
    """
    prefer_occ = prefer_occ or {}
    gray, cells = segment_cells(svg_text, rows)
    groups = _assign_subpaths(svg_text, cells)
    traced = {}
    bitmaps = {}
    for ch in {c for c, _, _ in cells}:
        occ = prefer_occ.get(ch, 0)
        subs = groups.get((ch, occ))
        if not subs:
            continue
        contours, bm = _subs_to_glyph(subs)
        if contours:
            traced[ch] = contours
            bitmaps[ch] = bm
    return traced, bitmaps


def _subs_to_glyph(subs):
    """Convert a glyph's assigned subpaths to local pixel-unit contours + a measurement
    bitmap. Texture is preserved as drawn (ragged edges + interior pinholes), with ONE
    alignment guard: drop subpaths that float ENTIRELY outside the main body's vertical
    band (stray scan spatter above/below the letter). Those don't touch any stroke, so
    this keeps all on-glyph texture while stopping flecks from throwing off baseline/cap
    alignment (e.g. the stray dot that dragged S's bottom to -29)."""
    subs = [s for s in subs if _sub_bbox(s)]
    if not subs:
        return [], None
    bbs = [_sub_bbox(s) for s in subs]
    areas = [(b[2] - b[0]) * (b[3] - b[1]) for b in bbs]
    mx = max(areas)
    body = [b for b, a in zip(bbs, areas) if a > 0.15 * mx]      # main stroke(s)
    byt = min(b[1] for b in body)
    byb = max(b[3] for b in body)
    # keep every body subpath and anything that vertically overlaps the body band;
    # drop only small flecks sitting ENTIRELY above/below the letter (scan spatter).
    kept = []
    for s, b, a in zip(subs, bbs, areas):
        outside = (b[3] <= byt) or (b[1] >= byb)   # no vertical overlap with body
        if a > 0.15 * mx or not outside:
            kept.append(s)
    subs = kept
    xs = []
    ys = []
    for s in subs:
        sx, sy = _contour_pts(s)
        xs += sx
        ys += sy
    ox, oy = min(xs), min(ys)
    S = RENDER_SCALE   # pixel units so contours align with the rasterized bitmaps
    P = RASTER_PAD     # leading pad baked into BOTH contours and bitmap -> same origin

    def tx(x):
        return (x - ox) * S + P

    def ty(y):
        return (y - oy) * S + P
    contours = []
    for s in subs:
        c = _sub_to_contour(s)
        pts = []
        for op in c.points:
            if op[0] == "close":
                pts.append(op)
            elif op[0] == "curve":
                pts.append(("curve", tx(op[1]), ty(op[2]), tx(op[3]), ty(op[4]),
                            tx(op[5]), ty(op[6])))
            else:
                pts.append((op[0], tx(op[1]), ty(op[2])))
        contours.append(Contour(pts))
    return contours, _rasterize_contours(contours)


def extract_second(cfg=None):
    """Extract J, the real 0, and a first punctuation set from the second SVG
    (`j nula pomlcky gulicky.svg`). Marks are scattered, so classify by shape/position.
    J/0 are emboldened (cfg.embolden) to match the abeceda letters' stroke weight."""
    from pipeline.config import Config
    from pipeline.geometry import trace_bitmap
    cfg = cfg or Config()
    svg = open(f"{DL}/j-nula-pomlcky-gulicky.svg", encoding="utf-8").read()
    gray = _render_mask(svg)
    ink = gray < 128
    comps = [b for b in label_components(_dilate_n(ink, 12)) if b[4].sum() > 150]
    comps = [b for b in comps if (b[2]-b[0]) / max(1, b[3]-b[1]) < 8]  # drop divider line
    tall = [b for b in comps if (b[3]-b[1]) > 300]
    picks = {}
    if tall:
        picks["J"] = min(tall, key=lambda b: b[1])   # upper big shape
        picks["0"] = max(tall, key=lambda b: b[1])   # lower big shape (the oval zero)
    dashes = [b for b in comps if (b[2]-b[0]) / max(1, b[3]-b[1]) > 1.8 and b[4].sum() > 6000]
    if dashes:
        picks["hyphen"] = min(dashes, key=lambda b: b[2]-b[0])   # shortest dash
    circ = [b for b in comps if 0.75 < (b[2]-b[0])/max(1, b[3]-b[1]) < 1.3 and 2000 < b[4].sum() < 7000]
    if circ:
        fill = lambda b: b[4].sum() / max(1, (b[2]-b[0])*(b[3]-b[1]))
        picks["period"] = max(circ, key=fill)   # most solid ball
    strokes = [b for b in comps if (b[3]-b[1]) > (b[2]-b[0]) and 8000 < b[4].sum() < 16000]
    lower = [b for b in strokes if (b[1]+b[3])/2 > gray.shape[0]*0.6]
    if lower:
        picks["comma"] = min(lower, key=lambda b: b[0])   # a lower diagonal stroke
    cells = [(name, 0, (b[0], b[1], b[2], b[3])) for name, b in picks.items()]
    groups = _assign_subpaths(svg, cells)
    traced = {}
    bitmaps = {}
    for name in picks:
        subs = groups.get((name, 0))
        if not subs:
            continue
        contours, bm = _subs_to_glyph(subs)
        if not contours:
            continue
        if name == "period":
            # the SVG balls are hand-drawn OPEN circles — fill solid for a real dot
            from scipy.ndimage import binary_fill_holes
            mask = binary_fill_holes(bm < 128)
            bm = np.where(mask, 0, 255).astype(np.uint8)
            contours = trace_bitmap(bm, turdsize=cfg.turdsize, alphamax=cfg.alphamax)
        else:
            n = cfg.embolden.get(name, 0)
            if n:
                mask = _dilate_n(bm < 128, n)             # grow the ink -> thicker stroke
                bm = np.where(mask, 0, 255).astype(np.uint8)
                contours = trace_bitmap(bm, turdsize=cfg.turdsize, alphamax=cfg.alphamax)
        traced[name] = contours
        bitmaps[name] = bm
    return traced, bitmaps


def _rasterize_contours(contours):
    """Render these contours (pixel units, already carrying a RASTER_PAD leading pad)
    to a clean ink=0/white=255 bitmap whose pixel coords MATCH the contour coords —
    so body_bbox measured on the bitmap aligns with the contours. No neighbour bleed."""
    xs = []
    ys = []
    for c in contours:
        for op in c.points:
            if op[0] in ("move", "line"):
                xs.append(op[1]); ys.append(op[2])
            elif op[0] == "curve":
                xs += [op[1], op[3], op[5]]; ys += [op[2], op[4], op[6]]
    w = max(xs) if xs else 1
    h = max(ys) if ys else 1
    d = []
    for c in contours:
        for op in c.points:
            if op[0] == "move":
                d.append(f"M{op[1]:.2f} {op[2]:.2f}")
            elif op[0] == "line":
                d.append(f"L{op[1]:.2f} {op[2]:.2f}")
            elif op[0] == "curve":
                d.append(f"C{op[1]:.2f} {op[2]:.2f} {op[3]:.2f} {op[4]:.2f} {op[5]:.2f} {op[6]:.2f}")
            elif op[0] == "close":
                d.append("Z")
    W = int(w + RASTER_PAD)   # leading pad already in coords; add trailing margin
    H = int(h + RASTER_PAD)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
           f'viewBox="0 0 {w+RASTER_PAD} {h+RASTER_PAD}">'
           f'<path d="{" ".join(d)}" fill="black" fill-rule="evenodd"/></svg>')
    png = resvg_py.svg_to_bytes(svg_string=svg)
    im = Image.open(io.BytesIO(bytes(png))).convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    bg.alpha_composite(im)
    return np.where(np.array(bg.convert("L")) < 128, 0, 255).astype(np.uint8)


def _contact_sheet(bitmaps, path):
    from PIL import ImageDraw
    items = sorted(bitmaps.items())
    cell = 150
    cols = 9
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("L", (cols*cell, rows*cell), 255)
    d = ImageDraw.Draw(sheet)
    for i, (ch, bm) in enumerate(items):
        im = Image.fromarray(bm)
        im.thumbnail((cell-20, cell-30))
        cx, cy = (i % cols)*cell, (i//cols)*cell
        sheet.paste(im, (cx+10, cy+6))
        d.text((cx+6, cy+cell-18), ch, fill=0)
    sheet.save(path)


ABECEDA_ROWS = ["123456789", "YZIFCQWG", "HLT", "EKMNP", "RSUVX", "ABODEKM"]

# codepoints for the punctuation we wire from the second SVG
PUNCT_CP = {"hyphen": 0x2D, "period": 0x2E, "comma": 0x2C, "colon": 0x3A}


def build_punctuation(cfg):
    """Build real punctuation glyphs from the second SVG's dashes (pomlcky) and dots
    (gulicky). Unlike letters, punctuation must NOT be cap-scaled: we scale it by the
    SAME document scale as the real J (so its size relative to the letters matches how
    it was drawn), then place it vertically by convention. Returns {name:{contours,advance}}."""
    from pipeline.metrics import body_bbox
    t2, b2 = extract_second(cfg)
    if "J" not in b2:
        return {}
    jb = body_bbox(b2["J"])
    k = cfg.cap_height / max(1, jb[3] - jb[1])     # px -> font units (letters' scale)
    cap = cfg.cap_height
    # mode, fraction-of-cap target: where the mark sits vertically
    # ALL-CAPS case positions: hyphen/dash raised to mid-CAP (a low hyphen "looks lazy"
    # in all-caps); period stays on the baseline; comma descends from the baseline.
    plans = {
        "hyphen": ("center", 0.44),   # mid-cap bar
        "period": ("bottom", 0.0),    # small dot on the baseline
        "comma": ("top", 0.05),       # head just above baseline, tail descends well below
    }
    out = {}
    for name, (mode, frac) in plans.items():
        if name not in t2:
            continue
        sc = transform_contours(t2[name], k, -k, 0, 0)   # scale + flip y (down->up)
        if name == "comma":
            # the source comma is a steep diagonal oval that reads like '/'; rotate it
            # toward upright so it reads as a comma (slight forward lean for the italic)
            from pipeline.geometry import rotate_contours
            bb = contour_bbox(sc)
            sc = rotate_contours(sc, getattr(cfg, "comma_rotate", 25),
                                 (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
        x0, y0, x1, y1 = contour_bbox(sc)
        target = cap * frac
        dy = (target - y0) if mode == "bottom" else (target - y1) if mode == "top" else (target - (y0 + y1) / 2)
        side = 60 if name == "period" else (58 if name == "comma" else 74)
        g = transform_contours(sc, 1, 1, side - x0, dy)
        gx0, _, gx1, _ = contour_bbox(g)
        out[name] = {"contours": g, "advance": round((gx1 - gx0) + 2 * side), "src": "svg2"}
    # colon: two period dots lifted into the cap band (all-caps), centred ~mid-cap
    if "period" in out:
        pdot = out["period"]["contours"]
        low = transform_contours(pdot, 1, 1, 0, cap * 0.14)
        high = transform_contours(pdot, 1, 1, 0, cap * 0.54)
        out["colon"] = {"contours": low + high, "advance": out["period"]["advance"], "src": "svg2"}
    return out


# punctuation glyph name -> filename stem (avoid illegal filename chars)
PUNCT_FILE = {"hyphen": "hyphen", "period": "period", "comma": "comma"}


def _rotate_glyph(contours, deg):
    """Rotate a glyph's pixel-space contours about their own bbox centre, then
    re-origin to the RASTER_PAD leading pad so the shared contour/bitmap origin
    invariant (see _subs_to_glyph) still holds."""
    bb = contour_bbox(contours)
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    rot = rotate_contours(contours, deg, cx, cy)
    nb = contour_bbox(rot)
    return transform_contours(rot, 1, 1, RASTER_PAD - nb[0], RASTER_PAD - nb[1])


def write_sources(out_dir="sources/glyphs", cfg=None):
    """Extract glyphs from BOTH vector references, write per-glyph measurement bitmaps,
    and return the traced contour dict. Replaces the raster stages 01-03.

    Keys: letters 'A'..'Z' (no J here) + digits '1'..'9' from abeceda; 'J', '0',
    'hyphen', 'period', 'comma' from the second sheet.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    svg = open(f"{DL}/abeceda.svg", encoding="utf-8").read()
    traced, bitmaps = extract_glyphs(svg, ABECEDA_ROWS)
    t2, b2 = extract_second(cfg)
    # full-height glyphs (J, real 0) go through the normal letter path; punctuation is
    # sized/positioned separately (build_punctuation) so it is NOT cap-scaled here.
    for key in ("J", "0"):
        if key in t2:
            traced[key] = t2[key]
            bitmaps[key] = b2[key]
    # per-glyph rotation (e.g. P drawn leaning the wrong way vs the rest): rotate
    # the outline and rebuild its measurement bitmap so spacing/alignment re-fit.
    for ch, deg in (getattr(cfg, "glyph_rotate", None) or {}).items():
        if ch in traced and deg:
            traced[ch] = _rotate_glyph(traced[ch], deg)
            bitmaps[ch] = _rasterize_contours(traced[ch])
    for ch, bm in bitmaps.items():
        Image.fromarray(bm).save(out / f"{PUNCT_FILE.get(ch, ch)}.png")
    return traced


def main():
    svg = open(f"{DL}/abeceda.svg", encoding="utf-8").read()
    rows = ABECEDA_ROWS
    traced, bitmaps = extract_glyphs(svg, rows)
    print("extracted:", sorted(traced), "count:", len(traced))
    print("contours per glyph:", {k: len(v) for k, v in sorted(traced.items())})
    _contact_sheet(bitmaps, "build/svg_contact.png")
    print("wrote build/svg_contact.png")


if __name__ == "__main__":
    main()


if __name__ == "__main__":
    main()
