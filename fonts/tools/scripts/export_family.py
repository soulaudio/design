"""Place the built fonts into the font-family directory, Google-Fonts style.

After `python run_all.py`, run this to copy build artifacts into
  ../soul-audio-hand-drawn/fonts/{otf,ttf,webfonts}/  (binaries, per format)
  ../soul-audio-hand-drawn/web/{stylesheet.css,demo.html}  (ready-to-use web kit)

Build artifacts keep their internal name (SoulaudioGrit.*); the released files
use the family's web name, SoulAudioHandDrawn-Regular.*
"""
import base64
import shutil
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent          # fonts/tools
FAM = ROOT.parent / "soul-audio-hand-drawn"                     # fonts/soul-audio-hand-drawn
STEM = "SoulAudioHandDrawn-Regular"                             # released file stem
WEB = "SoulAudioHandDrawn"                                      # CSS family name
FAMILY = "Soul Audio Hand Drawn"                                # human name
SRC = {ext: ROOT / "build" / f"SoulaudioGrit.{ext}" for ext in ("otf", "ttf", "woff2", "woff")}

CSS = f"""/* {FAMILY} — bulletproof @font-face (WOFF2 + WOFF; EOT/SVG obsolete).
   Caps-only display face: uppercase at render time. */
@font-face {{
  font-family: "{WEB}";
  src: url("../fonts/webfonts/{STEM}.woff2") format("woff2"),
       url("../fonts/webfonts/{STEM}.woff") format("woff");
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}}
/* Preload above-the-fold (crossorigin required even same-origin):
   <link rel="preload" href="{STEM}.woff2" as="font" type="font/woff2" crossorigin> */
.wordmark {{
  font-family: "{WEB}", system-ui, sans-serif;
  text-transform: uppercase;   /* no lowercase glyphs */
  font-weight: 400;
  font-synthesis: none;        /* single weight, no faux styles */
  letter-spacing: 0;           /* the font carries its own optical spacing */
}}
"""


def main():
    for ext, src in SRC.items():
        if not src.exists():
            raise SystemExit(f"missing {src} — run `python run_all.py` first")
    sub = {"otf": "otf", "ttf": "ttf", "woff2": "webfonts", "woff": "webfonts"}
    for ext, src in SRC.items():
        dst = FAM / "fonts" / sub[ext] / f"{STEM}.{ext}"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        print(f"  fonts/{sub[ext]}/{dst.name}")
    web = FAM / "web"
    web.mkdir(parents=True, exist_ok=True)
    (web / "stylesheet.css").write_text(CSS, encoding="utf-8")
    b64 = base64.b64encode(SRC["woff2"].read_bytes()).decode()
    (web / "demo.html").write_text(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{FAMILY}</title><style>
@font-face {{ font-family:"{WEB}"; src:url(data:font/woff2;base64,{b64}) format("woff2"); font-display:swap; }}
body {{ margin:0; background:#f4f3ef; color:#1a1917; font-family:ui-monospace,monospace; }}
.wrap {{ max-width:1000px; margin:0 auto; padding:48px 40px 90px; }}
.sg {{ font-family:"{WEB}"; text-transform:uppercase; font-synthesis:none; }}
.lbl {{ font-size:10px; letter-spacing:.2em; color:#aa8; margin:34px 0 8px; }}
.hero {{ font-size:110px; line-height:1; margin:0; }} .row {{ font-size:40px; margin:6px 0; }}
.small {{ font-size:20px; color:#333; }}
</style></head><body><div class="wrap">
<p class="lbl">{FAMILY} — WOFF2 · WOFF · TTF · OTF</p>
<div class="sg hero">Soul Player</div>
<p class="lbl">PANGRAM</p><div class="sg row">The quick brown fox jumps over the lazy dog</div>
<p class="lbl">GLYPHS</p><div class="sg row">ABCDEFGHIJKLMNOPQRSTUVWXYZ</div>
<div class="sg row">0 1 2 3 4 5 6 7 8 9 &nbsp; . , - :</div>
<p class="lbl">IN USE</p><div class="sg small">NOW PLAYING — TRACK 3 OF 12 · 24-BIT: 96 KHZ · VOL. 80%</div>
</div></body></html>""", encoding="utf-8")
    print("  web/stylesheet.css\n  web/demo.html")


if __name__ == "__main__":
    main()
