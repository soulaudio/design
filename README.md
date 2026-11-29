<!-- Theme-aware mark via GitHub's #gh-*-mode-only fragments on same-repo (markdown)
     images: GitHub hides the non-matching one with CSS keyed on its OWN theme
     (data-color-mode), so it also works in fingerprint-resistant browsers (LibreWolf,
     Tor) that force prefers-color-scheme to light. Same-repo images are proxied, so
     there is no muted fallback tile and the hide actually applies (an absolute URL in
     an HTML <img> gets neither). The marks are pre-sized (markdown can't resize); the
     source lives in logo/. -->
![Soul Audio Design](docs/soul-mark-dark.png#gh-dark-mode-only)
![Soul Audio Design](docs/soul-mark-light.png#gh-light-mode-only)

# Soul Audio Design

Design assets for Soul Audio, the brand mark, type, and whatever comes next.

## Contents

- **[`logo/`](logo/)**, the Soul Audio brand mark (SVG + PNG + Affinity source).
- **[`fonts/`](fonts/)**, type.
  - **[`soul-audio-hand-drawn/`](fonts/soul-audio-hand-drawn/)**, the hand-drawn
    marker display face used in the Soul Player wordmark. Ships OTF, TTF, WOFF2,
    and WOFF plus a ready-to-use web kit.
  - **[`tools/`](fonts/tools/)**, the Python build pipeline (SVG → fonts) and the
    spacing test / visualize / tune suite.

## Build

```bash
cd fonts/tools
pip install -r requirements.txt
./build.sh
```

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for the build/test workflow and
conventions.

## License

Open to reuse, with the brand reserved:

- **Code** (`fonts/tools/`, `scripts/`): [Apache License 2.0](LICENSE).
- **Font** (`fonts/soul-audio-hand-drawn/`): [SIL Open Font License 1.1](fonts/soul-audio-hand-drawn/OFL.txt).
- **Brand** (the "Soul Audio" name and logo in `logo/` and `docs/`): trademark of
  datadir s.r.o., all rights reserved. Not covered by the licenses above. See
  [`TRADEMARK.md`](TRADEMARK.md).

Copyright 2026 Soul Audio (datadir s.r.o.). Open-source code is not an open
brand: neither license grants trademark rights. See the [`NOTICE`](NOTICE).
