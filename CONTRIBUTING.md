# Contributing

How to work on Soul Audio's design assets (today: the fonts).

## Repo layout

```
design/
├── CONTRIBUTING.md
├── README.md  .gitignore
└── fonts/
    ├── tools/                     # the build system (SVG → fonts) + spacing suite
    └── soul-audio-hand-drawn/     # a font family (sources + binaries + web kit)
```

## Develop a font

Everything is driven from `fonts/tools/` (Python 3.11+).

```bash
cd fonts/tools
pip install -r requirements.txt
./build.sh                 # build OTF/TTF/WOFF2/WOFF + export into the family dir
python -m pytest -q        # the test suite must stay green
```

The font is built from **SVG sources** (`fonts/<family>/sources/`), not rasters.
`build.sh` writes build artifacts to `fonts/tools/build/` (gitignored) and copies
the released files into `fonts/<family>/{fonts,web}/` (committed). See
`fonts/tools/README.md` for the pipeline internals.

## Spacing

Getting letter spacing right is the fiddly part. The full workflow — the
control-string method, the squint & upside-down validations, the area/nearest-gap
metrics, and the iterative sidebearing + kerning tuners — lives in
`fonts/tools/README.md`. Before committing a spacing change, keep **both
scorecards green** in `fonts/tools/build/spacing_report.html`.

## Conventions

- **Conventional Commits:** `feat(fonts): ...`, `fix:`, `docs:`, `chore:`.
- **No tool/AI attribution** in commits, PR titles, or code (no "Claude", "AI",
  "co-authored", "generated with", etc.).
- Don't commit `fonts/tools/build/` (regenerated) or `.claude/` (local agent
  config — it's gitignored).
- **New font family:** follow the `soul-audio-hand-drawn/` layout — `sources/`,
  `fonts/{otf,ttf,webfonts}/`, `web/`, plus `OFL.txt`, `AUTHORS.txt`, `README.md`.

## License

Fonts ship under the [SIL Open Font License 1.1](fonts/soul-audio-hand-drawn/OFL.txt)
(each family carries its own `OFL.txt`).
