"""Generate build/specimen.html — a self-contained type specimen with the built
WOFF2 embedded as a data URI. Run after a build: `python scripts/make_specimen.py`.
Serve with `python -m http.server` from build/ to view in a browser.
"""
import base64
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def make(out="build/specimen.html", woff2="build/SoulaudioGrit.woff2"):
    b64 = base64.b64encode((ROOT / woff2).read_bytes()).decode()
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Soulaudio Grit — specimen</title><style>
@font-face {{ font-family:'Soulaudio Grit'; src:url(data:font/woff2;base64,{b64}) format('woff2'); font-display:block; }}
:root {{ --bg:#f4f3ef; --ink:#17161a; --muted:#8a8780; --line:#e2e0d9; --card:#fffefb; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#141317; --ink:#f3f1ea; --muted:#817d74; --line:#2a2830; --card:#1b1a1f; }} }}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--ink);font-family:'Soulaudio Grit',system-ui,sans-serif}}
.wrap{{max-width:1100px;margin:0 auto;padding:60px 40px 110px}}
.label{{font-family:ui-monospace,Menlo,monospace;font-size:11px;letter-spacing:.18em;text-transform:uppercase;color:var(--muted);margin:0 0 12px}}
.hero{{font-size:clamp(60px,12vw,150px);line-height:.9;margin:4px 0 8px}}
.sub{{font-family:ui-monospace,Menlo,monospace;font-size:13px;color:var(--muted);margin:0 0 48px}}
section{{border-top:1px solid var(--line);padding:30px 0}}
.row{{font-size:50px;line-height:1.25;word-break:break-word}}
.big{{font-size:clamp(40px,6.2vw,74px);line-height:1.12;word-break:break-word}}
.s44{{font-size:44px}} .s28{{font-size:28px}}
.try{{font-size:54px;outline:none;border:none;background:transparent;color:var(--ink);width:100%;font-family:inherit}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px 24px}}
.note{{font-family:ui-monospace,Menlo,monospace;font-size:12px;color:var(--muted);margin-top:10px}}
</style></head><body><div class="wrap">
<p class="label">Type specimen · natural scan texture + optical spacing</p>
<div class="hero">Soulaudio<br>Grit</div>
<p class="sub">natural dry-brush texture from the scans · even optical spacing · A–Z · 0–9 · real hand-drawn J</p>
<section><p class="label">Brand</p>
  <div class="big">SOUL AUDIO PLAYER</div>
  <div class="big">SOUL AUDIO LISTENER</div></section>
<section><p class="label">Uppercase</p><div class="row">ABCDEFGHIJKLMNOPQRSTUVWXYZ</div></section>
<section><p class="label">Figures &amp; punctuation</p>
  <div class="row">0 1 2 3 4 5 6 7 8 9 &nbsp; . &nbsp; , &nbsp; - &nbsp; :</div></section>
<section><p class="label">Punctuation in use</p>
  <div class="s44">NO. 1 - HI-FI, 24-BIT: 96 KHZ</div>
  <div class="s44">SOUL, AUDIO. PLAYER: LISTENER</div>
  <div class="s28">NOW PLAYING - TRACK 3 OF 12, VOL. 80%, TIME 4:30</div></section>
<section><p class="label">Pangram</p>
  <div class="s44">THE QUICK BROWN FOX JUMPS OVER THE LAZY DOG</div>
  <div class="s28">PACK MY BOX WITH FIVE DOZEN LIQUOR JUGS 1234567890</div></section>
<section><p class="label">Type here (editable)</p>
  <div class="card"><input class="try" value="SOUL AUDIO - NO. 1, 24-BIT: HI-FI" spellcheck="false"></div>
  <p class="note">WOFF2 embedded · natural texture (turdsize 1, alphamax 0) · optical spacing · no synthetic grit</p></section>
</div></body></html>"""
    (ROOT / out).write_text(html, encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    make()
