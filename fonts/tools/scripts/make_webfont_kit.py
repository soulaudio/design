"""Package a complete, cross-browser web-font kit from the built fonts.

    python scripts/make_webfont_kit.py [dest_dir]

Produces (default build/webfont-kit/):
  SoulAudioHandDrawn.woff2  — primary web format (brotli; ~97%+ browsers)
  SoulAudioHandDrawn.woff   — fallback for pre-WOFF2 / IE11 (→ ~99%+)
  SoulAudioHandDrawn.ttf    — desktop install (Windows/Linux)
  SoulAudioHandDrawn.otf    — desktop install (CFF/PostScript)
  stylesheet.css            — bulletproof @font-face + preload snippet
  demo.html                 — self-contained preview (WOFF2 embedded)
  README.md                 — formats, browser support, how to use

EOT and SVG fonts are intentionally excluded — obsolete, no modern browser needs
them. WOFF2+WOFF cover the web; TTF+OTF are for installation.
"""
import sys
import base64
import shutil
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB = "SoulAudioHandDrawn"            # CSS/web family name
FAMILY = "Soulaudio Grit"            # internal name (shown when installed)
SRC = {ext: ROOT / f"build/SoulaudioGrit.{ext}" for ext in ("woff2", "woff", "ttf", "otf")}

CSS = f"""/* {FAMILY} — bulletproof @font-face (2026 best practice).
   WOFF2 first (all modern browsers), WOFF fallback (pre-2016 / IE11).
   EOT/SVG omitted — obsolete. Caps-only display face: use text-transform:uppercase. */
@font-face {{
  font-family: "{WEB}";
  src: url("{WEB}.woff2") format("woff2"),
       url("{WEB}.woff") format("woff");
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}}

/* Put this in <head> to paint the font with first render (crossorigin is
   REQUIRED on font preloads, even same-origin):
   <link rel="preload" href="{WEB}.woff2" as="font" type="font/woff2" crossorigin>

   Usage — the font has no lowercase, so uppercase at render time: */
.wordmark {{
  font-family: "{WEB}", system-ui, sans-serif;
  text-transform: uppercase;   /* caps-only face */
  font-weight: 400;
  font-synthesis: none;        /* no faux bold/italic — single weight */
  letter-spacing: 0;           /* the font carries its own optical spacing */
}}
"""

README = f"""# {FAMILY} — web font kit

A hand-drawn, caps-only marker display face. This kit has every format you need
for full cross-browser + desktop support.

## Files
| file | use | notes |
|------|-----|-------|
| `{WEB}.woff2` | **web (primary)** | brotli-compressed; ~97%+ of browsers, every engine since ~2016 |
| `{WEB}.woff`  | **web (fallback)** | covers pre-WOFF2 / IE11 → ~99%+ combined |
| `{WEB}.ttf`   | desktop install | Windows / Linux, and non-browser apps |
| `{WEB}.otf`   | desktop install | CFF/PostScript outlines |

**Not included:** EOT and SVG fonts — obsolete, no modern browser needs them;
they only bloat the page. The old 5-format "bulletproof" stack is deprecated.

## Browser support
WOFF2: Chrome 36+, Firefox 39+, Safari 10+, Edge 14+, iOS 10+, Android 5+.
Adding WOFF reaches IE11 and old Android/Safari — effectively 99%+ of all traffic.

## Use on the web
1. Copy `{WEB}.woff2` + `{WEB}.woff` to your site (e.g. `/fonts/`).
2. Paste `stylesheet.css` (adjust the `url(...)` paths).
3. Preload it in `<head>` (see the CSS comment) if it's above the fold.
4. It's **caps-only** — apply `text-transform: uppercase`, and
   `font-synthesis: none` (single weight, no faux styles).

Open `demo.html` to preview (the WOFF2 is embedded, so it works offline).
"""


def make(dest=None):
    out = pathlib.Path(dest) if dest else (ROOT / "build/webfont-kit")
    out.mkdir(parents=True, exist_ok=True)
    for ext, src in SRC.items():
        if not src.exists():
            raise SystemExit(f"missing {src} — run `python run_all.py` first")
        shutil.copyfile(src, out / f"{WEB}.{ext}")
    (out / "stylesheet.css").write_text(CSS, encoding="utf-8")
    (out / "README.md").write_text(README, encoding="utf-8")
    b64 = base64.b64encode(SRC["woff2"].read_bytes()).decode()
    demo = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{FAMILY} — web font kit</title><style>
@font-face {{ font-family:"{WEB}"; src:url(data:font/woff2;base64,{b64}) format("woff2"); font-display:swap; }}
body {{ margin:0; background:#f4f3ef; color:#1a1917; font-family:ui-monospace,monospace; }}
.wrap {{ max-width:1000px; margin:0 auto; padding:48px 40px 90px; }}
.sg {{ font-family:"{WEB}"; text-transform:uppercase; font-synthesis:none; }}
.lbl {{ font-size:10px; letter-spacing:.2em; color:#aa8; margin:36px 0 8px; }}
.hero {{ font-size:110px; line-height:1; margin:0; }}
.row {{ font-size:40px; line-height:1.3; margin:6px 0; }}
.small {{ font-size:20px; color:#333; }}
code {{ background:#e7e5df; padding:1px 6px; border-radius:4px; }}
</style></head><body><div class="wrap">
<p class="lbl">WOFF2 · WOFF · TTF · OTF — full cross-browser + desktop</p>
<div class="sg hero">Soul Player</div>
<p class="lbl">PANGRAM</p>
<div class="sg row">The quick brown fox jumps over the lazy dog</div>
<p class="lbl">GLYPHS</p>
<div class="sg row">ABCDEFGHIJKLMNOPQRSTUVWXYZ</div>
<div class="sg row">0 1 2 3 4 5 6 7 8 9 &nbsp; . , - :</div>
<p class="lbl">IN USE</p>
<div class="sg small">NOW PLAYING — TRACK 3 OF 12 · 24-BIT: 96 KHZ · VOL. 80%</div>
<p class="lbl" style="margin-top:40px">CSS</p>
<pre class="small" style="white-space:pre-wrap"><code>{CSS.replace('<', '&lt;')}</code></pre>
</div></body></html>"""
    (out / "demo.html").write_text(demo, encoding="utf-8")
    print("wrote kit ->", out)
    for p in sorted(out.iterdir()):
        print(f"  {p.stat().st_size:>7} {p.name}")


if __name__ == "__main__":
    make(sys.argv[1] if len(sys.argv) > 1 else None)
