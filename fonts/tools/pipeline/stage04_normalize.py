from pathlib import Path
import json
import math
import numpy as np
from PIL import Image
from pipeline.config import Config
from pipeline.geometry import Contour, contour_bbox
from pipeline import metrics as M
from pipeline import synth as S

DIGIT_NAMES = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four",
               "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine"}


def _glyph_name(ch):
    return DIGIT_NAMES[ch] if ch.isdigit() else ch


def normalize_all(traced: dict, glyph_pngs: dict, cfg: Config) -> dict:
    # Pass 1: scale every glyph to font units (y-flip + cap scale), measure each
    # glyph's slant IN FONT SPACE; stash the source bitmap + scale for optical spacing.
    import math
    fonts = {}
    slants = {}
    inks = {}
    scales = {}
    for ch, cs in traced.items():
        ink = np.array(Image.open(glyph_pngs[ch]).convert("L")).astype(np.uint8)
        # align + scale on the main BODY (ignore specks) -> equal sizing + true baseline;
        # optical overshoot folded in here
        bbody = M.body_bbox(ink)
        fonts[ch] = M.to_font_units_body(cs, bbody, cfg, ch)
        slants[ch] = M.measure_slant(fonts[ch])
        inks[ch] = ink
        scales[ch] = cfg.cap_height / max(1, bbody[3] - bbody[1])
    target = M.median_slant(slants)  # common angle so the tilt reads as intentional
    # Pass 2: (optionally shear to the common angle), apply overshoot + sidebearings.
    # Shearing is OFF by default — the drawn slant is already consistent and a
    # shape-biased per-glyph estimate over-rotates asymmetric glyphs. italic_angle
    # metadata below still records the median lean.
    glyphs = {}
    for ch, fu in fonts.items():
        g = M.normalize_slant(fu, slants[ch], target) if cfg.normalize_slant else fu
        # overshoot already folded into body transform; no separate scaling here
        if cfg.optical_spacing:
            lsb, rsb = M.optical_sidebearings(inks[ch], scales[ch], cfg,
                                              slant_tan=math.tan(slants[ch]))
            if ch in cfg.round_glyphs:   # round glyphs tuck closer than area-spacing gives
                lsb = max(cfg.space_min, lsb - cfg.round_tighten)
                rsb = max(cfg.space_min, rsb - cfg.round_tighten)
        else:
            lsb, rsb = M.sidebearings_for(ch, cfg)
        shifted, adv = M.glyph_advance(g, lsb, rsb)
        glyphs[_glyph_name(ch)] = {"contours": shifted, "advance": adv, "src": ch}
    # 3) J: prefer the real scanned glyph (stage02b); synthesize only if absent
    if "J" not in glyphs:
        base = {ch: glyphs[_glyph_name(ch)]["contours"]
                for ch in "IOU" if _glyph_name(ch) in glyphs}
        j = S.synth_J(base, cfg)
        jl, jr = M.sidebearings_for("J", cfg)
        js, ja = M.glyph_advance(j, jl, jr)
        glyphs["J"] = {"contours": js, "advance": ja, "src": "synth"}
    # 4) zero: prefer the real scanned 0 (from the second SVG); else reuse O
    if "zero" not in glyphs:
        z = S.synth_zero({"O": glyphs["O"]["contours"]})
        glyphs["zero"] = {"contours": z, "advance": glyphs["O"]["advance"], "src": "O"}
    glyphs["space"] = {"contours": [], "advance": S.space_advance(cfg), "src": "synth"}
    # 5) cmap: uppercase + lowercase(->caps) + digits + space
    lc = S.lowercase_components()
    cmap = {}
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        cmap[ord(ch)] = ch
    for lo, up in lc.items():
        cmap[ord(lo)] = up
    for d, name in DIGIT_NAMES.items():
        cmap[ord(d)] = name
    cmap[ord(" ")] = "space"
    data = {"units_per_em": cfg.upm, "cap_height": cfg.cap_height,
            "italic_angle": -math.degrees(target), "glyphs": glyphs,
            "lowercase": lc, "cmap": cmap}
    _dump(data)
    return data


def _dump(data):
    out = {k: v for k, v in data.items() if k != "glyphs"}
    out["glyphs"] = {n: {"advance": g["advance"], "src": g["src"],
                         "contours": [c.points for c in g["contours"]]}
                     for n, g in data["glyphs"].items()}
    Path("build").mkdir(exist_ok=True)
    Path("build/glyphs.json").write_text(json.dumps(out))


# normalize_all is driven by run_all.py (SVG pipeline). The old raster entry
# point (trace_all from scanned PNGs) is gone with the raster pipeline.
