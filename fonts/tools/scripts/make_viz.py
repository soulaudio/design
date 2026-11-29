"""Render geometry-exact spacing/alignment views with mm rulers.

    python scripts/make_viz.py "PLAYER" ["SOUL PLAYER" ...] [--cap 18]

Writes build/viz.html (one SVG per word) from build/glyphs.json — 1:1 with the
actual model. Serve build/ and open viz.html.
"""
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.vizkit import (load_tuned, render_svg,         # noqa: E402
                             squint_uri, flip_uri)
from pipeline.config import load_config                      # noqa: E402


# Standard spacing-test battery, adapted to a CAPS-ONLY face.
# Method (Walter Tracy / a-plus-type / typetogether): set each glyph between
# steady controls — H (straight) and O (round) — the whitespace left & right
# should look equal. Then stress-test real pairs with mixed-shape words, and a
# full all-caps pangram for overall texture.
SUITE = [
    ("CONTROL", "HHHH OOOO HOHO"),                 # calibrate the eye
    ("A–I / H", "HAH HBH HCH HDH HEH HFH HGH HIH"),
    ("J–R / H", "HJH HKH HLH HMH HNH HPH HQH HRH"),
    ("S–Z / H", "HSH HTH HUH HVH HWH HXH HYH HZH"),
    ("A–I / O", "OAO OBO OCO ODO OEO OFO OGO OIO"),
    ("J–R / O", "OJO OKO OLO OMO ONO OPO OQO ORO"),
    ("S–Z / O", "OSO OTO OUO OVO OWO OXO OYO OZO"),
    ("FIGURES", "H0H H1H H2H H3H H4H H5H H6H H7H H8H H9H"),
    ("KERN PAIRS", "WAVE AVATAR YANKEE VODKA WALTZ AWKWARD PROXY"),
    ("KERN PAIRS", "LAYER TRACK FLYAWAY VOLVO TATTVA LTLV"),
    ("PANGRAM", "LYNX TUFT FROGS DOLPHINS ABDUCT BY PROXY"),
    ("PANGRAM", "THE EVER AWKWARD KLUTZ QUICK BROWN FOX"),
    ("BRAND", "PLAYER"),
    ("BRAND", "SOUL PLAYER"),
    ("BRAND", "SOUL AUDIO"),
]

# full glyph set over the metric guides (replaces the old alignbrowser view)
ALPHABET = [
    ("A–M", "ABCDEFGHIJKLM"),
    ("N–Z", "NOPQRSTUVWXYZ"),
    ("FIGURES", "0 1 2 3 4 5 6 7 8 9"),
    ("PUNCTUATION", "NO. 1 - HI-FI, 24-BIT: 96 KHZ"),
]


def make(items, cap_mm=18.0, out="build/viz.html", heading="SPACING VIEW"):
    """items: list of strings, or (label, text) tuples."""
    cfg = load_config()
    data = load_tuned(cfg)
    blocks = []
    for it in items:
        label, text = (it if isinstance(it, tuple) else (None, it))
        tag = f"{label} · " if label else ""
        svg = render_svg(text, data, cfg, cap_mm=cap_mm, title=f"{tag}{text}")
        head = f'<div class="lbl">{label}</div>' if label else ""
        blocks.append(f'<section>{head}<div class="svgwrap">{svg}</div></section>')
    html = f"""<!doctype html><html><head><meta charset="utf-8">
<title>viz · {heading}</title><style>
body{{margin:0;background:#eceae4;color:#222;font-family:ui-monospace,monospace}}
.page{{padding:24px 28px}}
h1{{font-size:13px;letter-spacing:.14em;color:#777;font-weight:600;margin:0 0 16px}}
.lbl{{font-size:10px;letter-spacing:.14em;color:#b0392b;font-weight:700;margin:2px 4px 6px}}
section{{background:#fff;border:1px solid #ddd;border-radius:8px;margin:0 0 20px;
  padding:10px;overflow-x:auto}}
.svgwrap svg{{display:block;height:auto;max-width:none}}
</style></head><body><div class="page">
<h1>GEOMETRY-EXACT {heading} · mm ruler · 1:1 with glyphs.json · gap mm colour-coded</h1>
{''.join(blocks)}
</div></body></html>"""
    (ROOT / out).write_text(html, encoding="utf-8")
    print("wrote", out)


def make_validate(words, cap_mm=16.0, out="build/viz.html"):
    """Per word: measured SVG + squint (blur) + upside-down — the three standard
    visual-gap validations side by side."""
    cfg = load_config(); data = load_tuned(cfg)
    blocks = []
    for w in words:
        svg = render_svg(w, data, cfg, cap_mm=cap_mm, title=w)
        sq = squint_uri(w, data, cfg)
        fl = flip_uri(w, data, cfg)
        blocks.append(
            f'<section><div class="svgwrap">{svg}</div>'
            f'<div class="val"><figure><img src="{sq}"><figcaption>SQUINT — look for an '
            f'even grey band; dark clumps = too tight, light gaps = too loose</figcaption></figure>'
            f'<figure><img src="{fl}"><figcaption>UPSIDE-DOWN — stops reading, exposes '
            f'uneven gaps as shape</figcaption></figure></div></section>')
    html = f"""<!doctype html><html><head><meta charset="utf-8">
<title>validate · visual gaps</title><style>
body{{margin:0;background:#eceae4;color:#222;font-family:ui-monospace,monospace}}
.page{{padding:24px 28px}} h1{{font-size:13px;letter-spacing:.14em;color:#777;margin:0 0 16px}}
section{{background:#fff;border:1px solid #ddd;border-radius:8px;margin:0 0 20px;padding:12px;overflow-x:auto}}
.svgwrap svg{{display:block;height:auto;max-width:none}}
.val{{display:flex;gap:24px;flex-wrap:wrap;margin-top:10px;border-top:1px dashed #ddd;padding-top:12px}}
figure{{margin:0}} figure img{{display:block;max-height:120px;background:#fff}}
figcaption{{font-size:10px;color:#888;max-width:360px;margin-top:4px}}
</style></head><body><div class="page">
<h1>VISUAL-GAP VALIDATION · measured + squint + upside-down</h1>
{''.join(blocks)}</div></body></html>"""
    (ROOT / out).write_text(html, encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    argv = sys.argv[1:]
    cap = 16.0
    words = []
    mode = None
    i = 0
    while i < len(argv):
        if argv[i] == "--cap":
            cap = float(argv[i + 1]); i += 2; continue
        if argv[i] in ("--suite", "--validate", "--alphabet"):
            mode = argv[i][2:]; i += 1; continue
        words.append(argv[i]); i += 1
    if mode == "validate":
        make_validate(words or ["PLAYER", "SOUL PLAYER", "HAMBURGER"], cap_mm=cap)
    elif mode == "alphabet":
        make(ALPHABET, cap_mm=cap, heading="GLYPH SET · ALIGNMENT")
    elif mode == "suite" or not words:
        make(SUITE, cap_mm=cap, heading="SPACING TEST BATTERY")
    else:
        make(words, cap_mm=cap)
