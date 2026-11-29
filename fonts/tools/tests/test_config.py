from pipeline.config import load_config


def test_defaults_when_missing(tmp_path):
    cfg = load_config(tmp_path / "nope.json")
    assert cfg.upm == 1000 and cfg.cap_height == 700
    assert "O" in cfg.round_glyphs
    assert cfg.family_name == "Soul Audio Hand Drawn"
    # grit + slant + spacing defaults
    assert cfg.turdsize == 1 and cfg.alphamax == 0.0
    assert cfg.grit_distress == 0  # texture is natural from the scans, not synthetic
    assert cfg.normalize_slant is False
    assert cfg.optical_spacing is True


def test_override(tmp_path):
    (tmp_path / "m.json").write_text('{"family_name":"X","cap_height":680}')
    cfg = load_config(tmp_path / "m.json")
    assert cfg.family_name == "X" and cfg.cap_height == 680
