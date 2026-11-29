# Fonts

Soul Audio's typefaces and the tooling that builds them.

## Families

| family | style | use |
|--------|-------|-----|
| [**Soul Audio Hand Drawn**](soul-audio-hand-drawn/) | caps-only marker display | the Soul Player wordmark |

Each family directory follows a Google-Fonts-style layout: `sources/` (design
files), `fonts/{otf,ttf,webfonts}/` (built binaries), `web/` (ready-to-use web
kit), plus `OFL.txt`, `AUTHORS.txt`, and a `README.md`.

## Tooling

[`tools/`](tools/) is the shared build system: one Python pipeline that turns the
SVG sources into OTF / TTF / WOFF2 / WOFF, plus the spacing test / visualize /
tune suite (see the `font-spacing` skill). Build any family with
`tools/build.sh`.
