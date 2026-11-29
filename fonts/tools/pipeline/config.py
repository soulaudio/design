from dataclasses import dataclass, field
from pathlib import Path
import json


@dataclass
class Config:
    family_name: str = "Soul Audio Hand Drawn"
    upm: int = 1000
    cap_height: int = 700
    overshoot: int = 12       # base (audit tolerance / vertical-metric headroom)
    # Optical overshoot (visual alignment): round & pointed letters must extend past
    # the flat letters' baseline/cap to LOOK the same size. Research: ~2-3% for round,
    # more (~3-5%) for pointed apexes, applied at the pointed extreme (apex-up -> top,
    # apex-down -> bottom). [Overshoot (typography); Typographic Illusions]
    round_overshoot: int = 18   # ~2.6% of cap — both top & bottom for O C G Q S U 0
    point_overshoot: int = 10   # ~1.4% — this marker hand's apexes are BLUNT (not sharp
    #                             geometric points), so the usual 3%+ made A/Y read taller
    #                             than the flat caps. Kept small so apexes sit ~on the cap.
    # only the CLEAR apexes — M/N corners are soft in this marker hand, so they stay flat
    point_top: set = field(default_factory=lambda: set("AYX"))       # apex/corner up
    point_bottom: set = field(default_factory=lambda: set("VWX"))    # apex/corner down
    # trace grit — ALL NATURAL from the scans (the bilevel shapes are full of dry-brush
    # texture: ragged edges + interior marker-skip pinholes). turdsize=1 keeps those
    # real pinholes (turdsize=40 erased them); alphamax=0 keeps the raw jagged edges.
    turdsize: int = 1
    alphamax: float = 0.0
    # synthetic distress is OFF — texture must come from the scans, not be faked. The
    # distress() tool still exists as an opt-in knob (0 = off), but we don't use it.
    grit_distress: float = 0.0
    # embolden 2nd-SVG glyphs (px bitmap dilation): J and 0 were drawn with a lighter
    # marker than the abeceda letters (stroke ~23/36 vs ~57 median) and looked weak.
    embolden: dict = field(default_factory=lambda: {"J": 8, "0": 4})
    comma_rotate: float = -35  # CW degrees to upright the comma (raw oval leans ~45 like '/')
    # Per-glyph outline rotation (deg), applied at extraction then re-normalized.
    # (Mechanism kept for future use; empty = every glyph stays exactly as drawn
    # in the SVG. P is left as its original SVG drawing per design decision.)
    glyph_rotate: dict = field(default_factory=lambda: {})
    # Per-glyph slant shearing is OFF: the letters were drawn with a consistent hand
    # slant already, and a shape-biased per-glyph estimate over-rotates asymmetric
    # glyphs (L, P, F, J). We keep the natural drawn slant; italicAngle metadata still
    # records the median lean for correct cursor/selection behaviour.
    normalize_slant: bool = False
    round_glyphs: set = field(default_factory=lambda: set("OQCGSU0"))
    pointed_glyphs: set = field(default_factory=lambda: set("AMNVWXYZ"))
    open_glyphs: set = field(default_factory=lambda: set("ALTVWY"))
    # category -> [lsb, rsb] base sidebearings in units (fallback if optical off)
    sidebearings: dict = field(default_factory=lambda: {
        "straight": [85, 85], "round": [60, 60], "open": [70, 55], "default": [80, 80]})
    # optical (area-based) spacing: set sidebearing = space_target - mean_ink_inset so
    # every glyph carries roughly even *visual* whitespace, not even bbox gaps.
    optical_spacing: bool = True
    space_target: int = 92    # target visual whitespace per side (units). Tuned against
    #                           Comic Sans / Segoe Print — straight-letter words (HAMBURGER)
    #                           read loose above this; sits between Comic (tight) and Segoe.
    space_depth: int = 260    # how deep (units) to measure ink inset; caps concavities
    space_min: int = 54       # floor — diagonals (A V W Y) need real breathing room,
    #                           not the near-collision the old 34 gave AY etc.
    space_max: int = 130      # ceiling
    round_tighten: int = 16   # extra tuck for round glyphs (O C G Q S 0) — they read
    #                           loose at the area-spacing default when set side by side
    word_space: float = 0.47  # space advance as fraction of cap. All-caps has no
    #                           ascenders/descenders to shape words, so a generous word
    #                           gap aids readability (0.42 ran slightly tight).
    # kern the open diagonal/round pairs. This hand face has wide diagonals (A V W Y),
    # so these run stronger than a typical text font. Units on a 1000 em / 700 cap.
    kerning: dict = field(default_factory=lambda: {
        "AV": -40, "AW": -35, "AY": 32, "AT": -60,
        "VA": -60, "WA": -50, "YA": -60, "TA": -75,
        "LT": -85, "LV": -60, "LW": -60, "LY": -75, "LA": -45,
        "PA": -70, "FA": -55, "RA": -45, "ER": -20,
        "TY": -40, "YT": -40, "VY": -30, "YV": -30,
        "KA": -35, "KY": -30, "WY": -40, "YW": -40,
        "AO": -20, "OA": -15})
    # per-glyph ink shift (font units, +=right) INSIDE the advance box — rebalances
    # left/right sidebearings to centre straight/round letters in the H/O control
    # test. Produced by scripts/tune_spacing.py; advance is unchanged.
    sidebearing_adjust: dict = field(default_factory=dict)
    glyph_overrides: dict = field(default_factory=dict)


def load_config(path="glyph_map.json") -> Config:
    p = Path(path)
    cfg = Config()
    if p.exists():
        data = json.loads(p.read_text())
        for k, v in data.items():
            if hasattr(cfg, k):
                cur = getattr(cfg, k)
                setattr(cfg, k, set(v) if isinstance(cur, set) else v)
    return cfg
