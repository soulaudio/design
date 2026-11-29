import json
from pipeline.stage06_audit import compute_metrics_rows


def test_metrics_rows_cover_all_glyphs():
    data = json.load(open("build/glyphs.json"))
    rows = compute_metrics_rows(data)
    names = {r["glyph"] for r in rows}
    assert "A" in names and "J" in names
    r = rows[0]
    for k in ("advance", "lsb", "rsb", "bottom", "top"):
        assert k in r
