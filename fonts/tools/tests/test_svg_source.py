import json
import numpy as np
from pipeline.metrics import body_bbox
from pipeline.stage06_audit import compute_metrics_rows


def test_body_bbox_ignores_detached_speck():
    # main body: a tall bar; plus a tiny detached speck floating well above it
    img = np.full((300, 100), 255, np.uint8)
    img[80:280, 30:60] = 0      # body (height 200)
    img[5:12, 50:57] = 0        # speck high above
    x0, y0, x1, y1 = body_bbox(img)
    assert abs((y1 - y0) - 200) < 6      # height == body, speck excluded
    assert y0 >= 70                       # top is the body top, not the speck


def test_equal_cap_heights_across_flat_letters():
    # flat-topped, flat-bottomed caps should land on one cap height (equal sizing)
    data = json.load(open("build/glyphs.json"))
    rows = {r["glyph"]: r for r in compute_metrics_rows(data)}
    flats = [rows[c] for c in "HILEFTKNPRBD" if c in rows]
    tops = [r["top"] for r in flats]
    bottoms = [r["bottom"] for r in flats]
    assert max(tops) - min(tops) <= 20       # equal cap line
    assert max(bottoms) - min(bottoms) <= 12  # equal baseline


def test_real_j_and_zero_present():
    data = json.load(open("build/glyphs.json"))
    assert data["glyphs"]["J"]["src"] == "J"      # real scanned J, not synth
    assert data["glyphs"]["zero"]["src"] == "0"   # real scanned 0, not O-copy
