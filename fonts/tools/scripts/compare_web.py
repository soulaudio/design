"""Kerned browser comparison of Soulaudio Grit vs reference casual fonts.
Usage: python scripts/compare_web.py '<json list of strings>' [capPx]
Writes build/compare.html — each string rendered in all fonts at matched cap height.
"""
import sys
import json
import base64
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
# name, css-family, file (served from build/), upm, cap
FONTS = [
    ("Soulaudio Grit", "SG", None, 1000, 700),
    ("Comic Sans MS", "Comic", "comic.ttf", 2048, 1554),
    ("Segoe Print", "Segoe", "segoepr.ttf", 2048, 1392),
    ("Ink Free", "Ink", "inkfree.ttf", 2048, 1024),
]


def make(strings, cap=66, which=None):
    which = which or ["SG", "Comic", "Segoe"]
    fonts = [f for f in FONTS if f[1] in which]
    faces = []
    b64 = base64.b64encode((ROOT / "build/SoulaudioGrit.woff2").read_bytes()).decode()
    for name, fam, file, upm, capv in fonts:
        if fam == "SG":
            faces.append(f"@font-face{{font-family:{fam};src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
        else:
            faces.append(f"@font-face{{font-family:{fam};src:url({file})}}")
    blocks = []
    for s in strings:
        rows = [f'<div class="s">{s}</div>']
        for name, fam, file, upm, capv in fonts:
            px = round(cap * upm / capv)
            rows.append(f'<div class="f" style="font-family:{fam};font-size:{px}px">'
                        f'<span class="tag">{name}</span>{s}</div>')
        blocks.append(f'<div class="block">{"".join(rows)}</div>')
    html = f"""<!doctype html><html><head><meta charset="utf-8"><style>
{''.join(faces)}
body{{margin:0;background:#f4f3ef;color:#17161a;font-kerning:normal}}
.wrap{{padding:24px 40px}}
.block{{border-bottom:1px solid #e2e0d9;padding:10px 0}}
.s{{font-family:monospace;font-size:11px;color:#999;letter-spacing:.1em;margin-bottom:4px}}
.f{{white-space:nowrap;line-height:1.35;position:relative;padding-left:120px}}
.tag{{font-family:monospace;font-size:10px;color:#b00;position:absolute;left:0;top:50%;transform:translateY(-50%);width:110px}}
</style></head><body><div class="wrap">{''.join(blocks)}</div></body></html>"""
    (ROOT / "build/compare.html").write_text(html, encoding="utf-8")
    print("wrote build/compare.html")


if __name__ == "__main__":
    strings = json.loads(sys.argv[1])
    cap = int(sys.argv[2]) if len(sys.argv) > 2 else 66
    make(strings, cap)
