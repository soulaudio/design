import json
from fontTools.ttLib import TTFont
from pipeline.stage05_build import build_fonts
from pipeline.config import Config


def test_build_otf_has_glyphs_and_cmap(tmp_path):
    data = json.load(open("build/glyphs.json"))
    out = build_fonts(data, Config(), tmp_path)
    assert out["otf"].exists() and out["ttf"].exists() and out["woff2"].exists()
    f = TTFont(out["otf"])
    cmap = f.getBestCmap()
    assert cmap[ord("A")] == "A"
    assert cmap[ord("a")] == "A"       # lowercase -> caps
    assert cmap[ord("0")] == "zero"
    assert ord(" ") in cmap
    assert "J" in f.getGlyphOrder()


def test_ttf_and_woff2_load(tmp_path):
    data = json.load(open("build/glyphs.json"))
    out = build_fonts(data, Config(), tmp_path)
    ttf = TTFont(out["ttf"])
    assert ttf["maxp"].numGlyphs == len(ttf.getGlyphOrder())
    w = TTFont(out["woff2"])
    assert w.flavor == "woff2"
