# Soul Audio Hand Drawn

A hand-drawn, caps-only marker **display** typeface, built from the original Soul
Audio marker lettering. Its natural dry-brush texture is kept from the source
drawings; spacing and kerning are tuned optically. It sets the Soul Player
wordmark.

![glyphs](web/demo.html) — open `web/demo.html` for a live preview.

## Glyph set

Uppercase **A–Z**, figures **0–9**, and punctuation **`. , - :`**. No lowercase —
it's a caps face. Use `text-transform: uppercase`.

## Files

```
soul-audio-hand-drawn/
├── sources/                         # design sources (SVG drawings)
├── fonts/
│   ├── otf/   SoulAudioHandDrawn-Regular.otf     # desktop (CFF/PostScript)
│   ├── ttf/   SoulAudioHandDrawn-Regular.ttf     # desktop (Windows/Linux)
│   └── webfonts/
│       ├── SoulAudioHandDrawn-Regular.woff2      # web primary
│       └── SoulAudioHandDrawn-Regular.woff       # web fallback
└── web/
    ├── stylesheet.css               # bulletproof @font-face
    └── demo.html                    # self-contained preview
```

## Use on the web

WOFF2 covers ~97%+ of browsers; WOFF adds the rest (~99%+). EOT and SVG fonts are
omitted — obsolete. Copy `fonts/webfonts/*` to your site and use `web/stylesheet.css`:

```css
@font-face {
  font-family: "SoulAudioHandDrawn";
  src: url("SoulAudioHandDrawn-Regular.woff2") format("woff2"),
       url("SoulAudioHandDrawn-Regular.woff")  format("woff");
  font-weight: 400;
  font-display: swap;
}
.wordmark {
  font-family: "SoulAudioHandDrawn", system-ui, sans-serif;
  text-transform: uppercase;   /* caps-only face */
  font-synthesis: none;        /* single weight, no faux styles */
}
```

Preload it in `<head>` if it's above the fold (crossorigin is required on font
preloads, even same-origin):

```html
<link rel="preload" href="SoulAudioHandDrawn-Regular.woff2" as="font" type="font/woff2" crossorigin />
```

## Install (desktop)

Double-click `fonts/otf/…otf` or `fonts/ttf/…ttf` → **Install**. The family name
is **Soul Audio Hand Drawn**.

## Build from source

```bash
cd ../tools
pip install -r requirements.txt
./build.sh
```

Builds all four formats from `sources/` and refreshes `fonts/` + `web/`. See
`../tools/README.md`.

## License

[SIL Open Font License 1.1](OFL.txt).
