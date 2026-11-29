from pathlib import Path
import json
import shutil
from pipeline.svg_source import write_sources, build_punctuation, PUNCT_CP
from pipeline.stage04_normalize import normalize_all
from pipeline.stage05_build import build_fonts
from pipeline.stage06_audit import audit
from pipeline.config import load_config


def run():
    cfg = load_config()
    # Source = the Inkscape vector references (texture baked in, cleaner than the
    # raster scans). Letters + digits from abeceda.svg; J + real 0 from the 2nd sheet.
    glyph_dir = Path("build/glyph-bitmaps")   # generated per-glyph measurement PNGs
    shutil.rmtree(glyph_dir, ignore_errors=True)
    traced = write_sources(glyph_dir, cfg)
    pngs = {p.stem: p for p in glyph_dir.glob("*.png")}
    normalize_all(traced, pngs, cfg)
    # 05 build, 06 audit — read the canonical serialized glyph table from disk
    data = json.loads(Path("build/glyphs.json").read_text())
    # punctuation (hyphen/period/comma/colon) from the 2nd SVG — sized/placed separately
    for name, g in build_punctuation(cfg).items():
        data["glyphs"][name] = {"advance": g["advance"], "src": g["src"],
                                "contours": [c.points for c in g["contours"]]}
        data["cmap"][str(PUNCT_CP[name])] = name
    # tuned sidebearing rebalancing (centre letters in the H/O control test):
    # shift ink inside the advance box, advance unchanged. See tune_spacing.py.
    # glyphs.json is the canonical UNSHIFTED table (letters + punctuation, as
    # drawn). The sidebearing tuning lives in Config and is applied identically by
    # the font build (here), the viz and the metrics — via vizkit.apply_shift —
    # so they can never disagree. (Keeping glyphs.json unshifted also means the
    # tuner can re-measure from a stable base.)
    Path("build/glyphs.json").write_text(json.dumps(data))
    from pipeline.vizkit import apply_shift
    data = apply_shift(data, cfg.sidebearing_adjust)
    out = build_fonts(data, cfg, Path("build"))
    audit(data, out["ttf"], Path("build"), cfg)
    for k, p in out.items():
        assert p.exists(), f"missing {k}"
    print("BUILD OK:", {k: str(v) for k, v in out.items()})
    # integrated spacing report + visual dashboard (1:1 with the shipped font).
    # Skippable for fast tuning loops: SKIP_REPORT=1 python run_all.py
    import os
    if not os.environ.get("SKIP_REPORT"):
        from pipeline.spacing_report import report
        report(cfg)


if __name__ == "__main__":
    run()
