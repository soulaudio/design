# fonts/tools

The build system for Soul Audio's fonts. One Python pipeline that turns the SVG
design sources into OTF / TTF / WOFF2 / WOFF, plus a spacing test/visualize/tune
suite.

## Setup

```bash
pip install -r requirements.txt    # Python 3.11+
```

## Build

```bash
./build.sh          # run_all.py + export into the family dir
```

`run_all.py` reads the SVG sources (from the family's `sources/`, overridable via
`SOUL_FONT_SRC`), builds the fonts into `build/` (gitignored), writes a spacing
report, and runs the audit. `scripts/export_family.py` then copies the released
files into `../soul-audio-hand-drawn/{fonts,web}/`. Set `SKIP_REPORT=1` to skip
the (slower) dashboard during tight loops.

## Pipeline (SVG → font)

| stage | does |
|-------|------|
| `pipeline/svg_source.py` | parse the SVG drawings into per-glyph contours (texture kept as drawn) |
| `pipeline/stage02_segment.py` | segment the sheet into letter regions |
| `pipeline/stage04_normalize.py` | baseline/cap-align, overshoot, optical sidebearings; add space + figures |
| `pipeline/stage05_build.py` | assemble OTF/TTF via fontTools; wrap WOFF2 + WOFF |
| `pipeline/stage06_audit.py` | sanity-check metrics/outlines |
| `pipeline/synth.py` | the space glyph + J/0 fallbacks |
| `pipeline/{config,geometry,metrics}.py` | config, affine/contour helpers, measurements |

`config.py` + `glyph_map.json` hold the tunable knobs (overshoot, sidebearing
adjustments, kerning). The font is built from **SVGs**; the old raster/PDF
pipeline has been removed.

## Spacing: test, visualize, tune

Method: set each glyph between **H** (straight) and **O** (round) control strings
and check the whitespace reads even; validate optically with the **squint** (blur)
and **upside-down** tests; the tools also measure nearest-gap + white area. Two
scorecards in `build/spacing_report.html` must stay green: SPACING (sidebearings,
kern-off) and READING (kerning, in words). Quick reference:

```bash
python scripts/make_viz.py --suite        # control-string battery (mm ruler, 1:1)
python scripts/make_viz.py --validate "SOUL PLAYER"   # measured + squint + upside-down
python scripts/make_viz.py --alphabet     # full glyph set on the metric guides
python scripts/tune_spacing.py 20         # centre straight/round letters (sidebearings)
python scripts/tune_kerning.py            # even the pair-gap spread (kerning)
# open build/spacing_report.html for the dashboard (both scorecards should be green)
```

## Package / validate

```bash
python scripts/make_webfont_kit.py        # a flat distributable kit (all formats + css + demo)
python scripts/validate_fonts.py build    # structural + installability checks
python -m pytest -q                       # test suite
```
