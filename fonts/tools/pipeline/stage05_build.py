from pathlib import Path
import json
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.ttLib import TTFont
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from pipeline.config import Config
from pipeline.geometry import Contour, draw_to_pen


def _contours(points_lists):
    return [Contour(pts) for pts in points_lists]


def _lsb(g):
    if not g or not g["contours"]:
        return 0
    xs = []
    for pts in g["contours"]:
        for p in pts:
            if p[0] in ("move", "line"):
                xs.append(p[1])
            elif p[0] == "curve":
                xs.append(p[5])
    return round(min(xs)) if xs else 0


def _kern_fea(cfg, glyph_names):
    pairs = []
    for pair, val in cfg.kerning.items():
        a, b = pair[0], pair[1]
        if a in glyph_names and b in glyph_names:
            pairs.append(f"  pos {a} {b} {val};")
    if not pairs:
        return None
    return "feature kern {\n" + "\n".join(pairs) + "\n} kern;\n"


def _vmetrics(cfg):
    """Vertical metrics that CENTER the cap band in the em box. All-caps has no
    descenders, so the old -220 descent left dead space below and the text sat high
    in its line box (offset). Balancing asc+desc == cap_height centers the caps:
    cap band [0, cap] sits at the middle of [desc, asc]. Descent still clears the
    comma (-138)."""
    pad = 160
    asc = cfg.cap_height + pad   # e.g. 860 ; cap-top+overshoot 712 -> 148 above
    desc = -pad                  # -160 ; baseline 0, comma reaches -138
    return asc, desc


def build_fonts(data: dict, cfg: Config, out_dir: Path) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    glyphs = data["glyphs"]
    upm = data["units_per_em"]
    names = [".notdef"] + sorted(glyphs)
    asc, desc = _vmetrics(cfg)
    ps = cfg.family_name.replace(" ", "") + "-Regular"
    # ALL required name records — Windows rejects a font missing the full name (ID 4):
    # "not a valid font file".
    name_table = {
        "familyName": cfg.family_name,                        # 1
        "styleName": "Regular",                               # 2
        "uniqueFontIdentifier": f"{cfg.family_name} Regular; 1.000",  # 3
        "fullName": f"{cfg.family_name} Regular",             # 4
        "version": "Version 1.000",                           # 5
        "psName": ps,                                         # 6
    }
    FS_REGULAR = 0x40  # OS/2 fsSelection REGULAR bit (0 is invalid)

    # ---- OTF (CFF, cubic) ----
    advances = {".notdef": round(cfg.cap_height * 0.5)}
    charstrings = {}
    notdef_pen = T2CharStringPen(advances[".notdef"], {})
    charstrings[".notdef"] = notdef_pen.getCharString()
    for name in names:
        if name == ".notdef":
            continue
        g = glyphs[name]
        advances[name] = g["advance"]
        pen = T2CharStringPen(g["advance"], {})
        draw_to_pen(_contours(g["contours"]), pen)
        charstrings[name] = pen.getCharString()

    fb = FontBuilder(upm, isTTF=False)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({int(cp): nm for cp, nm in data["cmap"].items()})
    fb.setupCFF(ps, {"FullName": cfg.family_name}, charstrings, {})
    fb.setupHorizontalMetrics({n: (advances[n], _lsb(glyphs.get(n))) for n in names})
    fb.setupHorizontalHeader(ascent=asc, descent=desc)
    fb.setupNameTable(name_table)
    fb.setupOS2(sTypoAscender=asc, sTypoDescender=desc, sTypoLineGap=0,
                usWinAscent=asc, usWinDescent=abs(desc), fsSelection=0x40,
                sCapHeight=cfg.cap_height, achVendID="SOUL")
    fb.setupPost(italicAngle=data["italic_angle"])
    fea = _kern_fea(cfg, set(names))
    if fea:
        addOpenTypeFeaturesFromString(fb.font, fea)
    otf = out_dir / "SoulaudioGrit.otf"
    fb.save(otf)

    # ---- TTF (quadratic via cu2qu) ----
    ttf = out_dir / "SoulaudioGrit.ttf"
    _build_ttf(data, cfg, names, advances, glyphs, name_table, asc, desc, ttf)

    # ---- WOFF2 (primary web format: brotli, ~97%+ browsers, ~50% < TTF) ----
    woff2 = out_dir / "SoulaudioGrit.woff2"
    f = TTFont(ttf)
    f.flavor = "woff2"
    f.save(woff2)

    # ---- WOFF (single fallback for pre-WOFF2 / IE11 → ~99%+ coverage) ----
    woff = out_dir / "SoulaudioGrit.woff"
    fw = TTFont(ttf)
    fw.flavor = "woff"
    fw.save(woff)

    # EOT / SVG fonts are intentionally NOT built — obsolete (no modern browser
    # needs them; they only bloat the set). WOFF2+WOFF cover the web; OTF+TTF are
    # for desktop install.
    return {"otf": otf, "ttf": ttf, "woff2": woff2, "woff": woff}


def _build_ttf(data, cfg, names, advances, glyphs, name_table, asc, desc, path):
    fb = FontBuilder(data["units_per_em"], isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({int(cp): nm for cp, nm in data["cmap"].items()})
    glyf = {}
    for name in names:
        tpen = TTGlyphPen(None)
        if name != ".notdef" and glyphs[name]["contours"]:
            pen = Cu2QuPen(tpen, max_err=1.0, reverse_direction=True)
            draw_to_pen(_contours(glyphs[name]["contours"]), pen)
        glyf[name] = tpen.glyph()
    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics({n: (advances[n], 0) for n in names})
    fb.setupHorizontalHeader(ascent=asc, descent=desc)
    fb.setupNameTable(name_table)
    fb.setupOS2(sTypoAscender=asc, sTypoDescender=desc, sTypoLineGap=0,
                usWinAscent=asc, usWinDescent=abs(desc), fsSelection=0x40,
                sCapHeight=cfg.cap_height, achVendID="SOUL")
    fb.setupPost(italicAngle=data["italic_angle"])
    fea = _kern_fea(cfg, set(names))
    if fea:
        addOpenTypeFeaturesFromString(fb.font, fea)
    fb.save(path)


def main():
    data = json.load(open("build/glyphs.json"))
    out = build_fonts(data, Config(), Path("build"))
    print("built:", {k: str(v) for k, v in out.items()})


if __name__ == "__main__":
    main()
